# plf/repl.py
# REPL loop with session state, history, readline integration.
# Executes PLF syntax interactively.

import os
import sys

from prologify.core.types import Term, Fact, Rule, RuleSet, PathNotFound
from prologify.core.enums import TermType
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.mount_registry import MountRegistry
from prologify.engine.silog_query import search_full, run_flow, run_flow_rule_set
from prologify.engine.silog_saturation import run_saturation
from prologify.engine.silog_engine import EvalState, Relation
from prologify.display import format_query_result, format_value
from prologify.plf.tokens import TT
from prologify.plf.tokenizer import tokenize
from prologify.plf.parser import parse_text, parse_to_rule_set


class ReplState:
    """Accumulated session state for the REPL."""

    def __init__(self):
        self.registry = MountRegistry()
        self.headed_rules = []       # list of (Rule, source_label) tuples
        self.relations = []          # accumulated Relation objects from saturation
        self.imports = {}            # plf_name -> registration dict
        self.aliases = {}            # unicode -> ascii, ascii -> unicode
        self.last_result = None      # last QueryResult
        self.history = []            # list of input strings
        self.rule_count = 0          # counter for source labels
        self.saturated = False       # True if relations are up to date


def _auto_detect_mount_type(path):
    """Detect whether a path is a file or directory for mount creation."""
    if os.path.isdir(path):
        return "dir"
    if os.path.isfile(path):
        return "file"
    return None


def _handle_mount(state, args):
    """Process :mount directive."""
    if len(args) < 2:
        sys.stderr.write("Usage: :mount <name> <path>\n")
        sys.stderr.write("       :mount <name> vdr_constants\n")
        sys.stderr.write("       :mount <name> class <module.callable>\n")
        return

    name_type, name = args[0]
    second_type, second_val = args[1]

    mount_name = str(name)

    # Special mount types
    if str(second_val) == "vdr_constants":
        try:
            from prologify.mount.vdr_constants_mount import VdrConstantMount
            mount = VdrConstantMount()
            # Override mount name if different from default
            if mount_name != "vdr_constants":
                mount.mount_name = mount_name
            state.registry.register(mount)
            print("Mounted '%s' (vdr_constants)" % mount_name)
        except ImportError:
            sys.stderr.write("Error: vdr-math not installed\n")
        return

    if str(second_val) == "class" and len(args) >= 3:
        third_type, third_val = args[2]
        module_path = str(third_val)
        try:
            parts = module_path.rsplit(".", 1)
            if len(parts) == 2:
                mod = __import__(parts[0], fromlist=[parts[1]])
                callable_obj = getattr(mod, parts[1])
                from prologify.mount.class_mount import ClassMount
                if callable(callable_obj):
                    mount = ClassMount(mount_name, callable_obj)
                    state.registry.register(mount)
                    print("Mounted '%s' (class: %s)" % (mount_name, module_path))
                else:
                    sys.stderr.write("Error: %s is not callable\n" % module_path)
            else:
                sys.stderr.write("Error: class mount requires module.callable format\n")
        except Exception as e:
            sys.stderr.write("Error mounting class: %s\n" % e)
        return

    # File or directory path
    path = str(second_val)
    from prologify.mount.path_fallback import resolve_mount_path
    resolved, tried = resolve_mount_path(path)
    if resolved is not None:
        path = resolved
    mount_type = _auto_detect_mount_type(path)

    if mount_type is None:
        sys.stderr.write("Mount error: could not find '%s'\n" % str(second_val))
        if tried is not None:
            for t in tried:
                sys.stderr.write("  Tried: %s\n" % t)
        return

    if mount_type == "dir":
        mount = JsonDirMount(mount_name, path)
        state.registry.register(mount)
        print("Mounted '%s' -> %s (directory)" % (mount_name, path))
    else:
        mount = JsonFileMount(mount_name, path)
        if mount.load():
            state.registry.register(mount)
            print("Mounted '%s' -> %s (file)" % (mount_name, path))
        else:
            sys.stderr.write("Error: failed to load %s\n" % path)


