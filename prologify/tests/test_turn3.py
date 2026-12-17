# tests/test_turn3.py
# Turn 3 tests: evaluation engine.

import json
import os
import tempfile

from prologify.core.types import Term, Fact, Rule, Row
from prologify.core.enums import TermType, GoalClass, BuiltinOp
from prologify.engine.silog_analysis import ColumnMap, analyze_statement
from prologify.engine.silog_engine import (
    EvalState, Relation, eval_statement, term_test_equals,
    find_relation, get_or_create_relation, relation_append,
    row_hash, pass_relation, pass_negation, pass_aggregate,
    Staged, bound_value, new_row_from, copy_row,
)
from prologify.engine import vdr_builtins
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.mount_registry import MountRegistry


def _make_registry():
    """Create a test registry with a store mount."""
    data = {
        "items": [
            {"name": "sword", "value": 100, "weight": 5},
            {"name": "shield", "value": 50, "weight": 8},
            {"name": "potion", "value": 25, "weight": 1}
        ],
        "count": 3,
        "meta": {"version": "1.0"}
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    mount = JsonFileMount("store", path)
    mount.load()
    registry = MountRegistry()
    registry.register(mount)
    return registry, path


def _run_query(registry, body_facts, prior_columns=0):
    """Helper: analyze and evaluate a single unheaded rule."""
    columns = ColumnMap()
    rule = Rule()
    rule.head = ""
    rule.body = body_facts
    templates = []
    stmt = analyze_statement(columns, rule, "test", registry, prior_columns, templates)
    state = EvalState()
    state.columns = columns
    state.statement = stmt
    state.registry = registry
    state.relations = []
    state.templates = templates
    rows = eval_statement(state)
    return rows, columns


def test_pattern_enumerates_items():
    """Pattern with unbound X enumerates all items."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
        ])
        assert len(rows) == 3, "expected 3 rows, got %d" % len(rows)

        name_col = columns.index_of("Name")
        names = set()
        for r in rows:
            names.add(r.cols[name_col].atom_str)
        assert names == {"sword", "shield", "potion"}, "got %s" % names

        print("PASS: test_pattern_enumerates_items")
    finally:
        os.unlink(path)


def test_pattern_with_filter():
    """Pattern + gte filter reduces rows."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("store.items.X.value", [Term.init_variable("Value")]),
            Fact("gte", [Term.init_variable("Value"), Term.init_number(50)]),
        ])
        assert len(rows) == 2, "expected 2 rows (value >= 50), got %d" % len(rows)

        print("PASS: test_pattern_with_filter")
    finally:
        os.unlink(path)


def test_pattern_with_set():
    """set() binds a variable, then pattern uses it."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("set", [Term.init_variable("RecordId"), Term.init_number(1)]),
            Fact("store.items.RecordId.name", [Term.init_variable("Name")]),
        ])
        assert len(rows) == 1, "expected 1 row, got %d" % len(rows)
        name_col = columns.index_of("Name")
        assert rows[0].cols[name_col].atom_str == "shield", "got %s" % rows[0].cols[name_col].atom_str

        print("PASS: test_pattern_with_set")
    finally:
        os.unlink(path)


def test_pattern_literal_record():
    """Literal record id resolves one item."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("store.items.0.name", [Term.init_variable("Name")]),
        ])
        assert len(rows) == 1, "expected 1 row, got %d" % len(rows)
        name_col = columns.index_of("Name")
        assert rows[0].cols[name_col].atom_str == "sword"

        print("PASS: test_pattern_literal_record")
    finally:
        os.unlink(path)


