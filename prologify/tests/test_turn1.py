# tests/test_turn1.py
# Turn 1 tests: types, path resolution, mounts, program loader.

import json
import os
import sys
import tempfile


def test_path_not_found_diagnostics():
    from prologify.core.types import PathNotFound

    pnf = PathNotFound(
        requested_path="store.items.5.name.extra",
        resolved_depth=3,
        resolved_path="store.items.5",
        failed_segment="name"
    )
    text = pnf.to_text()
    assert "store.items.5.name.extra" in text
    assert "name" in text
    assert "3" in text or "depth 3" in text
    print("PASS: test_path_not_found_diagnostics")


def test_json_file_mount_round_trip():
    from prologify.mount.json_file_mount import JsonFileMount

    data = {
        "items": [
            {"name": "sword", "value": 100},
            {"name": "shield", "value": 50},
            {"name": "potion", "value": 25}
        ],
        "count": 3
    }

    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

        mount = JsonFileMount("store", path)
        assert mount.load()

        # Resolve existing paths
        result = mount.resolve_path(["items", "0", "name"])
        assert result == "sword", "got %s" % result

        result = mount.resolve_path(["items", "2", "value"])
        assert result == 25, "got %s" % result

        result = mount.resolve_path(["count"])
        assert result == 3, "got %s" % result

        # Set a value
        assert mount.set_value(["items", "0", "name"], "axe")
        assert mount.save()

        # Reload and verify
        mount2 = JsonFileMount("store", path)
        assert mount2.load()
        result = mount2.resolve_path(["items", "0", "name"])
        assert result == "axe", "got %s" % result

        # Path not found
        from prologify.core.types import PathNotFound
        result = mount.resolve_path(["items", "99", "name"])
        assert isinstance(result, PathNotFound), "expected PathNotFound, got %s" % type(result)
        assert result.failed_segment == "99"

        result = mount.resolve_path(["nonexistent"])
        assert isinstance(result, PathNotFound)
        assert result.failed_segment == "nonexistent"

        print("PASS: test_json_file_mount_round_trip")
    finally:
        os.unlink(path)


def test_mount_registry_routing():
    from prologify.mount.json_file_mount import JsonFileMount
    from prologify.mount.mount_registry import MountRegistry
    from prologify.core.types import PathNotFound

    data = {
        "items": [
            {"name": "sword", "value": 100}
        ]
    }

    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

        mount = JsonFileMount("store", path)
        mount.load()

        registry = MountRegistry()
        registry.register(mount)

        # Resolve through registry
        result = registry.resolve("store.items.0.name")
        assert result == "sword", "got %s" % result

        # Unknown mount
        result = registry.resolve("unknown.path")
        assert isinstance(result, PathNotFound)
        assert result.failed_segment == "unknown"

        # List children
        children = registry.list_children("store.items")
        assert children == ["0"], "got %s" % children

        children = registry.list_children("store.items.0")
        assert "name" in children
        assert "value" in children

        # List mounts
        mounts = registry.list_children("")
        assert "store" in mounts

        print("PASS: test_mount_registry_routing")
    finally:
        os.unlink(path)


def test_program_loader_round_trip():
    from prologify.core.types import Term, Fact, Rule, RuleSet
    from prologify.core.enums import TermType
    from prologify.programs.program_loader import load_rule_set, save_rule_set, load_term, save_term

    rule_set = RuleSet("test_query")

    rule = Rule()
    rule.head = ""
    rule.head_fact = Fact()
    rule.body = [
        Fact("store.items.X.name", [Term.init_variable("Name")]),
        Fact("gte", [Term.init_variable("Name"), Term.init_atom("apple")]),
    ]
    rule_set.rules = [rule]

    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        os.close(fd)
        save_rule_set(path, rule_set)

        loaded = load_rule_set(path)

        assert loaded.name == "test_query"
        assert len(loaded.rules) == 1
        assert loaded.rules[0].head == ""
        assert len(loaded.rules[0].body) == 2

        body0 = loaded.rules[0].body[0]
        assert body0.predicate == "store.items.X.name"
        assert len(body0.args) == 1
        assert body0.args[0].term_type == TermType.Variable
        assert body0.args[0].variable_name == "Name"

        body1 = loaded.rules[0].body[1]
        assert body1.predicate == "gte"
        assert len(body1.args) == 2
        assert body1.args[0].term_type == TermType.Variable
        assert body1.args[1].term_type == TermType.Atom
        assert body1.args[1].atom_str == "apple"

        print("PASS: test_program_loader_round_trip")
    finally:
        os.unlink(path)