def _handle_unmount(state, args):
    """Process :unmount directive."""
    if len(args) < 1:
        sys.stderr.write("Usage: :unmount <name>\n")
        return
    name = str(args[0][1])
    if state.registry.unregister(name):
        print("Unmounted '%s'" % name)
    else:
        sys.stderr.write("Mount '%s' not found\n" % name)


def _handle_mounts(state):
    """Process :mounts directive."""
    names = sorted(state.registry.mounts.keys())
    if len(names) == 0:
        print("No mounts configured.")
        return
    for n in names:
        print("  %s" % n)


def _handle_inspect(state, args):
    """Process :inspect directive."""
    if len(args) < 1:
        sys.stderr.write("Usage: :inspect <dotted.path>\n")
        return
    path = str(args[0][1])
    value = state.registry.resolve(path)
    print(format_value(value))


def _handle_list(state, args):
    """Process :list directive."""
    if len(args) < 1:
        path = ""
    else:
        path = str(args[0][1])
    children = state.registry.list_children(path)
    if len(children) == 0:
        print("(no children)")
    else:
        for c in children:
            print("  %s" % c)


def _handle_set(state, args):
    """Process :set directive."""
    if len(args) < 2:
        sys.stderr.write("Usage: :set <dotted.path> <value>\n")
        return
    path = str(args[0][1])
    val_type, val = args[1]

    if val_type == "int":
        value = val
    elif val_type == "vdr":
        # val is a Term
        if hasattr(val, "vdr_value") and val.vdr_value is not None:
            value = {"v": val.vdr_value.v, "d": val.vdr_value.d, "r": 0}
        else:
            value = val
    elif val_type == "string":
        value = val
    else:
        value = str(val)

    ok = state.registry.set_value(path, value)
    if ok:
        print("Set %s" % path)
    else:
        sys.stderr.write("Failed to set %s\n" % path)


def _handle_import(state, args):
    """Process :import directive.
    Format: :import module.function as plf_name"""
    if len(args) < 3:
        sys.stderr.write("Usage: :import <module.function> as <name>\n")
        return

    module_path = str(args[0][1])
    # Find 'as' keyword
    as_index = -1
    for i in range(1, len(args)):
        if str(args[i][1]) == "as":
            as_index = i
            break

    if as_index == -1 or as_index + 1 >= len(args):
        sys.stderr.write("Usage: :import <module.function> as <name>\n")
        return

    plf_name = str(args[as_index + 1][1])

    # Split module path into module and function
    parts = module_path.rsplit(".", 1)
    if len(parts) != 2:
        sys.stderr.write("Error: import path must be module.function\n")
        return

    mod_name = parts[0]
    fn_name = parts[1]

    # Verify the import works
    try:
        mod = __import__(mod_name, fromlist=[fn_name])
        fn = getattr(mod, fn_name)
        if not callable(fn):
            sys.stderr.write("Error: %s.%s is not callable\n" % (mod_name, fn_name))
            return
    except ImportError as e:
        sys.stderr.write("Error: cannot import %s: %s\n" % (mod_name, e))
        return
    except AttributeError as e:
        sys.stderr.write("Error: %s has no attribute %s\n" % (mod_name, fn_name))
        return

    state.imports[plf_name] = {
        "plf_name": plf_name,
        "module": mod_name,
        "function": fn_name,
        "callable": fn,
    }
    print("Imported %s as '%s'" % (module_path, plf_name))


def _handle_load(state, args):
    """Process :load directive. Load and execute a PLF file."""
    if len(args) < 1:
        sys.stderr.write("Usage: :load <filename.plf>\n")
        return
    path = str(args[0][1])
    if not os.path.isfile(path):
        sys.stderr.write("File not found: %s\n" % path)
        return

    try:
        with open(path, "r") as f:
            source = f.read()
    except IOError as e:
        sys.stderr.write("Error reading %s: %s\n" % (path, e))
        return

    print("Loading %s..." % path)
    _execute_source(state, source, path)