def test_pattern_two_fields_same_record():
    """Two pattern goals on same record bind both fields."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
            Fact("store.items.X.value", [Term.init_variable("Value")]),
        ])
        assert len(rows) == 3, "expected 3 rows, got %d" % len(rows)

        name_col = columns.index_of("Name")
        value_col = columns.index_of("Value")
        # Verify sword has value 100
        for r in rows:
            if r.cols[name_col].atom_str == "sword":
                assert r.cols[value_col].number_value == 100.0

        print("PASS: test_pattern_two_fields_same_record")
    finally:
        os.unlink(path)


def test_pattern_leaf_equality_filter():
    """Leaf arg as literal filters to matching values."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("store.items.X.name", [Term.init_atom("shield")]),
        ])
        assert len(rows) == 1, "expected 1 row, got %d" % len(rows)

        x_col = columns.index_of("X")
        assert rows[0].cols[x_col].number_value == 1.0, "shield is item 1"

        print("PASS: test_pattern_leaf_equality_filter")
    finally:
        os.unlink(path)


def test_builtin_arithmetic():
    """add, sub, mul, div produce correct results."""
    registry, path = _make_registry()
    try:
        # 100 + 50 = 150
        rows, columns = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(100)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(50)]),
            Fact("add", [Term.init_variable("A"), Term.init_variable("B"), Term.init_variable("Sum")]),
        ])
        assert len(rows) == 1
        sum_col = columns.index_of("Sum")
        assert rows[0].cols[sum_col].number_value == 150.0

        # 100 / 3
        rows2, cols2 = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(100)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(3)]),
            Fact("div", [Term.init_variable("A"), Term.init_variable("B"), Term.init_variable("Q")]),
        ])
        assert len(rows2) == 1
        q_col = cols2.index_of("Q")
        assert abs(rows2[0].cols[q_col].number_value - 33.333333) < 0.001

        print("PASS: test_builtin_arithmetic")
    finally:
        os.unlink(path)


