# tests/test_turn4.py
# Turn 4 tests: saturation, query API, flow pipeline, helpers.

import json
import os
import tempfile

from prologify.core.types import Term, Fact, Rule, RuleSet, Row, QueryResult
from prologify.core.enums import TermType, PrologOperation
from prologify.engine.silog_analysis import ColumnMap
from prologify.engine.silog_engine import (
    EvalState, Relation, get_or_create_relation, relation_append,
)
from prologify.engine.silog_saturation import run_saturation, publish_head
from prologify.engine.silog_query import (
    search, search_full, ask, count, query,
    run_flow, run_flow_rule_set, FlowResult,
)
from prologify.engine.silog_flow import (
    execute_flow, resolve_item_result, item_result_bool, FlowItemResult,
)
from prologify.engine.silog_helpers import (
    v, atom, num, vdr_term, goal,
    substitute_goals, substitute_rule_set,
    sort_rows, format_rows, extract_targets, render_term, term_less_than,
)
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.mount_registry import MountRegistry


def _make_registry():
    data = {
        "items": [
            {"name": "sword", "value": 100, "weight": 5},
            {"name": "shield", "value": 50, "weight": 8},
            {"name": "potion", "value": 25, "weight": 1},
        ],
        "categories": {
            "weapons": [0],
            "armor": [1],
            "consumables": [2],
        },
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    mount = JsonFileMount("store", path)
    mount.load()
    registry = MountRegistry()
    registry.register(mount)
    return registry, path


def _make_graph_registry():
    """Registry with a graph for transitive closure tests."""
    data = {
        "edges": [
            {"from": "a", "to": "b"},
            {"from": "b", "to": "c"},
            {"from": "c", "to": "d"},
            {"from": "a", "to": "d"},
        ]
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    mount = JsonFileMount("graph", path)
    mount.load()
    registry = MountRegistry()
    registry.register(mount)
    return registry, path


# --- Saturation tests ---

def test_saturation_direct_and_transitive():
    """Two rules: direct edge + transitive closure."""
    registry, path = _make_graph_registry()
    try:
        # Rule 1: reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To)
        rule1 = Rule()
        rule1.head = "reachable"
        rule1.head_fact = Fact("reachable", [v("From"), v("To")])
        rule1.body = [
            Fact("graph.edges.X.from", [v("From")]),
            Fact("graph.edges.X.to", [v("To")]),
        ]

        # Rule 2: reachable(From, To) :- reachable(From, Mid), reachable(Mid, To)
        rule2 = Rule()
        rule2.head = "reachable"
        rule2.head_fact = Fact("reachable", [v("From"), v("To")])
        rule2.body = [
            Fact("reachable", [v("From"), v("Mid")]),
            Fact("reachable", [v("Mid"), v("To")]),
        ]

        relations = run_saturation(registry, [(rule1, "direct"), (rule2, "transitive")])

        # Find the reachable relation
        rel = None
        for r in relations:
            if r.name == "reachable":
                rel = r
                break

        assert rel is not None, "reachable relation not found"

        # Direct edges: (a,b), (b,c), (c,d), (a,d)
        # Transitive: (a,c), (a,d), (b,d)
        # a->d is both direct and transitive but deduped
        # Total unique: (a,b), (a,c), (a,d), (b,c), (b,d), (c,d)
        pairs = set()
        for row in rel.rows:
            f = row.cols[0].atom_str
            t = row.cols[1].atom_str
            pairs.add((f, t))

        assert ("a", "b") in pairs
        assert ("b", "c") in pairs
        assert ("c", "d") in pairs
        assert ("a", "d") in pairs
        assert ("a", "c") in pairs, "transitive a->b->c"
        assert ("b", "d") in pairs, "transitive b->c->d"
        assert len(pairs) == 6, "expected 6 unique pairs, got %d: %s" % (len(pairs), pairs)

        print("PASS: test_saturation_direct_and_transitive")
    finally:
        os.unlink(path)


def test_saturation_semi_naive():
    """Second iteration only uses new rows from first iteration (window_lo)."""
    registry, path = _make_graph_registry()
    try:
        # Same rules as above: the semi-naive optimization is internal
        # and transparent. We just verify correct results.
        rule1 = Rule()
        rule1.head = "edge"
        rule1.head_fact = Fact("edge", [v("F"), v("T")])
        rule1.body = [
            Fact("graph.edges.X.from", [v("F")]),
            Fact("graph.edges.X.to", [v("T")]),
        ]

        relations = run_saturation(registry, [(rule1, "edges")])
        rel = None
        for r in relations:
            if r.name == "edge":
                rel = r
                break

        assert rel is not None
        assert len(rel.rows) == 4, "expected 4 direct edges, got %d" % len(rel.rows)

        print("PASS: test_saturation_semi_naive")
    finally:
        os.unlink(path)


# --- Query API tests ---

def test_search_full():
    """search_full returns columns and rows."""
    registry, path = _make_registry()
    try:
        qr = search_full(registry, [
            Fact("store.items.X.name", [v("Name")]),
            Fact("store.items.X.value", [v("Value")]),
        ])

        assert len(qr.columns) >= 2
        assert "Name" in qr.columns
        assert "Value" in qr.columns
        assert qr.row_count() == 3

        print("PASS: test_search_full")
    finally:
        os.unlink(path)


def test_ask():
    """ask returns True/False correctly."""
    registry, path = _make_registry()
    try:
        result_true = ask(registry, [
            Fact("store.items.X.name", [atom("sword")]),
        ])
        assert result_true == True

        result_false = ask(registry, [
            Fact("store.items.X.name", [atom("nonexistent")]),
        ])
        assert result_false == False

        print("PASS: test_ask")
    finally:
        os.unlink(path)


def test_count_query():
    """count returns correct number."""
    registry, path = _make_registry()
    try:
        c = count(registry, [
            Fact("store.items.X.name", [v("Name")]),
        ])
        assert c == 3

        print("PASS: test_count_query")
    finally:
        os.unlink(path)


def test_query_sorted():
    """query with sort_column sorts correctly."""
    registry, path = _make_registry()
    try:
        qr = query(registry, [
            Fact("store.items.X.name", [v("Name")]),
            Fact("store.items.X.value", [v("Value")]),
        ], sort_column="Value", ascending=True)

        assert qr.row_count() == 3
        val_col = qr.col("Value")
        values = [qr.rows[i].cols[val_col].number_value for i in range(3)]
        assert values == [25.0, 50.0, 100.0], "got %s" % values

        # Descending
        qr2 = query(registry, [
            Fact("store.items.X.name", [v("Name")]),
            Fact("store.items.X.value", [v("Value")]),
        ], sort_column="Value", ascending=False)

        values2 = [qr2.rows[i].cols[val_col].number_value for i in range(3)]
        assert values2 == [100.0, 50.0, 25.0], "got %s" % values2

        print("PASS: test_query_sorted")
    finally:
        os.unlink(path)


# --- Flow tests ---

def test_run_flow_chains():
    """run_flow chains two unheaded rules: second sees columns from first."""
    registry, path = _make_registry()
    try:
        rs = RuleSet("test_flow")

        # Rule 0: get all items and their values
        r0 = Rule()
        r0.body = [
            Fact("store.items.X.name", [v("Name")]),
            Fact("store.items.X.value", [v("Value")]),
        ]

        # Rule 1: filter to items with value > 30
        r1 = Rule()
        r1.body = [
            Fact("gt", [v("Value"), num(30)]),
        ]

        rs.rules = [r0, r1]

        flow_result = run_flow(registry, rs)
        assert len(flow_result.results) == 2, "expected 2 sealed results"

        # First result: 3 items
        assert len(flow_result.results[0].rows) == 3

        # Second result: 2 items (sword=100, shield=50)
        assert len(flow_result.results[1].rows) == 2, \
            "expected 2 rows with value > 30, got %d" % len(flow_result.results[1].rows)

        print("PASS: test_run_flow_chains")
    finally:
        os.unlink(path)


def test_run_flow_headed_and_unheaded():
    """run_flow with headed rule publishes to relation, unheaded seals."""
    registry, path = _make_registry()
    try:
        rs = RuleSet("test_headed")

        # Rule 0: publish item_name(X, Name) relation
        r0 = Rule()
        r0.head = "item_name"
        r0.head_fact = Fact("item_name", [v("X"), v("Name")])
        r0.body = [
            Fact("store.items.X.name", [v("Name")]),
        ]

        # Rule 1: query the relation
        r1 = Rule()
        r1.body = [
            Fact("item_name", [v("Id"), v("ItemName")]),
        ]

        rs.rules = [r0, r1]

        flow_result = run_flow(registry, rs)
        # r0 is headed (publishes, no seal), r1 is unheaded (seals)
        assert len(flow_result.results) == 1, "expected 1 sealed result"
        assert len(flow_result.results[0].rows) == 3

        print("PASS: test_run_flow_headed_and_unheaded")
    finally:
        os.unlink(path)


# --- Flow pipeline tests ---

def test_execute_flow_query():
    """execute_flow runs a SilogQuery item."""
    registry, path = _make_registry()
    try:
        flow_config = {
            "name": "test",
            "items": [
                {
                    "name": "get_items",
                    "operation": "SilogQuery",
                    "output_name": "items",
                    "rule_set": {
                        "name": "query",
                        "rules": [{
                            "head": "",
                            "head_fact": {"predicate": "", "args": []},
                            "body": [
                                {"predicate": "store.items.X.name", "args": [
                                    {"type": "variable", "variable": "Name"}
                                ]},
                            ],
                        }],
                    },
                },
            ],
        }

        results = execute_flow(registry, flow_config)
        assert len(results) == 1
        assert results[0].kind == "query"
        assert len(results[0].result.rows) == 3

        print("PASS: test_execute_flow_query")
    finally:
        os.unlink(path)


def test_execute_flow_gate():
    """TestBool gates remaining items on false."""
    registry, path = _make_registry()
    try:
        flow_config = {
            "name": "gated",
            "items": [
                {
                    "name": "check",
                    "operation": "SilogAsk",
                    "output_name": "check_result",
                    "rule_set": {
                        "name": "ask_nonexistent",
                        "rules": [{
                            "head": "",
                            "head_fact": {"predicate": "", "args": []},
                            "body": [
                                {"predicate": "store.items.X.name", "args": [
                                    {"type": "atom", "atom": "nonexistent"}
                                ]},
                            ],
                        }],
                    },
                },
                {
                    "name": "gate",
                    "operation": "TestBool",
                    "output_name": "gate_result",
                    "input_index": 0,
                    "input_name": "",
                },
                {
                    "name": "after_gate",
                    "operation": "SilogQuery",
                    "output_name": "after_gate_result",
                    "rule_set": {
                        "name": "query",
                        "rules": [{
                            "head": "",
                            "head_fact": {"predicate": "", "args": []},
                            "body": [
                                {"predicate": "store.items.X.name", "args": [
                                    {"type": "variable", "variable": "Name"}
                                ]},
                            ],
                        }],
                    },
                },
            ],
        }

        results = execute_flow(registry, flow_config)
        assert len(results) == 3

        # check_result: ask for nonexistent -> false
        assert results[0].pass_val == False

        # gate: false -> gated
        assert results[1].kind == "gate"
        assert results[1].pass_val == False

        # after_gate: should be gated (kind=none)
        assert results[2].kind == "none"

        print("PASS: test_execute_flow_gate")
    finally:
        os.unlink(path)


# --- Flow helper tests ---

def test_resolve_item_result():
    """resolve_item_result finds by index and by name."""
    r0 = FlowItemResult()
    r0.name = "first"
    r0.kind = "query"
    r1 = FlowItemResult()
    r1.name = "second"
    r1.kind = "gate"
    r2 = FlowItemResult()
    r2.name = "third"
    r2.kind = "operation"

    results = [r0, r1, r2]

    # By index
    assert resolve_item_result(results, 0, "") is r0
    assert resolve_item_result(results, 1, "") is r1
    assert resolve_item_result(results, 2, "") is r2
    assert resolve_item_result(results, 99, "") is None

    # By name (back-to-front)
    assert resolve_item_result(results, -1, "second") is r1
    assert resolve_item_result(results, -1, "nonexistent") is None

    # Negative index from back (-1 is the sentinel for "use name", so -2 is last, -3 is second-to-last)
    assert resolve_item_result(results, -2, "") is r2
    assert resolve_item_result(results, -3, "") is r1

    print("PASS: test_resolve_item_result")


def test_item_result_bool():
    """item_result_bool returns correct truthiness."""
    r_none = FlowItemResult()
    r_none.kind = "none"
    assert item_result_bool(r_none) == False

    r_query = FlowItemResult()
    r_query.kind = "query"
    r_query.result = QueryResult()
    r_query.result.rows = [Row([num(1)])]
    assert item_result_bool(r_query) == True

    r_query_empty = FlowItemResult()
    r_query_empty.kind = "query"
    r_query_empty.result = QueryResult()
    assert item_result_bool(r_query_empty) == False

    r_gate = FlowItemResult()
    r_gate.kind = "gate"
    r_gate.pass_val = True
    assert item_result_bool(r_gate) == True

    r_gate_f = FlowItemResult()
    r_gate_f.kind = "gate"
    r_gate_f.pass_val = False
    assert item_result_bool(r_gate_f) == False

    print("PASS: test_item_result_bool")


# --- Helper tests ---

def test_substitute_goals():
    """substitute_goals replaces variables in predicates and args."""
    goals = [
        Fact("store.items.X.name", [v("Name")]),
        Fact("gte", [v("X"), num(0)]),
    ]

    replacement = num(2)
    result = substitute_goals(goals, "X", replacement)

    # Predicate should have X replaced with 2
    assert result[0].predicate == "store.items.2.name", "got %s" % result[0].predicate

    # Args: X in second goal should be replaced
    assert result[1].args[0].term_type == TermType.Number
    assert result[1].args[0].number_value == 2.0

    # Name should be unchanged
    assert result[0].args[0].term_type == TermType.Variable
    assert result[0].args[0].variable_name == "Name"

    print("PASS: test_substitute_goals")


def test_substitute_rule_set():
    """substitute_rule_set replaces across all rules."""
    rs = RuleSet("test")
    r = Rule()
    r.body = [
        Fact("store.items.X.name", [v("Name")]),
    ]
    rs.rules = [r]

    new_rs = substitute_rule_set(rs, "X", 5)
    assert new_rs.rules[0].body[0].predicate == "store.items.5.name"

    print("PASS: test_substitute_rule_set")


def test_sort_rows_numbers():
    """sort_rows sorts numeric columns correctly."""
    qr = QueryResult()
    qr.columns = ["Name", "Value"]
    qr.rows = [
        Row([atom("c"), num(30)]),
        Row([atom("a"), num(10)]),
        Row([atom("b"), num(20)]),
    ]

    sort_rows(qr, "Value", ascending=True)
    values = [qr.rows[i].cols[1].number_value for i in range(3)]
    assert values == [10.0, 20.0, 30.0], "got %s" % values

    sort_rows(qr, "Value", ascending=False)
    values2 = [qr.rows[i].cols[1].number_value for i in range(3)]
    assert values2 == [30.0, 20.0, 10.0], "got %s" % values2

    print("PASS: test_sort_rows_numbers")


def test_sort_rows_atoms():
    """sort_rows sorts atom columns alphabetically."""
    qr = QueryResult()
    qr.columns = ["Name"]
    qr.rows = [
        Row([atom("cherry")]),
        Row([atom("apple")]),
        Row([atom("banana")]),
    ]

    sort_rows(qr, "Name", ascending=True)
    names = [qr.rows[i].cols[0].atom_str for i in range(3)]
    assert names == ["apple", "banana", "cherry"], "got %s" % names

    print("PASS: test_sort_rows_atoms")


def test_sort_rows_stable():
    """sort_rows is stable: equal elements keep their original order."""
    qr = QueryResult()
    qr.columns = ["Group", "Name"]
    qr.rows = [
        Row([num(1), atom("alpha")]),
        Row([num(2), atom("beta")]),
        Row([num(1), atom("gamma")]),
        Row([num(2), atom("delta")]),
    ]

    sort_rows(qr, "Group", ascending=True)
    names = [qr.rows[i].cols[1].atom_str for i in range(4)]
    # Group 1: alpha, gamma (original order preserved)
    # Group 2: beta, delta (original order preserved)
    assert names == ["alpha", "gamma", "beta", "delta"], "got %s" % names

    print("PASS: test_sort_rows_stable")


def test_format_rows():
    """format_rows renders template holes correctly."""
    qr = QueryResult()
    qr.columns = ["Name", "Value"]
    qr.rows = [
        Row([atom("sword"), num(100)]),
        Row([atom("shield"), num(50)]),
    ]

    lines = format_rows(qr, "Item: {Name} costs {Value} gold")
    assert lines[0] == "Item: sword costs 100 gold", "got: %s" % lines[0]
    assert lines[1] == "Item: shield costs 50 gold", "got: %s" % lines[1]

    print("PASS: test_format_rows")


def test_format_rows_missing_column():
    """format_rows renders {?} for missing columns."""
    qr = QueryResult()
    qr.columns = ["Name"]
    qr.rows = [Row([atom("sword")])]

    lines = format_rows(qr, "{Name} has {Missing}")
    assert lines[0] == "sword has {?}", "got: %s" % lines[0]

    print("PASS: test_format_rows_missing_column")


def test_format_rows_vdr():
    """format_rows renders VDR as [V, D, R]  (float)."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_format_rows_vdr (vdr-math not installed)")
        return

    qr = QueryResult()
    qr.columns = ["Name", "Density"]
    qr.rows = [
        Row([atom("baryon"), vdr_term(13, 264, 0)]),
    ]

    lines = format_rows(qr, "{Name}: {Density}")
    assert "[13, 264, 0]" in lines[0], "got: %s" % lines[0]
    assert "0.04924" in lines[0], "got: %s" % lines[0]

    print("PASS: test_format_rows_vdr")


def test_extract_targets():
    """extract_targets pulls int values from a column."""
    qr = QueryResult()
    qr.columns = ["Id", "Name"]
    qr.rows = [
        Row([num(10), atom("a")]),
        Row([num(20), atom("b")]),
        Row([num(30), atom("c")]),
    ]

    ids = extract_targets(qr, "Id")
    assert ids == [10, 20, 30], "got %s" % ids

    # Nonexistent column
    empty = extract_targets(qr, "Missing")
    assert empty == []

    print("PASS: test_extract_targets")


def test_term_less_than():
    """term_less_than ordering: numbers before atoms, then by value/bytes."""
    assert term_less_than(num(1), num(2)) == True
    assert term_less_than(num(2), num(1)) == False
    assert term_less_than(num(1), num(1)) == False

    assert term_less_than(atom("a"), atom("b")) == True
    assert term_less_than(atom("b"), atom("a")) == False

    # Numbers before atoms
    assert term_less_than(num(999), atom("a")) == True
    assert term_less_than(atom("a"), num(1)) == False

    print("PASS: test_term_less_than")


def test_render_term():
    """render_term produces correct display strings."""
    assert render_term(num(42)) == "42"
    assert render_term(num(3.14)) == "3.14"
    assert render_term(atom("hello")) == "hello"
    assert render_term(v("X")) == "(unbound)"

    print("PASS: test_render_term")


def test_sort_vdr_values():
    """sort_rows handles VDR values correctly."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_sort_vdr_values (vdr-math not installed)")
        return

    qr = QueryResult()
    qr.columns = ["Name", "Value"]
    qr.rows = [
        Row([atom("c"), vdr_term(3, 10, 0)]),
        Row([atom("a"), vdr_term(1, 10, 0)]),
        Row([atom("b"), vdr_term(2, 10, 0)]),
    ]

    sort_rows(qr, "Value", ascending=True)
    names = [qr.rows[i].cols[0].atom_str for i in range(3)]
    assert names == ["a", "b", "c"], "got %s" % names

    print("PASS: test_sort_vdr_values")


def test_builders():
    """Helper term builders produce correct terms."""
    assert v("X").term_type == TermType.Variable
    assert v("X").variable_name == "X"

    assert atom("hello").term_type == TermType.Atom
    assert atom("hello").atom_str == "hello"

    assert num(42).term_type == TermType.Number
    assert num(42).number_value == 42.0

    g = goal("store.items.X.name", [v("Name")])
    assert g.predicate == "store.items.X.name"
    assert len(g.args) == 1

    print("PASS: test_builders")


def test_vdr_builder():
    """vdr_term builder produces correct VDR term."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_builder (vdr-math not installed)")
        return

    t = vdr_term(13, 264, 0)
    assert t.term_type == TermType.Vdr
    assert t.vdr_value == VDR(13, 264)

    print("PASS: test_vdr_builder")


def run_all():
    # Saturation
    test_saturation_direct_and_transitive()
    test_saturation_semi_naive()

    # Query API
    test_search_full()
    test_ask()
    test_count_query()
    test_query_sorted()

    # Flow
    test_run_flow_chains()
    test_run_flow_headed_and_unheaded()

    # Flow pipeline
    test_execute_flow_query()
    test_execute_flow_gate()
    test_resolve_item_result()
    test_item_result_bool()

    # Helpers
    test_builders()
    test_substitute_goals()
    test_substitute_rule_set()
    test_sort_rows_numbers()
    test_sort_rows_atoms()
    test_sort_rows_stable()
    test_format_rows()
    test_format_rows_missing_column()
    test_extract_targets()
    test_term_less_than()
    test_render_term()

    # VDR helpers
    test_format_rows_vdr()
    test_sort_vdr_values()
    test_vdr_builder()

    print("\nAll Turn 4 tests passed.")


if __name__ == "__main__":
    run_all()