def _handle_save(state, args):
    """Process :save directive. Save current session rules to a PLF file."""
    if len(args) < 1:
        sys.stderr.write("Usage: :save <filename.plf>\n")
        return
    path = str(args[0][1])

    lines = []
    lines.append("%% Saved prologify session")
    lines.append("")

    # Save mount directives
    for name in sorted(state.registry.mounts.keys()):
        mount = state.registry.mounts[name]
        if hasattr(mount, "dir_path"):
            lines.append(':mount %s "%s"' % (name, mount.dir_path))
        elif hasattr(mount, "file_path"):
            lines.append(':mount %s "%s"' % (name, mount.file_path))
        elif name == "vdr_constants":
            lines.append(":mount %s vdr_constants" % name)

    if len(state.registry.mounts) > 0:
        lines.append("")

    # Save imports
    for plf_name in sorted(state.imports.keys()):
        reg = state.imports[plf_name]
        lines.append(":import %s.%s as %s" % (reg["module"], reg["function"], plf_name))

    if len(state.imports) > 0:
        lines.append("")

    # Save headed rules
    for rule, source in state.headed_rules:
        line = _rule_to_plf(rule)
        if line is not None:
            lines.append(line)

    lines.append("")

    try:
        with open(path, "w") as f:
            f.write("\n".join(lines))
        print("Saved to %s" % path)
    except IOError as e:
        sys.stderr.write("Error writing %s: %s\n" % (path, e))


def _rule_to_plf(rule):
    """Convert a Rule back to PLF text. Returns string or None."""
    if not rule.head:
        return None

    head_args = []
    for a in rule.head_fact.args:
        head_args.append(_term_to_plf(a))

    body_parts = []
    for g in rule.body:
        args_text = ", ".join([_term_to_plf(a) for a in g.args])
        if len(g.args) > 0:
            body_parts.append("%s(%s)" % (g.predicate, args_text))
        else:
            body_parts.append(g.predicate)

    head_text = "%s(%s)" % (rule.head, ", ".join(head_args))
    body_text = ", ".join(body_parts)
    return "%s :- %s." % (head_text, body_text)


def _term_to_plf(term):
    """Convert a Term to PLF text representation."""
    if term.term_type == TermType.Variable:
        return term.variable_name
    if term.term_type == TermType.Atom:
        # Quote if contains special characters
        if " " in term.atom_str or "," in term.atom_str:
            return '"%s"' % term.atom_str
        return '"%s"' % term.atom_str
    if term.term_type == TermType.Number:
        int_val = int(term.number_value)
        if float(int_val) == term.number_value:
            return str(int_val)
        return str(term.number_value)
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return "(%d, %d)" % (term.vdr_value.v, term.vdr_value.d)
    if term.term_type == TermType.List:
        items = [_term_to_plf(i) for i in term.list_items]
        return "[%s]" % ", ".join(items)
    return str(term.to_text())


def _handle_help(state, args):
    """Process :help directive."""
    if len(args) == 0:
        _print_repl_help()
        return

    topic = str(args[0][1])

    from prologify.plf.help_system import lookup, list_category, list_top, search, format_entry, format_category, format_search_results

    if topic == "?":
        if len(args) >= 2:
            keyword = str(args[1][1])
            matches = search(keyword)
            if len(matches) == 0:
                print("No results for '%s'" % keyword)
            else:
                print(format_search_results(matches))
        else:
            print("Usage: :help ? <keyword>")
        return

    # Try direct lookup
    entry = lookup(topic)
    if entry is not None:
        print(format_entry(entry))
        return

    # Try category listing
    cats = list_category(topic)
    if len(cats) > 0:
        print(format_category(topic, cats))
        return

    # Try top-level listing
    if topic == "all" or topic == "topics":
        tops = list_top()
        print("")
        for name, title in tops:
            print("  %-16s  %s" % (name, title))
        print("")
        return

    print("No help found for '%s'. Try :help ? %s to search." % (topic, topic))