def test_builtin_div_by_zero():
    """Division by zero drops the row."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(100)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(0)]),
            Fact("div", [Term.init_variable("A"), Term.init_variable("B"), Term.init_variable("Q")]),
        ])
        assert len(rows) == 0, "div by zero should produce zero rows"

        print("PASS: test_builtin_div_by_zero")
    finally:
        os.unlink(path)


def test_builtin_eq_neq():
    """eq and neq filter correctly."""
    registry, path = _make_registry()
    try:
        # eq keeps matching
        rows, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(42)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(42)]),
            Fact("eq", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows) == 1

        # eq drops non-matching
        rows2, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(42)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(43)]),
            Fact("eq", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows2) == 0

        # neq keeps non-matching
        rows3, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(42)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(43)]),
            Fact("neq", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows3) == 1

        print("PASS: test_builtin_eq_neq")
    finally:
        os.unlink(path)


def test_builtin_comparisons():
    """lt, lte, gt, gte filter correctly."""
    registry, path = _make_registry()
    try:
        rows_lt, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(5)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(10)]),
            Fact("lt", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows_lt) == 1, "5 < 10 should pass"

        rows_gt, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(5)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(10)]),
            Fact("gt", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows_gt) == 0, "5 > 10 should fail"

        print("PASS: test_builtin_comparisons")
    finally:
        os.unlink(path)


def test_relation_pass():
    """Publish rows into a relation, then query it."""
    registry, path = _make_registry()
    try:
        # Manually create a relation with some rows
        relations = []
        rel = get_or_create_relation(relations, "inventory", 2)
        relation_append(rel, Row([Term.init_atom("sword"), Term.init_number(3)]))
        relation_append(rel, Row([Term.init_atom("shield"), Term.init_number(1)]))
        relation_append(rel, Row([Term.init_atom("potion"), Term.init_number(5)]))

        # Query with one bound arg
        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("inventory", [Term.init_atom("sword"), Term.init_variable("Count")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates

        rows = eval_statement(state)
        assert len(rows) == 1, "expected 1 row for sword, got %d" % len(rows)

        count_col = columns.index_of("Count")
        assert rows[0].cols[count_col].number_value == 3.0

        # Query all items
        columns2 = ColumnMap()
        rule2 = Rule()
        rule2.head = ""
        rule2.body = [
            Fact("inventory", [Term.init_variable("Item"), Term.init_variable("Count")]),
        ]
        templates2 = []
        stmt2 = analyze_statement(columns2, rule2, "test", registry, 0, templates2)

        state2 = EvalState()
        state2.columns = columns2
        state2.statement = stmt2
        state2.registry = registry
        state2.relations = relations
        state2.templates = templates2

        rows2 = eval_statement(state2)
        assert len(rows2) == 3, "expected 3 rows, got %d" % len(rows2)

        print("PASS: test_relation_pass")
    finally:
        os.unlink(path)


def test_negation_pass():
    """Negation keeps rows where no match exists in the relation."""
    registry, path = _make_registry()
    try:
        relations = []
        rel = get_or_create_relation(relations, "visited", 1)
        relation_append(rel, Row([Term.init_number(0)]))
        relation_append(rel, Row([Term.init_number(2)]))

        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
            Fact("!visited", [Term.init_variable("X")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates

        rows = eval_statement(state)
        # Items 0 and 2 are visited, only item 1 (shield) should remain
        assert len(rows) == 1, "expected 1 row, got %d" % len(rows)
        name_col = columns.index_of("Name")
        assert rows[0].cols[name_col].atom_str == "shield"

        print("PASS: test_negation_pass")
    finally:
        os.unlink(path)


def test_aggregate_count():
    """count() over a relation returns correct count."""
    registry, path = _make_registry()
    try:
        relations = []
        rel = get_or_create_relation(relations, "scores", 2)
        relation_append(rel, Row([Term.init_atom("a"), Term.init_number(10)]))
        relation_append(rel, Row([Term.init_atom("b"), Term.init_number(20)]))
        relation_append(rel, Row([Term.init_atom("c"), Term.init_number(30)]))

        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("count", [Term.init_atom("scores"), Term.init_variable("N")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates

        rows = eval_statement(state)
        assert len(rows) == 1
        n_col = columns.index_of("N")
        assert rows[0].cols[n_col].number_value == 3.0

        print("PASS: test_aggregate_count")
    finally:
        os.unlink(path)


def test_aggregate_sum():
    """sum() over a relation returns correct total."""
    registry, path = _make_registry()
    try:
        relations = []
        rel = get_or_create_relation(relations, "scores", 2)
        relation_append(rel, Row([Term.init_atom("a"), Term.init_number(10)]))
        relation_append(rel, Row([Term.init_atom("b"), Term.init_number(20)]))
        relation_append(rel, Row([Term.init_atom("c"), Term.init_number(30)]))

        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("sum", [Term.init_atom("scores"), Term.init_variable("Total")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates

        rows = eval_statement(state)
        assert len(rows) == 1
        total_col = columns.index_of("Total")
        assert rows[0].cols[total_col].number_value == 60.0

        print("PASS: test_aggregate_sum")
    finally:
        os.unlink(path)


def test_aggregate_min_max():
    """min() and max() over a relation return correct extremes."""
    registry, path = _make_registry()
    try:
        relations = []
        rel = get_or_create_relation(relations, "values", 1)
        relation_append(rel, Row([Term.init_number(50)]))
        relation_append(rel, Row([Term.init_number(10)]))
        relation_append(rel, Row([Term.init_number(90)]))

        # min
        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("min", [Term.init_atom("values"), Term.init_variable("M")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)
        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates
        rows = eval_statement(state)
        assert len(rows) == 1
        m_col = columns.index_of("M")
        assert rows[0].cols[m_col].number_value == 10.0

        # max
        columns2 = ColumnMap()
        rule2 = Rule()
        rule2.head = ""
        rule2.body = [
            Fact("max", [Term.init_atom("values"), Term.init_variable("M")]),
        ]
        templates2 = []
        stmt2 = analyze_statement(columns2, rule2, "test", registry, 0, templates2)
        state2 = EvalState()
        state2.columns = columns2
        state2.statement = stmt2
        state2.registry = registry
        state2.relations = relations
        state2.templates = templates2
        rows2 = eval_statement(state2)
        assert len(rows2) == 1
        m_col2 = columns2.index_of("M")
        assert rows2[0].cols[m_col2].number_value == 90.0

        print("PASS: test_aggregate_min_max")
    finally:
        os.unlink(path)


def test_unify_leaf_bound_variable_mismatch():
    """Bound leaf variable drops row on mismatch."""
    registry, path = _make_registry()
    try:
        # Look for item where name="sword" AND name="shield" (impossible)
        rows, _ = _run_query(registry, [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
            Fact("eq", [Term.init_variable("Name"), Term.init_atom("sword")]),
            # Second pattern on same X: name must still be sword
            Fact("store.items.X.name", [Term.init_atom("shield")]),
        ])
        assert len(rows) == 0, "mismatch should produce zero rows"

        print("PASS: test_unify_leaf_bound_variable_mismatch")
    finally:
        os.unlink(path)


def test_empty_propagates():
    """Zero rows from one goal propagates to all subsequent goals."""
    registry, path = _make_registry()
    try:
        rows, _ = _run_query(registry, [
            Fact("store.items.X.name", [Term.init_atom("nonexistent")]),
            Fact("store.items.X.value", [Term.init_variable("Value")]),
        ])
        assert len(rows) == 0

        print("PASS: test_empty_propagates")
    finally:
        os.unlink(path)


def test_term_test_equals():
    """term_test_equals handles type matching and cross-type VDR/Number."""
    a = Term.init_number(42)
    b = Term.init_number(42)
    c = Term.init_number(43)
    assert term_test_equals(a, b)
    assert not term_test_equals(a, c)

    s1 = Term.init_atom("hello")
    s2 = Term.init_atom("hello")
    s3 = Term.init_atom("world")
    assert term_test_equals(s1, s2)
    assert not term_test_equals(s1, s3)

    # Type mismatch
    assert not term_test_equals(a, s1)

    print("PASS: test_term_test_equals")


def test_staged_operations():
    """Staged bindings work correctly."""
    s = Staged()
    assert s.find(0) is None

    s.stage(0, Term.init_number(42))
    assert s.find(0) is not None
    assert s.find(0).number_value == 42.0
    assert s.find(1) is None

    mark = s.mark()
    s.stage(1, Term.init_atom("hello"))
    assert s.find(1).atom_str == "hello"

    s.rewind(mark)
    assert s.find(1) is None
    assert s.find(0).number_value == 42.0

    print("PASS: test_staged_operations")


def test_relation_dedup():
    """Duplicate rows are not added to a relation."""
    rel = Relation("test", 2)
    r1 = Row([Term.init_atom("a"), Term.init_number(1)])
    r2 = Row([Term.init_atom("a"), Term.init_number(1)])
    r3 = Row([Term.init_atom("b"), Term.init_number(2)])

    assert relation_append(rel, r1) == True
    assert relation_append(rel, r2) == False, "duplicate should return False"
    assert relation_append(rel, r3) == True
    assert len(rel.rows) == 2

    print("PASS: test_relation_dedup")


def test_aggregate_empty_relation():
    """count() over nonexistent relation returns 0. min/max over empty drops row."""
    registry, path = _make_registry()
    try:
        relations = []  # no relations

        # count returns 0
        columns = ColumnMap()
        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("count", [Term.init_atom("nonexistent"), Term.init_variable("N")]),
        ]
        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)
        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates
        rows = eval_statement(state)
        assert len(rows) == 1
        n_col = columns.index_of("N")
        assert rows[0].cols[n_col].number_value == 0.0

        # min over empty drops
        columns2 = ColumnMap()
        rule2 = Rule()
        rule2.head = ""
        rule2.body = [
            Fact("min", [Term.init_atom("nonexistent"), Term.init_variable("M")]),
        ]
        templates2 = []
        stmt2 = analyze_statement(columns2, rule2, "test", registry, 0, templates2)
        state2 = EvalState()
        state2.columns = columns2
        state2.statement = stmt2
        state2.registry = registry
        state2.relations = relations
        state2.templates = templates2
        rows2 = eval_statement(state2)
        assert len(rows2) == 0, "min over empty should produce zero rows"

        print("PASS: test_aggregate_empty_relation")
    finally:
        os.unlink(path)


def test_vdr_arithmetic():
    """VDR arithmetic produces exact results."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_arithmetic (vdr-math not installed)")
        return

    registry, path = _make_registry()
    try:
        # VDR(1,3) + VDR(1,6) = VDR(1,2) exactly
        rows, columns = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_vdr(1, 3, 0)]),
            Fact("set", [Term.init_variable("B"), Term.init_vdr(1, 6, 0)]),
            Fact("add", [Term.init_variable("A"), Term.init_variable("B"), Term.init_variable("Sum")]),
        ])
        assert len(rows) == 1
        sum_col = columns.index_of("Sum")
        result = rows[0].cols[sum_col]
        assert result.term_type == TermType.Vdr
        assert result.vdr_value == VDR(1, 2), "got %s" % result.vdr_value.bracket()

        print("PASS: test_vdr_arithmetic")
    finally:
        os.unlink(path)


