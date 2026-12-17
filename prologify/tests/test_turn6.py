# tests/test_turn6.py
# Turn 6 tests: CLI, config, display, shell parser, integration.

import json
import os
import sys
import tempfile
import shutil
import subprocess

from prologify.core.types import Term, Fact, Rule, RuleSet, Row, QueryResult
from prologify.core.enums import TermType
from prologify.display import format_query_result, format_term, format_value, format_path_not_found
from prologify.core.types import PathNotFound
from prologify.engine.silog_helpers import v, atom, num, vdr_term


def _project_root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isfile(os.path.join(d, "prologify.py")):
            return d
        d = os.path.dirname(d)
    return os.path.dirname(os.path.abspath(__file__))


# --- Display tests ---

def test_format_term_number():
    assert format_term(num(42)) == "42"
    assert format_term(num(3.14)) == "3.14"
    print("PASS: test_format_term_number")


def test_format_term_atom():
    assert format_term(atom("hello")) == "hello"
    print("PASS: test_format_term_atom")


def test_format_term_variable():
    assert format_term(v("X")) == "(unbound)"
    print("PASS: test_format_term_variable")


def test_format_term_vdr():
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_format_term_vdr (vdr-math not installed)")
        return
    t = vdr_term(13, 264, 0)
    text = format_term(t)
    assert "[13, 264, 0]" in text, "got: %s" % text
    assert "0.04924" in text, "got: %s" % text
    print("PASS: test_format_term_vdr")


def test_format_query_result_basic():
    qr = QueryResult()
    qr.columns = ["Name", "Value"]
    qr.rows = [
        Row([atom("sword"), num(100)]),
        Row([atom("shield"), num(50)]),
    ]
    text = format_query_result(qr)
    assert "Name:atom" in text
    assert "Value:num" in text
    assert "sword" in text
    assert "100" in text
    assert "2 rows" in text
    print("PASS: test_format_query_result_basic")


def test_format_query_result_empty():
    qr = QueryResult()
    qr.columns = ["X"]
    qr.rows = []
    text = format_query_result(qr)
    assert "0 rows" in text
    print("PASS: test_format_query_result_empty")


def test_format_query_result_vdr():
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_format_query_result_vdr (vdr-math not installed)")
        return

    qr = QueryResult()
    qr.columns = ["Name", "Density"]
    qr.rows = [
        Row([atom("baryon"), vdr_term(13, 264, 0)]),
    ]
    text = format_query_result(qr)
    assert "Density:vdr" in text
    assert "[13, 264, 0]" in text
    print("PASS: test_format_query_result_vdr")


def test_format_path_not_found():
    pnf = PathNotFound("store.items.99.name", 2, "store.items", "99")
    text = format_path_not_found(pnf)
    assert "store.items.99.name" in text
    assert "99" in text
    assert "depth 2" in text
    print("PASS: test_format_path_not_found")


def test_format_value_vdr_dict():
    text = format_value({"v": 13, "d": 264, "r": 0})
    assert "[13, 264, 0]" in text
    assert "0.04924" in text
    print("PASS: test_format_value_vdr_dict")


def test_format_value_plain():
    assert format_value(42) == "42"
    assert format_value("hello") == "hello"
    assert format_value(True) == "True"
    print("PASS: test_format_value_plain")


# --- Shell parser tests ---

def test_shell_parse_simple_goal():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("store.items.X.name(Name)")
    assert len(goals) == 1
    assert goals[0].predicate == "store.items.X.name"
    assert len(goals[0].args) == 1
    assert goals[0].args[0].term_type == TermType.Variable
    assert goals[0].args[0].variable_name == "Name"
    print("PASS: test_shell_parse_simple_goal")


def test_shell_parse_multiple_goals():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals('store.items.X.name(Name), gte(Value, 50)')
    assert len(goals) == 2
    assert goals[0].predicate == "store.items.X.name"
    assert goals[1].predicate == "gte"
    assert len(goals[1].args) == 2
    print("PASS: test_shell_parse_multiple_goals")