def _print_help_entry(entry):
    """Format and print one help entry."""
    print("")
    print("  %s — %s" % (entry.get("name", "?"), entry.get("title", "")))
    cat = entry.get("category", "")
    if cat:
        print("  Category: %s" % cat)
    print("")

    syntax = entry.get("syntax", "")
    if syntax:
        print("  Syntax:")
        print("    %s" % syntax)
        print("")

    desc = entry.get("description", "")
    if desc:
        lines = desc.split(". ")
        for line in lines:
            line = line.strip()
            if line:
                if not line.endswith("."):
                    line += "."
                print("  %s" % line)
        print("")

    args_list = entry.get("args", [])
    if len(args_list) > 0:
        print("  Arguments:")
        for a in args_list:
            default = a.get("default", None)
            if default is not None:
                print("    %-12s : %-6s  %s (default: %s)" % (
                    a.get("name", ""), a.get("type", ""), a.get("desc", ""), default))
            else:
                print("    %-12s : %-6s  %s" % (
                    a.get("name", ""), a.get("type", ""), a.get("desc", "")))
        print("")

    ret = entry.get("returns", None)
    if ret is not None:
        print("  Returns:")
        print("    %-6s  %s" % (ret.get("type", ""), ret.get("desc", "")))
        print("")

    examples = entry.get("examples", [])
    if len(examples) > 0:
        print("  Examples:")
        for ex in examples:
            line = "    %s" % ex.get("input", "")
            out = ex.get("output", "")
            if out:
                line += "  ->  %s" % out
            print(line)
            note = ex.get("note", "")
            if note:
                print("      %s" % note)
        print("")

    notes = entry.get("notes", "")
    if notes:
        print("  Notes:")
        print("    %s" % notes)
        print("")

    related = entry.get("related", [])
    if len(related) > 0:
        print("  See also: %s" % ", ".join(["help %s" % r for r in related]))
        print("")


def _print_repl_help():
    """Print the REPL command summary."""
    print("")
    print("  prologify REPL — PLF syntax")
    print("")
    print("  Queries:")
    print("    ?- goal1, goal2, goal3.                Execute a query")
    print("    head(A, B) :- goal1, goal2.            Define a headed rule")
    print("")
    print("  Directives:")
    print("    :mount <name> <path>                   Mount a data source")
    print("    :unmount <name>                        Remove a mount")
    print("    :mounts                                List mounted sources")
    print("    :inspect <dotted.path>                 Resolve and print a value")
    print("    :list <dotted.path>                    List children at path")
    print("    :set <path> <value>                    Write a value")
    print("    :import <module.fn> as <name>          Import Python function")
    print("    :load <filename.plf>                   Load and execute PLF file")
    print("    :save <filename.plf>                   Save session rules")
    print("    :help [topic]                          Show help")
    print("    :help ? <keyword>                      Search help")
    print("    :quit                                  Exit")
    print("")
    print("  Operators:")
    print("    A + B, A - B, A * B, A / B, A % B      Arithmetic")
    print("    A ** B                                  Exponentiation")
    print("    A == B, A != B, A < B, A > B            Comparison")
    print("    A <= B, A >= B                          Comparison")
    print("    A ~= B @ Tol                            Approximate equality")
    print("    !goal                                   Negation")
    print("")
    print("  VDR literals:")
    print("    (1, 3)           VDR(1, 3, 0) = exact 1/3")
    print("    (13, 264, 0)     VDR(13, 264, 0)")
    print("    3.14             Converted to VDR(314, 100)")
    print("")


def _execute_source(state, source, label="input"):
    """Parse and execute PLF source text within session state."""
    result = parse_text(source)

    # Report parse errors
    for err in result.errors:
        sys.stderr.write("Parse error: L%d:%d: %s\n" % (err.line, err.col, err.message))

    if len(result.errors) > 0:
        return

    # Process directives
    for dir_type, args in result.directives:
        _process_directive(state, dir_type, args)

    # Register headed rules
    for rule in result.rules:
        state.rule_count += 1
        source_label = "%s.rule.%d" % (label, state.rule_count)
        state.headed_rules.append((rule, source_label))
        state.saturated = False
        head_args = ", ".join([_term_to_plf(a) for a in rule.head_fact.args])
        print("Rule: %s(%s)" % (rule.head, head_args))

    # Run saturation if there are unsaturated headed rules
    if not state.saturated and len(state.headed_rules) > 0:
        state.relations = run_saturation(
            state.registry, state.headed_rules, state.relations
        )
        state.saturated = True

    # Execute queries
    for query_rule in result.queries:
        _execute_query(state, query_rule)


