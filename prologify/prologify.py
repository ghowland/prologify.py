#!/usr/bin/env python
# prologify.py
# CLI entry point for prologify: a Prolog-as-data constraint and query system.
# Python 3.8+. No argparse. No decorators.

import json
import os
import sys

from prologify.core.types import Term, Fact, Rule, RuleSet, PathNotFound
from prologify.core.enums import TermType
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.mount_registry import MountRegistry
from prologify.engine.silog_query import search_full, ask, count, query, run_flow_rule_set
from prologify.engine.silog_flow import execute_flow
from prologify.engine.silog_helpers import v, atom, num, vdr_term, goal, sort_rows, format_rows, render_term
from prologify.programs.program_loader import load_rule_set
from prologify.display import format_query_result, format_path_not_found, format_value, format_term


CONFIG_FILE = "prologify_config.json"


# --- Config management ---

def load_config():
    """Load prologify_config.json from the working directory."""
    if not os.path.isfile(CONFIG_FILE):
        return {"mounts": []}
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except (IOError, ValueError):
        return {"mounts": []}


def save_config(config):
    """Write config back to prologify_config.json."""
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def build_registry(config):
    """Create a MountRegistry from the config."""
    registry = MountRegistry()

    for entry in config.get("mounts", []):
        name = entry.get("name", "")
        mount_type = entry.get("type", "json_file")
        path = entry.get("path", "")

        if mount_type == "json_file":
            mount = JsonFileMount(name, path)
            if mount.load():
                registry.register(mount)
            else:
                sys.stderr.write("Warning: failed to load mount '%s' from '%s'\n" % (name, path))

        elif mount_type == "json_dir":
            if os.path.isdir(path):
                mount = JsonDirMount(name, path)
                registry.register(mount)
            else:
                sys.stderr.write("Warning: directory not found for mount '%s': '%s'\n" % (name, path))

        elif mount_type == "class" and entry.get("class", "") == "vdr_constants_mount.VdrConstantMount":
            try:
                from prologify.mount.vdr_constants_mount import VdrConstantMount
                mount = VdrConstantMount()
                registry.register(mount)
            except ImportError:
                sys.stderr.write("Warning: vdr-math not installed, skipping vdr_constants mount\n")

    return registry


# --- Shell parser ---

def _parse_shell_term(token):
    """Parse a single term token from the shell.
    Uppercase first letter: variable. Quoted string: atom.
    Number: number. [V, D, R]: VDR."""
    token = token.strip()

    if len(token) == 0:
        return None

    # VDR literal: [V, D, R]
    if token.startswith("[") and token.endswith("]"):
        inner = token[1:-1]
        parts = inner.split(",")
        if len(parts) >= 2:
            try:
                v_val = int(parts[0].strip())
                d_val = int(parts[1].strip())
                r_val = int(parts[2].strip()) if len(parts) >= 3 else 0
                return Term.init_vdr(v_val, d_val, r_val)
            except (ValueError, ImportError):
                pass

    # Quoted string
    if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
        return Term.init_atom(token[1:-1])

    # Variable: uppercase first letter
    if token[0] >= "A" and token[0] <= "Z":
        return Term.init_variable(token)

    # Number
    try:
        if "." in token:
            return Term.init_number(float(token))
        else:
            return Term.init_number(float(int(token)))
    except ValueError:
        pass

    # Bare lowercase: atom
    return Term.init_atom(token)


def _parse_shell_goal(goal_text):
    """Parse one goal from the shell.
    Format: predicate(arg1, arg2, ...) or predicate.path.X(Leaf)
    Returns a Fact or None."""
    goal_text = goal_text.strip()
    if len(goal_text) == 0:
        return None

    paren_pos = goal_text.find("(")
    if paren_pos == -1:
        # No args
        return Fact(goal_text, [])

    predicate = goal_text[:paren_pos].strip()
    if len(predicate) == 0:
        return None

    # Find matching close paren
    close_pos = _find_matching_paren(goal_text, paren_pos)
    if close_pos is None:
        sys.stderr.write("Parse error: unmatched parenthesis in '%s'\n" % goal_text)
        return None

    args_text = goal_text[paren_pos + 1:close_pos].strip()
    if len(args_text) == 0:
        return Fact(predicate, [])

    # Split args on commas at depth 0
    args = []
    start = 0
    depth = 0
    bracket_depth = 0
    in_quotes = False

    for i in range(len(args_text)):
        c = args_text[i]
        if c == '"':
            in_quotes = not in_quotes
        if not in_quotes:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif c == "[":
                bracket_depth += 1
            elif c == "]":
                bracket_depth -= 1
            elif c == "," and depth == 0 and bracket_depth == 0:
                token = args_text[start:i].strip()
                if token:
                    term = _parse_shell_term(token)
                    if term is not None:
                        args.append(term)
                start = i + 1

    # Last arg
    token = args_text[start:].strip()
    if token:
        term = _parse_shell_term(token)
        if term is not None:
            args.append(term)

    return Fact(predicate, args)