def test_vdr_comparison():
    """VDR comparison filters correctly."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_comparison (vdr-math not installed)")
        return

    registry, path = _make_registry()
    try:
        # VDR(1,2) >= VDR(1,3) should pass
        rows_pass, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_vdr(1, 2, 0)]),
            Fact("set", [Term.init_variable("B"), Term.init_vdr(1, 3, 0)]),
            Fact("gte", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows_pass) == 1

        # VDR(1,3) >= VDR(1,2) should fail
        rows_fail, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_vdr(1, 3, 0)]),
            Fact("set", [Term.init_variable("B"), Term.init_vdr(1, 2, 0)]),
            Fact("gte", [Term.init_variable("A"), Term.init_variable("B")]),
        ])
        assert len(rows_fail) == 0

        print("PASS: test_vdr_comparison")
    finally:
        os.unlink(path)


def test_vdr_construct_decompose():
    """vdr_construct and vdr_decompose round-trip."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_construct_decompose (vdr-math not installed)")
        return

    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("vdr_construct", [
                Term.init_number(13), Term.init_number(264), Term.init_number(0),
                Term.init_variable("Result"),
            ]),
            Fact("vdr_decompose", [
                Term.init_variable("Result"),
                Term.init_variable("V"), Term.init_variable("D"), Term.init_variable("R"),
            ]),
        ])
        assert len(rows) == 1
        v_col = columns.index_of("V")
        d_col = columns.index_of("D")
        assert rows[0].cols[v_col].number_value == 13.0
        assert rows[0].cols[d_col].number_value == 264.0

        print("PASS: test_vdr_construct_decompose")
    finally:
        os.unlink(path)