def _execute_query(state, query_rule):
    """Execute one query rule and display results."""
    from prologify.core.types import QueryResult
    from prologify.engine.silog_analysis import ColumnMap, analyze_statement
    from prologify.engine.silog_engine import EvalState, eval_statement, copy_row

    # Analyze and evaluate the query with access to saturated relations
    columns = ColumnMap()
    templates = []
    rule = query_rule
    stmt = analyze_statement(columns, rule, "repl_query", state.registry, 0, templates)

    es = EvalState()
    es.columns = columns
    es.statement = stmt
    es.registry = state.registry
    es.relations = state.relations
    es.templates = templates

    # Wire up registered functions if any
    if len(state.imports) > 0:
        from prologify.plf.importer import FunctionRegistry
        fn_reg = FunctionRegistry()
        fn_reg.register_all(list(state.imports.values()))
        es.fn_registry = fn_reg

    rows = eval_statement(es)

    qr = QueryResult()
    qr.columns = list(columns.names)
    qr.rows = rows

    state.last_result = qr
    print(format_query_result(qr))


def _process_directive(state, dir_type, args):
    """Route a directive to its handler."""
    if dir_type == TT.DIR_MOUNT:
        _handle_mount(state, args)
    elif dir_type == TT.DIR_UNMOUNT:
        _handle_unmount(state, args)
    elif dir_type == TT.DIR_MOUNTS:
        _handle_mounts(state)
    elif dir_type == TT.DIR_INSPECT:
        _handle_inspect(state, args)
    elif dir_type == TT.DIR_LIST:
        _handle_list(state, args)
    elif dir_type == TT.DIR_SET:
        _handle_set(state, args)
    elif dir_type == TT.DIR_IMPORT:
        _handle_import(state, args)
    elif dir_type == TT.DIR_LOAD:
        _handle_load(state, args)
    elif dir_type == TT.DIR_SAVE:
        _handle_save(state, args)
    elif dir_type == TT.DIR_HELP:
        _handle_help(state, args)
    elif dir_type == TT.DIR_STDLIB:
        _handle_stdlib(state, args)
    elif dir_type == TT.DIR_ALIAS:
        _handle_alias(state, args)
    elif dir_type == TT.DIR_OUTPUT:
        _handle_output(state, args)
    elif dir_type == TT.DIR_EXPERIMENT:
        _handle_experiment(state, args)
    elif dir_type == TT.DIR_QUIT:
        raise SystemExit(0)


def _handle_output(state, args):
    """Process :output directive. Stores output for PLF experiments.
    Format: :output key variable ["notes"]"""
    if not hasattr(state, "_plf_outputs"):
        sys.stderr.write("Output: :output is only valid inside a PLF experiment\n")
        return
    # Actual processing is done by _process_output_directives in runner.py
    # This handler is a no-op during normal REPL use