def test_shell_parse_number_arg():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("gte(X, 42)")
    assert len(goals) == 1
    assert goals[0].args[1].term_type == TermType.Number
    assert goals[0].args[1].number_value == 42.0
    print("PASS: test_shell_parse_number_arg")


def test_shell_parse_atom_arg():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals('eq(Name, "sword")')
    assert len(goals) == 1
    assert goals[0].args[1].term_type == TermType.Atom
    assert goals[0].args[1].atom_str == "sword"
    print("PASS: test_shell_parse_atom_arg")


def test_shell_parse_vdr_arg():
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_shell_parse_vdr_arg (vdr-math not installed)")
        return

    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("eq(X, [13, 264, 0])")
    assert len(goals) == 1
    assert goals[0].args[1].term_type == TermType.Vdr
    assert goals[0].args[1].vdr_value == VDR(13, 264)
    print("PASS: test_shell_parse_vdr_arg")


def test_shell_parse_no_args():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("some_relation")
    assert len(goals) == 1
    assert goals[0].predicate == "some_relation"
    assert len(goals[0].args) == 0
    print("PASS: test_shell_parse_no_args")


def test_shell_parse_trailing_period():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("store.items.X.name(Name).")
    assert len(goals) == 1
    assert goals[0].predicate == "store.items.X.name"
    print("PASS: test_shell_parse_trailing_period")


def test_shell_parse_bare_atom():
    from prologify.prologify import _parse_shell_goals
    goals = _parse_shell_goals("eq(Name, sword)")
    assert len(goals) == 1
    # bare lowercase is an atom
    assert goals[0].args[1].term_type == TermType.Atom
    assert goals[0].args[1].atom_str == "sword"
    print("PASS: test_shell_parse_bare_atom")


# --- Config tests ---

def test_config_round_trip():
    from prologify.prologify import load_config, save_config
    old_cwd = os.getcwd()
    tmpdir = tempfile.mkdtemp()
    try:
        os.chdir(tmpdir)
        config = {"mounts": [{"name": "test", "type": "json_file", "path": "/tmp/test.json"}]}
        save_config(config)
        loaded = load_config()
        assert loaded["mounts"][0]["name"] == "test"
        assert loaded["mounts"][0]["path"] == "/tmp/test.json"
        print("PASS: test_config_round_trip")
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmpdir)


def test_config_missing_file():
    from prologify.prologify import load_config
    old_cwd = os.getcwd()
    tmpdir = tempfile.mkdtemp()
    try:
        os.chdir(tmpdir)
        config = load_config()
        assert config == {"mounts": []}
        print("PASS: test_config_missing_file")
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmpdir)


# --- Integration tests ---