def test_vdr_within_tolerance():
    """vdr_within_tolerance filters correctly."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_within_tolerance (vdr-math not installed)")
        return

    registry, path = _make_registry()
    try:
        # |VDR(100,1000) - VDR(99,1000)| = VDR(1,1000) <= VDR(1,100) -> pass
        rows_pass, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("Pred"), Term.init_vdr(100, 1000, 0)]),
            Fact("set", [Term.init_variable("Meas"), Term.init_vdr(99, 1000, 0)]),
            Fact("set", [Term.init_variable("Tol"), Term.init_vdr(1, 100, 0)]),
            Fact("vdr_within_tolerance", [
                Term.init_variable("Pred"),
                Term.init_variable("Meas"),
                Term.init_variable("Tol"),
            ]),
        ])
        assert len(rows_pass) == 1

        # |VDR(100,1000) - VDR(50,1000)| = VDR(50,1000) > VDR(1,100) -> fail
        rows_fail, _ = _run_query(registry, [
            Fact("set", [Term.init_variable("Pred"), Term.init_vdr(100, 1000, 0)]),
            Fact("set", [Term.init_variable("Meas"), Term.init_vdr(50, 1000, 0)]),
            Fact("set", [Term.init_variable("Tol"), Term.init_vdr(1, 100, 0)]),
            Fact("vdr_within_tolerance", [
                Term.init_variable("Pred"),
                Term.init_variable("Meas"),
                Term.init_variable("Tol"),
            ]),
        ])
        assert len(rows_fail) == 0

        print("PASS: test_vdr_within_tolerance")
    finally:
        os.unlink(path)


def test_vdr_data_from_mount():
    """VDR values stored in JSON mount are read as VDR terms."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_vdr_data_from_mount (vdr-math not installed)")
        return

    data = {
        "constants": {
            "omega_b": {"v": 13, "d": 264, "r": 0},
            "ceiling": {"v": 6, "d": 1, "r": 0},
        }
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)

        mount = JsonFileMount("pctrm", path)
        mount.load()
        registry = MountRegistry()
        registry.register(mount)

        rows, columns = _run_query(registry, [
            Fact("pctrm.constants.omega_b", [Term.init_variable("Value")]),
        ])
        assert len(rows) == 1
        val_col = columns.index_of("Value")
        result = rows[0].cols[val_col]
        assert result.term_type == TermType.Vdr
        assert result.vdr_value == VDR(13, 264)

        print("PASS: test_vdr_data_from_mount")
    finally:
        os.unlink(path)