def _handle_experiment(state, args):
    """Process :experiment directive.
    Subcommands: mount, list, run, runall, program, load, loadall,
    create, report, info, stale, deps."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment <subcommand> [args]\n")
        sys.stderr.write("  Subcommands: mount, list, run, runall, create, load, report, stale, deps\n")
        return

    subcmd = str(args[0][1])

    if subcmd == "mount":
        _experiment_mount(state, args[1:])
    elif subcmd == "list":
        _experiment_list(state)
    elif subcmd == "run":
        _experiment_run(state, args[1:])
    elif subcmd == "runall":
        _experiment_runall(state)
    elif subcmd == "create":
        _experiment_create(state, args[1:])
    elif subcmd == "load":
        _experiment_load(state, args[1:])
    elif subcmd == "loadall":
        _experiment_loadall(state)
    elif subcmd == "report":
        _experiment_report(state, args[1:])
    elif subcmd == "stale":
        _experiment_stale(state)
    elif subcmd == "deps":
        _experiment_deps(state, args[1:])
    elif subcmd == "program":
        _experiment_program(state, args[1:])
    else:
        sys.stderr.write("Unknown experiment subcommand: %s\n" % subcmd)


def _get_experiment_mount(state):
    """Get the ExperimentMount from the registry, or None."""
    from prologify.mount.experiment_mount import ExperimentMount
    for name, mount in state.registry.mounts.items():
        if isinstance(mount, ExperimentMount):
            return mount
    return None


def _get_experiment_root_dirs(state):
    """Get the root dirs from the ExperimentMount, or empty list."""
    em = _get_experiment_mount(state)
    if em is not None:
        return em.root_dirs
    return []


def _experiment_mount(state, args):
    """Mount an experiments directory."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment mount <path>\n")
        return

    path = str(args[0][1])
    from prologify.mount.path_fallback import resolve_mount_path
    resolved, tried = resolve_mount_path(path)
    if resolved is not None:
        path = resolved

    if not os.path.isdir(path):
        sys.stderr.write("Experiment mount error: not a directory: %s\n" % path)
        if tried is not None:
            for t in tried:
                sys.stderr.write("  Tried: %s\n" % t)
        return

    # Check if an ExperimentMount already exists
    em = _get_experiment_mount(state)
    if em is not None:
        if path not in em.root_dirs:
            em.root_dirs.insert(0, path)
        print("Experiment directory added: %s" % path)
    else:
        from prologify.mount.experiment_mount import ExperimentMount
        em = ExperimentMount("experiment", [path])
        em._parent_registry = state.registry
        state.registry.register(em)
        print("Experiments mounted: %s" % path)


def _experiment_list(state):
    """List all experiments with status."""
    em = _get_experiment_mount(state)
    if em is None:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    names = em._list_experiments()
    if len(names) == 0:
        print("No experiments found.")
        return

    max_name = max(len(n) for n in names)
    for name in names:
        status = em._experiment_status(name)
        print("  %-*s  [%s]" % (max_name, name, status))


def _experiment_run(state, args):
    """Run one experiment."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment run <name>\n")
        return

    exp_name = str(args[0][1])
    root_dirs = _get_experiment_root_dirs(state)
    if len(root_dirs) == 0:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    em = _get_experiment_mount(state)
    from prologify.experiment.runner import run_experiment, print_report
    r = run_experiment(exp_name, root_dirs, em)
    if r.success:
        for line in r.report_lines:
            print(line)
    else:
        sys.stderr.write("FAILED: %s\n" % r.error)


def _experiment_runall(state):
    """Run all experiments in dependency order."""
    root_dirs = _get_experiment_root_dirs(state)
    if len(root_dirs) == 0:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    em = _get_experiment_mount(state)
    from prologify.experiment.runner import run_all
    run_all(root_dirs, em)


def _experiment_create(state, args):
    """Create a new experiment from template."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment create <name>\n")
        return

    exp_name = str(args[0][1])
    em = _get_experiment_mount(state)
    if em is None:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    exp_dir = em.create_experiment(exp_name)
    if exp_dir is not None:
        print("Created experiment: %s" % exp_dir)