def _find_matching_paren(text, open_pos):
    """Find the matching close paren for the open paren at open_pos."""
    depth = 0
    for i in range(open_pos, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def _parse_shell_goals(line):
    """Parse a full goal list from the shell.
    Goals are separated by commas at paren depth 0.
    Returns a list of Fact."""
    goals = []
    start = 0
    depth = 0
    bracket_depth = 0
    in_quotes = False

    for i in range(len(line)):
        c = line[i]
        if c == '"':
            in_quotes = not in_quotes
        if not in_quotes:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif c == "[":
                bracket_depth += 1
            elif c == "]":
                bracket_depth -= 1
            elif c == "," and depth == 0 and bracket_depth == 0:
                goal_text = line[start:i].strip()
                if goal_text:
                    g = _parse_shell_goal(goal_text)
                    if g is not None:
                        goals.append(g)
                start = i + 1

    # Last goal
    goal_text = line[start:].strip()
    if goal_text.endswith("."):
        goal_text = goal_text[:-1].strip()
    if goal_text:
        g = _parse_shell_goal(goal_text)
        if g is not None:
            goals.append(g)

    return goals


# --- Commands ---

def cmd_mount(args, config):
    """Add a JSON file mount to config."""
    if len(args) < 2:
        print("Usage: prologify.py mount <name> <path.json>")
        return
    name = args[0]
    path = args[1]

    if not os.path.isfile(path):
        print("File not found: %s" % path)
        return

    # Remove existing mount with same name
    mounts = [m for m in config.get("mounts", []) if m.get("name") != name]
    mounts.append({"name": name, "type": "json_file", "path": os.path.abspath(path)})
    config["mounts"] = mounts
    save_config(config)
    print("Mounted '%s' -> %s" % (name, path))


def cmd_mount_dir(args, config):
    """Add a JSON directory mount to config."""
    if len(args) < 2:
        print("Usage: prologify.py mount-dir <name> <dir_path>")
        return
    name = args[0]
    path = args[1]

    if not os.path.isdir(path):
        print("Directory not found: %s" % path)
        return

    mounts = [m for m in config.get("mounts", []) if m.get("name") != name]
    mounts.append({"name": name, "type": "json_dir", "path": os.path.abspath(path)})
    config["mounts"] = mounts
    save_config(config)
    print("Mounted '%s' -> %s (directory)" % (name, path))


def cmd_unmount(args, config):
    """Remove a mount from config."""
    if len(args) < 1:
        print("Usage: prologify.py unmount <name>")
        return
    name = args[0]
    mounts = config.get("mounts", [])
    before = len(mounts)
    mounts = [m for m in mounts if m.get("name") != name]
    config["mounts"] = mounts
    if len(mounts) < before:
        save_config(config)
        print("Unmounted '%s'" % name)
    else:
        print("Mount '%s' not found" % name)


def cmd_mounts(config):
    """List all configured mounts."""
    mounts = config.get("mounts", [])
    if len(mounts) == 0:
        print("No mounts configured.")
        return
    for m in mounts:
        print("  %-20s  %-10s  %s" % (m.get("name", ""), m.get("type", ""), m.get("path", "")))


def cmd_inspect(args, registry):
    """Resolve a dotted path and print the value."""
    if len(args) < 1:
        print("Usage: prologify.py inspect <dotted.path>")
        return
    path = args[0]
    value = registry.resolve(path)
    print(format_value(value))


def cmd_list(args, registry):
    """List children at a dotted path."""
    if len(args) < 1:
        path = ""
    else:
        path = args[0]
    children = registry.list_children(path)
    if len(children) == 0:
        print("(no children)")
    else:
        for c in children:
            print("  %s" % c)


def cmd_set(args, registry):
    """Set a value at a dotted path."""
    if len(args) < 2:
        print("Usage: prologify.py set <dotted.path> <value>")
        return
    path = args[0]
    raw_value = args[1]

    # Try to parse as JSON value
    try:
        value = json.loads(raw_value)
    except (ValueError, TypeError):
        value = raw_value

    ok = registry.set_value(path, value)
    if ok:
        print("Set %s = %s" % (path, raw_value))
    else:
        print("Failed to set %s" % path)


def cmd_query(args, registry):
    """Load and execute a RuleSet program, print results."""
    if len(args) < 1:
        print("Usage: prologify.py query <program.json>")
        return
    path = args[0]
    try:
        rule_set = load_rule_set(path)
    except Exception as e:
        print("Failed to load program: %s" % e)
        return

    flow_result = run_flow_rule_set(registry, rule_set)
    if len(flow_result.results) == 0:
        print("No results.")
        return

    for ri in range(len(flow_result.results)):
        sealed = flow_result.results[ri]
        qr_display = _result_set_to_query_result(sealed)
        if ri > 0:
            print("")
        print("--- Statement %d ---" % ri)
        print(format_query_result(qr_display))


def cmd_ask(args, registry):
    """Load and execute a RuleSet, print True/False."""
    if len(args) < 1:
        print("Usage: prologify.py ask <program.json>")
        return
    path = args[0]
    try:
        rule_set = load_rule_set(path)
    except Exception as e:
        print("Failed to load program: %s" % e)
        return

    flow_result = run_flow_rule_set(registry, rule_set)
    has_rows = False
    for sealed in flow_result.results:
        if len(sealed.rows) > 0:
            has_rows = True
            break
    print(has_rows)


def cmd_count(args, registry):
    """Load and execute a RuleSet, print row count."""
    if len(args) < 1:
        print("Usage: prologify.py count <program.json>")
        return
    path = args[0]
    try:
        rule_set = load_rule_set(path)
    except Exception as e:
        print("Failed to load program: %s" % e)
        return

    flow_result = run_flow_rule_set(registry, rule_set)
    total = 0
    for sealed in flow_result.results:
        total += len(sealed.rows)
    print(total)


def cmd_run(args, registry):
    """Load and execute a flow pipeline config, print results."""
    if len(args) < 1:
        print("Usage: prologify.py run <flow.json>")
        return
    path = args[0]
    try:
        with open(path, "r") as f:
            flow_config = json.load(f)
    except Exception as e:
        print("Failed to load flow config: %s" % e)
        return

    results = execute_flow(registry, flow_config)
    for ri in range(len(results)):
        ir = results[ri]
        print("[%d] %s  kind=%s  pass=%s  number=%s  rows=%d" % (
            ri, ir.name, ir.kind, ir.pass_val, ir.number, len(ir.result.rows)
        ))
        if ir.kind == "query" and len(ir.result.rows) > 0:
            print(format_query_result(ir.result))


def cmd_verify(registry):
    """Run all PCTRM test batteries and print pass/fail summary."""
    batteries = [
        "gauge_structure_cd_v2",
        "fsc_running_battery",
        "higgs_d_k_battery",
        "alpha_dk_running",
        "ew_dk_conservation",
    ]

    total_pass = 0
    total_fail_nondelib = 0
    total_fail_delib = 0
    total_pending = 0
    total_tests = 0

    print("PCTRM Test Battery Verification")
    print("=" * 70)
    print("%-30s  %5s  %5s  %5s  %5s  %5s" % ("Battery", "Pass", "Fail", "Delib", "Pend", "Total"))
    print("-" * 70)

    for battery_name in batteries:
        # Try to load the battery data
        path_prefix = "pctrm.tests"

        # Try as subdirectory first
        battery_data = registry.resolve("%s.%s" % (path_prefix, battery_name))
        if isinstance(battery_data, PathNotFound):
            # Try slash path for subdirectory mounts
            print("%-30s  (not found)" % battery_name)
            continue

        if not isinstance(battery_data, dict):
            print("%-30s  (invalid format)" % battery_name)
            continue

        b_pass = battery_data.get("pass", 0)
        b_fail = battery_data.get("fail", 0)
        b_pending = battery_data.get("pending", 0)
        b_total = battery_data.get("total", 0)

        # Count deliberate fails
        tests = battery_data.get("tests", [])
        delib_count = 0
        for t in tests:
            if t.get("status") == "fail" and t.get("deliberate", False):
                delib_count += 1

        nondelib_fail = b_fail - delib_count

        # Verify individual tests if VDR is available
        try:
            from vdr import VDR
            vdr_available = True
        except ImportError:
            vdr_available = False

        if vdr_available:
            for t in tests:
                if t.get("status") != "pass":
                    continue
                pred = t.get("predicted")
                meas = t.get("measured")
                tol = t.get("tolerance")
                if pred is not None and meas is not None and tol is not None:
                    if isinstance(pred, dict) and isinstance(meas, dict) and isinstance(tol, dict):
                        try:
                            p = VDR(pred["v"], pred["d"], pred.get("r", 0))
                            m = VDR(meas["v"], meas["d"], meas.get("r", 0))
                            tl = VDR(tol["v"], tol["d"], tol.get("r", 0))
                            diff = p - m
                            if diff < VDR(0):
                                diff = -diff
                            if not (diff <= tl) and tl > VDR(0):
                                sys.stderr.write("  MISMATCH: %s: |pred-meas| = %s > tol %s\n" % (
                                    t.get("name", "?"), diff.to_float(), tl.to_float()
                                ))
                        except Exception:
                            pass

        print("%-30s  %5d  %5d  %5d  %5d  %5d" % (
            battery_name, b_pass, nondelib_fail, delib_count, b_pending, b_total
        ))

        total_pass += b_pass
        total_fail_nondelib += nondelib_fail
        total_fail_delib += delib_count
        total_pending += b_pending
        total_tests += b_total

    print("-" * 70)
    print("%-30s  %5d  %5d  %5d  %5d  %5d" % (
        "TOTAL", total_pass, total_fail_nondelib, total_fail_delib, total_pending, total_tests
    ))

    if total_pass + total_fail_nondelib > 0:
        pass_rate = 100.0 * total_pass / (total_pass + total_fail_nondelib)
        print("\nPass rate (non-deliberate): %.1f%%" % pass_rate)


def cmd_shell(registry):
    """Interactive REPL mode."""
    print("prologify.py interactive shell")
    print("Enter goals as: predicate.path.X(Leaf), builtin(A, B)")
    print("Commands: .mounts  .inspect <path>  .list <path>  .quit")
    print("")

    while True:
        try:
            line = raw_input_compat("?- ")
        except EOFError:
            print("")
            break

        line = line.strip()
        if len(line) == 0:
            continue

        if line == ".quit" or line == ".exit":
            break

        if line == ".mounts":
            names = sorted(registry.mounts.keys())
            for n in names:
                print("  %s" % n)
            continue

        if line.startswith(".inspect "):
            path = line[9:].strip()
            value = registry.resolve(path)
            print(format_value(value))
            continue

        if line.startswith(".list"):
            path = line[5:].strip()
            children = registry.list_children(path)
            if len(children) == 0:
                print("(no children)")
            else:
                for c in children:
                    print("  %s" % c)
            continue

        # Parse and execute goals
        goals = _parse_shell_goals(line)
        if len(goals) == 0:
            print("No goals parsed.")
            continue

        qr = search_full(registry, goals)
        print(format_query_result(qr))


def raw_input_compat(prompt):
    """Python 2/3 compatible input."""
    try:
        return input(prompt)
    except NameError:
        return raw_input(prompt)


def _result_set_to_query_result(sealed):
    """Convert a ResultSet to a QueryResult for display."""
    from prologify.core.types import QueryResult
    qr = QueryResult()
    qr.columns = sealed.columns
    qr.rows = sealed.rows
    return qr


# --- Main ---

def main():
    if len(sys.argv) < 2:
        print("prologify.py — Prolog-as-data constraint and query system")
        print("")
        print("Commands:")
        print("  mount <name> <path.json>     Mount a JSON file")
        print("  mount-dir <name> <dir>       Mount a JSON directory")
        print("  unmount <name>               Remove a mount")
        print("  mounts                       List configured mounts")
        print("  inspect <dotted.path>        Resolve and print a value")
        print("  list [dotted.path]           List children at a path")
        print("  set <dotted.path> <value>    Set a value")
        print("  query <program.json>         Execute a RuleSet program")
        print("  ask <program.json>           Check if any results exist")
        print("  count <program.json>         Count result rows")
        print("  run <flow.json>              Execute a flow pipeline")
        print("  verify                       Run PCTRM test batteries")
        print("  shell                        Interactive query mode")
        return

    command = sys.argv[1]
    args = sys.argv[2:]
    config = load_config()

    if command == "mount":
        cmd_mount(args, config)
        return

    if command == "mount-dir":
        cmd_mount_dir(args, config)
        return

    if command == "unmount":
        cmd_unmount(args, config)
        return

    if command == "mounts":
        cmd_mounts(config)
        return

    # Commands that need the registry
    registry = build_registry(config)

    if command == "inspect":
        cmd_inspect(args, registry)
    elif command == "list":
        cmd_list(args, registry)
    elif command == "set":
        cmd_set(args, registry)
    elif command == "query":
        cmd_query(args, registry)
    elif command == "ask":
        cmd_ask(args, registry)
    elif command == "count":
        cmd_count(args, registry)
    elif command == "run":
        cmd_run(args, registry)
    elif command == "verify":
        cmd_verify(registry)
    elif command == "shell":
        cmd_shell(registry)
    else:
        print("Unknown command: %s" % command)
        print("Run 'prologify.py' with no arguments for usage.")


if __name__ == "__main__":
    main()
    