def test_cross_type_number_vdr_equality():
    """Number 42 should equal VDR(42, 1, 0) in term_test_equals."""
    try:
        from vdr import VDR
    except ImportError:
        print("SKIP: test_cross_type_number_vdr_equality (vdr-math not installed)")
        return

    n = Term.init_number(42)
    v = Term.init_vdr(42, 1, 0)
    assert term_test_equals(n, v), "Number(42) should equal VDR(42,1,0)"
    assert term_test_equals(v, n), "VDR(42,1,0) should equal Number(42)"

    print("PASS: test_cross_type_number_vdr_equality")


def test_pattern_nonexistent_path():
    """Pattern with nonexistent path produces zero rows."""
    registry, path = _make_registry()
    try:
        rows, _ = _run_query(registry, [
            Fact("store.items.X.nonexistent_field", [Term.init_variable("Val")]),
        ])
        assert len(rows) == 0

        print("PASS: test_pattern_nonexistent_path")
    finally:
        os.unlink(path)


def test_multiple_set_bindings():
    """Multiple set() goals can bind different variables."""
    registry, path = _make_registry()
    try:
        rows, columns = _run_query(registry, [
            Fact("set", [Term.init_variable("A"), Term.init_number(10)]),
            Fact("set", [Term.init_variable("B"), Term.init_number(20)]),
            Fact("set", [Term.init_variable("C"), Term.init_number(30)]),
            Fact("add", [Term.init_variable("A"), Term.init_variable("B"), Term.init_variable("AB")]),
            Fact("add", [Term.init_variable("AB"), Term.init_variable("C"), Term.init_variable("Total")]),
        ])
        assert len(rows) == 1
        total_col = columns.index_of("Total")
        assert rows[0].cols[total_col].number_value == 60.0

        print("PASS: test_multiple_set_bindings")
    finally:
        os.unlink(path)


def run_all():
    test_term_test_equals()
    test_staged_operations()
    test_relation_dedup()
    test_pattern_enumerates_items()
    test_pattern_with_filter()
    test_pattern_with_set()
    test_pattern_literal_record()
    test_pattern_two_fields_same_record()
    test_pattern_leaf_equality_filter()
    test_pattern_nonexistent_path()
    test_unify_leaf_bound_variable_mismatch()
    test_empty_propagates()
    test_builtin_arithmetic()
    test_builtin_div_by_zero()
    test_builtin_eq_neq()
    test_builtin_comparisons()
    test_multiple_set_bindings()
    test_relation_pass()
    test_negation_pass()
    test_aggregate_count()
    test_aggregate_sum()
    test_aggregate_min_max()
    test_aggregate_empty_relation()

    # VDR tests
    test_vdr_arithmetic()
    test_vdr_comparison()
    test_vdr_construct_decompose()
    test_vdr_within_tolerance()
    test_vdr_data_from_mount()
    test_cross_type_number_vdr_equality()

    print("\nAll Turn 3 tests passed.")


if __name__ == "__main__":
    run_all()
    