def _experiment_load(state, args):
    """Load an experiment module and register its functions."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment load <name>\n")
        return

    exp_name = str(args[0][1])
    root_dirs = _get_experiment_root_dirs(state)
    if len(root_dirs) == 0:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    from prologify.experiment.runner import load_experiment, register_experiment_functions
    from prologify.plf.importer import FunctionRegistry

    instance, err = load_experiment(exp_name, root_dirs)
    if instance is None:
        sys.stderr.write("Load failed: %s\n" % err)
        return

    if not hasattr(instance, "register"):
        print("Loaded %s (no functions to register)" % exp_name)
        return

    # Build or reuse a FunctionRegistry
    fn_reg = FunctionRegistry()
    fn_reg.register_all(list(state.imports.values()))

    count = register_experiment_functions(exp_name, instance, fn_reg)

    # Merge registered functions back into state.imports
    for plf_name, rf in fn_reg.functions.items():
        if plf_name not in state.imports:
            state.imports[plf_name] = {
                "plf_name": plf_name,
                "module": "",
                "function": rf.function_name,
                "callable": rf.callable_fn,
                "args_in": rf.args_in,
                "args_out": rf.args_out,
                "method": rf.is_method,
                "filter": rf.is_filter,
                "category": rf.category,
            }

    print("Loaded %s (%d functions registered)" % (exp_name, count))


def _experiment_loadall(state):
    """Load all experiment modules and register functions."""
    em = _get_experiment_mount(state)
    if em is None:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    names = em._list_experiments()
    total = 0
    for name in names:
        from prologify.experiment.runner import load_experiment, register_experiment_functions
        from prologify.plf.importer import FunctionRegistry
        instance, err = load_experiment(name, em.root_dirs)
        if instance is None:
            continue
        if not hasattr(instance, "register"):
            continue
        fn_reg = FunctionRegistry()
        fn_reg.register_all(list(state.imports.values()))
        count = register_experiment_functions(name, instance, fn_reg)
        for plf_name, rf in fn_reg.functions.items():
            if plf_name not in state.imports:
                state.imports[plf_name] = {
                    "plf_name": plf_name,
                    "module": "",
                    "function": rf.function_name,
                    "callable": rf.callable_fn,
                    "args_in": rf.args_in,
                    "args_out": rf.args_out,
                    "method": rf.is_method,
                    "filter": rf.is_filter,
                    "category": rf.category,
                }
        total += count
    print("Loaded all experiments (%d functions registered)" % total)


def _experiment_report(state, args):
    """Display report from saved output."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment report <name>\n")
        return

    exp_name = str(args[0][1])
    root_dirs = _get_experiment_root_dirs(state)
    from prologify.experiment.runner import _find_experiment_dir, print_auto_report
    exp_dir = _find_experiment_dir(exp_name, root_dirs)
    if exp_dir is None:
        sys.stderr.write("Experiment '%s' not found\n" % exp_name)
        return
    print_auto_report(exp_name, exp_dir)


def _experiment_stale(state):
    """List experiments with stale outputs."""
    em = _get_experiment_mount(state)
    if em is None:
        sys.stderr.write("No experiment directory mounted. Use :experiment mount <path>\n")
        return

    names = em._list_experiments()
    found = False
    for name in names:
        status = em._experiment_status(name)
        if status == "stale":
            print("  %s  [stale]" % name)
            found = True
    if not found:
        print("No stale experiments.")