def test_vdr_term_round_trip():
    from prologify.programs.program_loader import load_term, save_term
    from prologify.core.enums import TermType

    # Test VDR term
    d = {"type": "vdr", "v": 13, "d": 264, "r": 0}
    term = load_term(d)
    assert term.term_type == TermType.Vdr
    assert term.vdr_value is not None

    saved = save_term(term)
    assert saved["type"] == "vdr"
    assert saved["v"] == 13
    assert saved["d"] == 264

    # Reload
    reloaded = load_term(saved)
    assert reloaded.term_type == TermType.Vdr
    assert reloaded.vdr_value == term.vdr_value

    # Test Number term
    d_num = {"type": "number", "number": 42}
    term_num = load_term(d_num)
    assert term_num.term_type == TermType.Number
    assert term_num.number_value == 42.0

    saved_num = save_term(term_num)
    reloaded_num = load_term(saved_num)
    assert reloaded_num.number_value == 42.0

    print("PASS: test_vdr_term_round_trip")


def test_is_variable_segment():
    from prologify.engine.path_resolve import is_variable_segment

    assert is_variable_segment("X") == True
    assert is_variable_segment("Name") == True
    assert is_variable_segment("ABC") == True
    assert is_variable_segment("x") == False
    assert is_variable_segment("name") == False
    assert is_variable_segment("123") == False
    assert is_variable_segment("") == False

    print("PASS: test_is_variable_segment")


def test_term_equality():
    from prologify.core.types import Term

    # Atom equality
    a1 = Term.init_atom("hello")
    a2 = Term.init_atom("hello")
    a3 = Term.init_atom("world")
    assert a1.equals(a2)
    assert not a1.equals(a3)

    # Number equality
    n1 = Term.init_number(42)
    n2 = Term.init_number(42)
    n3 = Term.init_number(43)
    assert n1.equals(n2)
    assert not n1.equals(n3)

    # Type mismatch
    assert not a1.equals(n1)

    # Variable equality
    v1 = Term.init_variable("X")
    v2 = Term.init_variable("X")
    v3 = Term.init_variable("Y")
    assert v1.equals(v2)
    assert not v1.equals(v3)

    # VDR equality
    vdr1 = Term.init_vdr(1, 2, 0)
    vdr2 = Term.init_vdr(1, 2, 0)
    vdr3 = Term.init_vdr(1, 3, 0)
    assert vdr1.equals(vdr2)
    assert not vdr1.equals(vdr3)

    # VDR value equality (2/4 == 1/2)
    vdr4 = Term.init_vdr(2, 4, 0)
    assert vdr4.equals(vdr1), "VDR(2,4) should equal VDR(1,2)"

    # List equality
    l1 = Term.init_list([Term.init_number(1), Term.init_number(2)])
    l2 = Term.init_list([Term.init_number(1), Term.init_number(2)])
    l3 = Term.init_list([Term.init_number(1), Term.init_number(3)])
    assert l1.equals(l2)
    assert not l1.equals(l3)

    print("PASS: test_term_equality")


def test_term_to_text():
    from prologify.core.types import Term

    assert "Atom: hello" == Term.init_atom("hello").to_text()
    assert "Var: X" == Term.init_variable("X").to_text()
    assert "Num: 42" == Term.init_number(42).to_text()
    assert "VDR:" in Term.init_vdr(1, 2, 0).to_text()
    assert "List: 2 items" == Term.init_list([Term.init_number(1), Term.init_number(2)]).to_text()

    print("PASS: test_term_to_text")


def test_term_is_unbound():
    from prologify.core.types import Term

    assert Term.init_variable("X").is_unbound()
    assert not Term.init_atom("hello").is_unbound()
    assert not Term.init_number(42).is_unbound()
    assert not Term.init_vdr(1, 2, 0).is_unbound()

    print("PASS: test_term_is_unbound")


def test_term_to_vdr_promotion():
    from prologify.core.types import Term

    # Number to VDR
    t = Term.init_number(42)
    vdr_obj = t.to_vdr()
    assert vdr_obj is not None
    assert float(vdr_obj) == 42.0

    # VDR stays VDR
    t2 = Term.init_vdr(1, 3, 0)
    vdr_obj2 = t2.to_vdr()
    assert vdr_obj2 is not None

    # Atom returns None
    t3 = Term.init_atom("hello")
    assert t3.to_vdr() is None

    print("PASS: test_term_to_vdr_promotion")