def test_integration_gauge_saturation():
    """Run gauge_saturation example program end to end."""
    root = _project_root()
    program_path = os.path.join(root, "programs", "examples", "gauge_saturation.json")
    if not os.path.isfile(program_path):
        print("SKIP: test_integration_gauge_saturation (example not found)")
        return

    pctrm_data = os.path.join(root, "data", "pctrm")
    if not os.path.isdir(pctrm_data):
        print("SKIP: test_integration_gauge_saturation (data/pctrm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("pctrm", pctrm_data))

    rule_set = load_rule_set(program_path)
    flow_result = run_flow_rule_set(registry, rule_set)

    total_rows = 0
    for sealed in flow_result.results:
        total_rows += len(sealed.rows)

    assert total_rows == 1, "gauge saturation should produce 1 row (holds), got %d" % total_rows
    print("PASS: test_integration_gauge_saturation")


def test_integration_confirmed_predictions():
    """Run confirmed_predictions example program end to end."""
    root = _project_root()
    program_path = os.path.join(root, "programs", "examples", "confirmed_predictions.json")
    if not os.path.isfile(program_path):
        print("SKIP: test_integration_confirmed_predictions (example not found)")
        return

    pctrm_data = os.path.join(root, "data", "pctrm")
    if not os.path.isdir(pctrm_data):
        print("SKIP: test_integration_confirmed_predictions (data/pctrm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("pctrm", pctrm_data))

    rule_set = load_rule_set(program_path)
    flow_result = run_flow_rule_set(registry, rule_set)

    total_rows = 0
    for sealed in flow_result.results:
        total_rows += len(sealed.rows)

    assert total_rows >= 15, "should find at least 15 confirmed predictions, got %d" % total_rows
    print("PASS: test_integration_confirmed_predictions")


def test_integration_anomaly_cancellation():
    """Run anomaly_cancellation example program end to end."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_integration_anomaly_cancellation (vdr-math not installed)")
        return

    root = _project_root()
    program_path = os.path.join(root, "programs", "examples", "anomaly_cancellation.json")
    if not os.path.isfile(program_path):
        print("SKIP: test_integration_anomaly_cancellation (example not found)")
        return

    sm_data = os.path.join(root, "data", "sm")
    if not os.path.isdir(sm_data):
        print("SKIP: test_integration_anomaly_cancellation (data/sm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("sm", sm_data))

    rule_set = load_rule_set(program_path)
    flow_result = run_flow_rule_set(registry, rule_set)

    total_rows = 0
    for sealed in flow_result.results:
        total_rows += len(sealed.rows)

    assert total_rows == 1, "anomaly cancellation should produce 1 row (sums to zero), got %d" % total_rows
    print("PASS: test_integration_anomaly_cancellation")


def test_integration_hierarchy():
    """Run hierarchy_levels example program end to end."""
    root = _project_root()
    program_path = os.path.join(root, "programs", "examples", "hierarchy_levels.json")
    if not os.path.isfile(program_path):
        print("SKIP: test_integration_hierarchy (example not found)")
        return

    pctrm_data = os.path.join(root, "data", "pctrm")
    if not os.path.isdir(pctrm_data):
        print("SKIP: test_integration_hierarchy (data/pctrm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("pctrm", pctrm_data))

    rule_set = load_rule_set(program_path)
    flow_result = run_flow_rule_set(registry, rule_set)

    total_rows = 0
    for sealed in flow_result.results:
        total_rows += len(sealed.rows)

    assert total_rows == 7, "should list 7 hierarchy levels, got %d" % total_rows
    print("PASS: test_integration_hierarchy")


def test_integration_immediate_falsifiers():
    """Run immediate_falsifiers example program."""
    root = _project_root()
    program_path = os.path.join(root, "programs", "examples", "immediate_falsifiers.json")
    if not os.path.isfile(program_path):
        print("SKIP: test_integration_immediate_falsifiers (example not found)")
        return

    pctrm_data = os.path.join(root, "data", "pctrm")
    if not os.path.isdir(pctrm_data):
        print("SKIP: test_integration_immediate_falsifiers (data/pctrm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("pctrm", pctrm_data))

    rule_set = load_rule_set(program_path)
    flow_result = run_flow_rule_set(registry, rule_set)

    total_rows = 0
    for sealed in flow_result.results:
        total_rows += len(sealed.rows)

    assert total_rows == 7, "should find 7 immediate falsifiers, got %d" % total_rows
    print("PASS: test_integration_immediate_falsifiers")


def test_integration_display_output():
    """Verify display format for a query with mixed types."""
    from prologify.core.types import QueryResult, Row
    qr = QueryResult()
    qr.columns = ["Name", "Value", "Count"]
    qr.rows = [
        Row([atom("sword"), num(100), num(3)]),
        Row([atom("shield"), num(50), num(1)]),
        Row([atom("potion"), num(25), num(5)]),
    ]
    text = format_query_result(qr)
    lines = text.strip().split("\n")
    assert len(lines) == 6, "header + separator + 3 rows + footer = 6 lines, got %d" % len(lines)
    assert "3 rows" in lines[-1]
    assert "Name:atom" in lines[0]
    assert "Value:num" in lines[0]
    print("PASS: test_integration_display_output")


def test_integration_program_round_trip():
    """Create a RuleSet in Python, save to JSON, load it back, execute."""
    root = _project_root()
    sm_data = os.path.join(root, "data", "sm")
    if not os.path.isdir(sm_data):
        print("SKIP: test_integration_program_round_trip (data/sm not found)")
        return

    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.programs.program_loader import save_rule_set, load_rule_set
    from prologify.engine.silog_query import run_flow_rule_set

    registry = MountRegistry()
    registry.register(JsonDirMount("sm", sm_data))

    # Build a RuleSet in code
    rs = RuleSet("test_round_trip")
    r = Rule()
    r.body = [
        Fact("sm.particles.electron.charge", [v("Q")]),
    ]
    rs.rules = [r]

    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        os.close(fd)
        save_rule_set(path, rs)
        loaded = load_rule_set(path)

        flow_result = run_flow_rule_set(registry, loaded)
        total_rows = 0
        for sealed in flow_result.results:
            total_rows += len(sealed.rows)

        assert total_rows == 1, "should find electron charge, got %d rows" % total_rows
        print("PASS: test_integration_program_round_trip")
    finally:
        os.unlink(path)


def test_integration_shell_parser_full():
    """Programmatically feed goals to shell parser and execute."""
    root = _project_root()
    pctrm_data = os.path.join(root, "data", "pctrm")
    if not os.path.isdir(pctrm_data):
        print("SKIP: test_integration_shell_parser_full (data/pctrm not found)")
        return

    from prologify.prologify import _parse_shell_goals
    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.engine.silog_query import search_full

    registry = MountRegistry()
    registry.register(JsonDirMount("pctrm", pctrm_data))

    goals = _parse_shell_goals('pctrm.hierarchy.X.name(Name), pctrm.hierarchy.X.level(Level)')
    assert len(goals) == 2

    qr = search_full(registry, goals)
    assert qr.row_count() == 7, "should find 7 hierarchy levels, got %d" % qr.row_count()
    print("PASS: test_integration_shell_parser_full")


def test_integration_mount_set_requery():
    """Mount a temp file, query it, modify via set_value, re-query."""
    data = {"items": [{"name": "original", "value": 10}]}
    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

        from prologify.mount.json_file_mount import JsonFileMount
        from prologify.mount.mount_registry import MountRegistry
        from prologify.engine.silog_query import search_full

        mount = JsonFileMount("temp", path)
        mount.load()
        registry = MountRegistry()
        registry.register(mount)

        # Query original
        qr1 = search_full(registry, [
            Fact("temp.items.0.name", [v("Name")]),
        ])
        assert qr1.row_count() == 1
        name_col = qr1.col("Name")
        assert qr1.rows[0].cols[name_col].atom_str == "original"

        # Modify
        ok = registry.set_value("temp.items.0.name", "modified")
        assert ok

        # Re-query
        qr2 = search_full(registry, [
            Fact("temp.items.0.name", [v("Name")]),
        ])
        assert qr2.row_count() == 1
        assert qr2.rows[0].cols[name_col].atom_str == "modified"

        print("PASS: test_integration_mount_set_requery")
    finally:
        os.unlink(path)


def run_all():
    # Display
    test_format_term_number()
    test_format_term_atom()
    test_format_term_variable()
    test_format_term_vdr()
    test_format_query_result_basic()
    test_format_query_result_empty()
    test_format_query_result_vdr()
    test_format_path_not_found()
    test_format_value_vdr_dict()
    test_format_value_plain()

    # Shell parser
    test_shell_parse_simple_goal()
    test_shell_parse_multiple_goals()
    test_shell_parse_number_arg()
    test_shell_parse_atom_arg()
    test_shell_parse_vdr_arg()
    test_shell_parse_no_args()
    test_shell_parse_trailing_period()
    test_shell_parse_bare_atom()

    # Config
    test_config_round_trip()
    test_config_missing_file()

    # Integration
    test_integration_gauge_saturation()
    test_integration_confirmed_predictions()
    test_integration_anomaly_cancellation()
    test_integration_hierarchy()
    test_integration_immediate_falsifiers()
    test_integration_display_output()
    test_integration_program_round_trip()
    test_integration_shell_parser_full()
    test_integration_mount_set_requery()

    print("\nAll Turn 6 tests passed.")


if __name__ == "__main__":
    run_all()