def _experiment_deps(state, args):
    """Show dependency tree for one experiment."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment deps <name>\n")
        return

    exp_name = str(args[0][1])
    em = _get_experiment_mount(state)
    if em is None:
        sys.stderr.write("No experiment directory mounted.\n")
        return

    input_data = em._load_input(exp_name)
    if input_data is None:
        sys.stderr.write("Experiment '%s' not found\n" % exp_name)
        return

    meta = input_data.get("metadata", {})
    dep_list = list(meta.get("dependencies", []))

    # Also infer from imports
    import_section = input_data.get("import", {})
    for spec in import_section.values():
        if "experiment" in spec:
            dep = spec["experiment"]
            if dep not in dep_list:
                dep_list.append(dep)

    if len(dep_list) == 0:
        print("  %s: no dependencies" % exp_name)
    else:
        print("  %s depends on:" % exp_name)
        for dep in dep_list:
            status = em._experiment_status(dep)
            print("    %s  [%s]" % (dep, status))


def _experiment_program(state, args):
    """Run a program file (ordered list of experiments)."""
    if len(args) < 1:
        sys.stderr.write("Usage: :experiment program <name>\n")
        return

    prog_name = str(args[0][1])
    root_dirs = _get_experiment_root_dirs(state)
    if len(root_dirs) == 0:
        sys.stderr.write("No experiment directory mounted.\n")
        return

    # Look for program file in experiments/programs/
    prog_path = None
    for root in root_dirs:
        candidate = os.path.join(root, "programs", prog_name + ".json")
        if os.path.isfile(candidate):
            prog_path = candidate
            break
        candidate = os.path.join(root, "programs", prog_name)
        if os.path.isfile(candidate):
            prog_path = candidate
            break

    if prog_path is None:
        sys.stderr.write("Program '%s' not found\n" % prog_name)
        return

    em = _get_experiment_mount(state)
    from prologify.experiment.runner import run_program
    run_program(prog_path, root_dirs, em)


def _handle_stdlib(state, args):
    """Process :stdlib directive. Load a function registration file."""
    if len(args) < 1:
        sys.stderr.write("Usage: :stdlib <filename>\n")
        return
    source = str(args[0][1])

    try:
        from prologify.plf.stdlib_loader import load_stdlib
        entries = load_stdlib(source)
        count = 0
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.imports[plf_name] = entry
                count += 1
        print("Loaded %d functions from %s" % (count, source))
    except Exception as e:
        sys.stderr.write("Error loading stdlib: %s\n" % e)


def _handle_alias(state, args):
    """Process :alias directive."""
    if len(args) < 2:
        sys.stderr.write("Usage: :alias <symbol> <name>\n")
        return
    symbol = str(args[0][1])
    name = str(args[1][1])
    state.aliases[symbol] = name
    state.aliases[name] = symbol
    print("Alias: %s <-> %s" % (symbol, name))


def _handle_explain(state, args):
    """Process explain command."""
    if len(args) == 0:
        sys.stderr.write("Usage: explain 'goal_list'\n")
        return
    # Reconstruct the PLF text from args
    parts = []
    for arg_type, arg_val in args:
        parts.append(str(arg_val))
    source = " ".join(parts)
    # Strip surrounding quotes if present
    if len(source) >= 2 and source[0] == "'" and source[-1] == "'":
        source = source[1:-1]
    if len(source) >= 2 and source[0] == '"' and source[-1] == '"':
        source = source[1:-1]

    from prologify.plf.explain import explain
    output = explain(source, state.registry)
    print(output)


def _apply_aliases(state, text):
    """Replace alias symbols in input text."""
    for key in state.aliases:
        if key in text:
            text = text.replace(key, state.aliases[key])
    return text


def _input_compat(prompt):
    """Python 2/3 compatible input."""
    try:
        return input(prompt)
    except NameError:
        return raw_input(prompt)


def run_repl(registry=None):
    """Start the PLF REPL.
    If registry is provided, it is used as the initial mount state."""
    state = ReplState()
    if registry is not None:
        state.registry = registry

    # Try to set up readline for history
    try:
        import readline
        history_file = os.path.expanduser("~/.prologify_history")
        try:
            readline.read_history_file(history_file)
        except (IOError, OSError):
            pass
        readline.set_history_length(1000)
        _has_readline = True
    except ImportError:
        history_file = None
        _has_readline = False

    # Load built-in stdlib
    try:
        from prologify.plf.stdlib_loader import load_builtin_stdlib
        entries = load_builtin_stdlib()
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.imports[plf_name] = entry
    except ImportError:
        pass

    print("prologify REPL (PLF syntax)")
    print("Type :help for commands, :quit to exit.")
    print("")

    while True:
        try:
            line = _input_compat("?- ")
        except EOFError:
            print("")
            break
        except KeyboardInterrupt:
            print("")
            continue

        line = line.strip()
        if len(line) == 0:
            continue

        state.history.append(line)

        # Apply aliases
        line = _apply_aliases(state, line)

        # Quick command checks
        if line == ":quit" or line == ":exit":
            break

        if line == ":mounts":
            _handle_mounts(state)
            continue

        if line == ":help":
            _print_repl_help()
            continue

        if line.startswith("explain "):
            explain_text = line[8:].strip()
            _handle_explain(state, [("string", explain_text)])
            continue

        # Execute as PLF source
        try:
            _execute_source(state, line, "repl")
        except SystemExit:
            break
        except Exception as e:
            sys.stderr.write("Error: %s\n" % e)

    # Save readline history
    if _has_readline and history_file is not None:
        try:
            readline.write_history_file(history_file)
        except (IOError, OSError):
            pass