def test_query_result_accessors():
    from prologify.core.types import QueryResult, Row, Term

    qr = QueryResult()
    qr.columns = ["Name", "Value", "Count"]
    qr.rows = [
        Row([Term.init_atom("sword"), Term.init_number(100), Term.init_number(3)]),
        Row([Term.init_atom("shield"), Term.init_number(50), Term.init_number(1)]),
    ]

    assert qr.col("Name") == 0
    assert qr.col("Value") == 1
    assert qr.col("Missing") is None

    assert qr.row_count() == 2

    assert qr.text_at(0, "Name") == "sword"
    assert qr.text_at(1, "Name") == "shield"
    assert qr.number_at(0, "Value") == 100
    assert qr.number_at(1, "Count") == 1

    assert qr.text_at(0, "Value") is None   # Value is Number, not Atom
    assert qr.number_at(0, "Name") is None  # Name is Atom, not Number
    assert qr.number_at(99, "Value") is None  # Out of range

    print("PASS: test_query_result_accessors")


def test_result_set_path_of():
    from prologify.core.types import ResultSet, Row, Term, PatternTemplate

    rs = ResultSet()
    rs.columns = ["X", "Name"]
    rs.rows = [
        Row([Term.init_number(0), Term.init_atom("sword")]),
        Row([Term.init_number(1), Term.init_atom("shield")]),
    ]

    template = PatternTemplate()
    template.segments = ["store", "items", "X", "name"]
    template.hole_columns = [-1, -1, 0, -1]
    template.leaf_column = 1
    rs.patterns = [template]

    path0 = rs.path_of(0, 0)
    assert path0 == "store.items.0.name", "got %s" % path0

    path1 = rs.path_of(1, 0)
    assert path1 == "store.items.1.name", "got %s" % path1

    # Out of range
    assert rs.path_of(0, 99) is None
    assert rs.path_of(99, 0) is None

    print("PASS: test_result_set_path_of")


def test_program_loader_invalid_type():
    from prologify.programs.program_loader import load_term

    try:
        load_term({"type": "bogus_type"})
        assert False, "should have raised ValueError"
    except ValueError as e:
        assert "bogus_type" in str(e)
        print("PASS: test_program_loader_invalid_type")


def test_json_file_mount_list_children():
    from prologify.mount.json_file_mount import JsonFileMount

    data = {
        "alpha": 1,
        "beta": 2,
        "gamma": {"nested": True},
        "items": [10, 20, 30]
    }

    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

        mount = JsonFileMount("test", path)
        mount.load()

        # Dict children: sorted keys
        children = mount.list_children([])
        assert children == ["alpha", "beta", "gamma", "items"], "got %s" % children

        # List children: index strings
        children = mount.list_children(["items"])
        assert children == ["0", "1", "2"], "got %s" % children

        # Nested dict
        children = mount.list_children(["gamma"])
        assert children == ["nested"], "got %s" % children

        # Scalar has no children
        children = mount.list_children(["alpha"])
        assert children == [], "got %s" % children

        print("PASS: test_json_file_mount_list_children")
    finally:
        os.unlink(path)


def test_class_mount():
    from prologify.mount.class_mount import ClassMount
    from prologify.core.types import PathNotFound

    store = {"x": 10, "y": 20}

    def getter(segments):
        if len(segments) == 1 and segments[0] in store:
            return store[segments[0]]
        return PathNotFound(".".join(segments), 0, "", segments[0] if segments else "")

    def setter(segments, value):
        if len(segments) == 1:
            store[segments[0]] = value
            return True
        return False

    def lister(segments):
        if len(segments) == 0:
            return sorted(store.keys())
        return []

    mount = ClassMount("calc", getter, setter, lister)

    assert mount.resolve_path(["x"]) == 10
    assert mount.resolve_path(["y"]) == 20
    assert isinstance(mount.resolve_path(["z"]), PathNotFound)

    assert mount.list_children([]) == ["x", "y"]

    assert mount.set_value(["x"], 99)
    assert mount.resolve_path(["x"]) == 99

    print("PASS: test_class_mount")


def run_all():
    test_path_not_found_diagnostics()
    test_json_file_mount_round_trip()
    test_mount_registry_routing()
    test_program_loader_round_trip()
    test_is_variable_segment()
    test_term_equality()
    test_term_to_text()
    test_term_is_unbound()
    test_term_to_vdr_promotion()
    test_query_result_accessors()
    test_result_set_path_of()
    test_program_loader_invalid_type()
    test_json_file_mount_list_children()
    test_class_mount()

    # VDR round-trip requires vdr-math installed
    try:
        import vdr
        test_vdr_term_round_trip()
    except ImportError:
        print("SKIP: test_vdr_term_round_trip (vdr-math not installed)")

    print("\nAll Turn 1 tests passed.")


if __name__ == "__main__":
    run_all()
    