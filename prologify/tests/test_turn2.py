# tests/test_turn2.py
# Turn 2 tests: analysis, column map, goal classification, ordering, layering.

import json
import os
import tempfile

from prologify.core.types import Term, Fact, Rule, RuleSet
from prologify.core.enums import TermType, GoalClass, BuiltinOp
from prologify.engine.silog_analysis import (
    ColumnMap, analyze_goal, analyze_statement, builtin_from_name,
    is_aggregate, order_goals, layer_rules, AnalyzedStatement,
    AnalyzedGoal, validate_builtin_arity,
)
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
        "count": 3
    }
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    mount = JsonFileMount("store", path)
    mount.load()
    registry = MountRegistry()
    registry.register(mount)
    return registry, path


def test_column_map():
    cm = ColumnMap()

    idx0 = cm.assign("X", 0)
    assert idx0 == 0
    idx1 = cm.assign("Y", 0)
    assert idx1 == 1
    idx0b = cm.assign("X", 1)
    assert idx0b == 0, "re-assign should return existing index"

    assert cm.index_of("X") == 0
    assert cm.index_of("Y") == 1
    assert cm.index_of("Z") is None
    assert cm.count() == 2

    print("PASS: test_column_map")


def test_analyze_goal_pattern():
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        stmt = AnalyzedStatement()

        fact = Fact("store.items.X.name", [Term.init_variable("Name")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.Pattern, "got %d" % goal.goal_class
        assert goal.predicate == "store.items.X.name"
        assert len(goal.segments) == 4
        assert goal.segments[0] == "store"
        assert goal.segments[1] == "items"
        assert goal.segments[2] == "X"
        assert goal.segments[3] == "name"

        # X should be assigned a column
        x_col = columns.index_of("X")
        assert x_col is not None
        assert goal.segment_var_cols[2] == x_col

        # Name should be assigned a column via leaf
        name_col = columns.index_of("Name")
        assert name_col is not None
        assert goal.leaf_col == name_col

        # Plan should have enumerable keys
        assert goal.plan is not None
        assert goal.plan.mount_name == "store"
        assert goal.plan.enumerable_keys is not None
        assert "0" in goal.plan.enumerable_keys
        assert "1" in goal.plan.enumerable_keys
        assert "2" in goal.plan.enumerable_keys

        print("PASS: test_analyze_goal_pattern")
    finally:
        os.unlink(path)


def test_analyze_goal_builtin():
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        columns.assign("X", -1)
        columns.assign("Y", -1)
        stmt = AnalyzedStatement()

        fact = Fact("gte", [Term.init_variable("X"), Term.init_variable("Y")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.BuiltinFunction, "got %d" % goal.goal_class
        assert goal.builtin_op == BuiltinOp.gte
        assert len(goal.args) == 2
        assert goal.arg_cols[0] == 0  # X
        assert goal.arg_cols[1] == 1  # Y

        print("PASS: test_analyze_goal_builtin")
    finally:
        os.unlink(path)


def test_analyze_goal_relation():
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        stmt = AnalyzedStatement()

        fact = Fact("has_item", [Term.init_variable("X"), Term.init_variable("Y")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.Relation, "got %d" % goal.goal_class
        assert goal.relation_name == "has_item"
        assert stmt.relation_goal_count == 1

        print("PASS: test_analyze_goal_relation")
    finally:
        os.unlink(path)


def test_analyze_goal_negation():
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        columns.assign("X", -1)
        stmt = AnalyzedStatement()

        fact = Fact("!visited", [Term.init_variable("X")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.Negation, "got %d" % goal.goal_class
        assert goal.relation_name == "visited"

        print("PASS: test_analyze_goal_negation")
    finally:
        os.unlink(path)


def test_analyze_goal_aggregate():
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        stmt = AnalyzedStatement()

        fact = Fact("count", [Term.init_atom("items"), Term.init_variable("N")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.Aggregate, "got %d" % goal.goal_class
        assert goal.builtin_op == BuiltinOp.count

        print("PASS: test_analyze_goal_aggregate")
    finally:
        os.unlink(path)


def test_order_goals_bound_before_unbound():
    """A bound-record pattern should be placed before an unbound-record pattern
    because it has width 1 vs width N."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.body = [
            # Goal 0: unbound X enumerates items (width 3)
            Fact("store.items.X.name", [Term.init_variable("Name")]),
            # Goal 1: gte is a builtin that needs Name bound (width 1 when placeable)
            Fact("gte", [Term.init_variable("Name"), Term.init_atom("shield")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        # Pattern should come first (it binds Name), then gte
        assert len(stmt.goals) == 2
        assert stmt.goals[0].goal_class == GoalClass.Pattern
        assert stmt.goals[1].goal_class == GoalClass.BuiltinFunction

        print("PASS: test_order_goals_bound_before_unbound")
    finally:
        os.unlink(path)


def test_order_goals_unorderable():
    """Two goals that each require the other's variable should fail."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        # gte(X, Y) needs both bound. Neither is provided by a pattern.
        rule = Rule()
        rule.body = [
            Fact("gte", [Term.init_variable("X"), Term.init_variable("Y")]),
            Fact("lte", [Term.init_variable("A"), Term.init_variable("B")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        assert stmt.self_invalid, "should be invalid when unorderable"

        print("PASS: test_order_goals_unorderable")
    finally:
        os.unlink(path)


def test_layer_rules_basic():
    """Layer 0 for standalone, layer 1 for negation dependency."""
    # Manually create analyzed statements for layering test
    stmt_a = AnalyzedStatement()
    stmt_a.relation_name = "reachable"
    stmt_a.source = "rule_a"
    stmt_a.layer = 0
    stmt_a.goals = []

    stmt_b = AnalyzedStatement()
    stmt_b.relation_name = "unreachable"
    stmt_b.source = "rule_b"
    stmt_b.layer = 0

    # stmt_b negates reachable
    neg_goal = AnalyzedGoal()
    neg_goal.goal_class = GoalClass.Negation
    neg_goal.relation_name = "reachable"
    neg_goal.args = []
    neg_goal.arg_cols = []
    neg_goal.segment_var_cols = []
    stmt_b.goals = [neg_goal]

    result = layer_rules([stmt_a, stmt_b])
    assert result == True
    assert stmt_a.layer == 0
    assert stmt_b.layer == 1, "negation of layer 0 should require layer 1, got %d" % stmt_b.layer

    print("PASS: test_layer_rules_basic")


def test_layer_rules_cycle():
    """Mutual negation should detect a cycle."""
    stmt_a = AnalyzedStatement()
    stmt_a.relation_name = "a"
    stmt_a.source = "rule_a"
    stmt_a.layer = 0

    neg_b = AnalyzedGoal()
    neg_b.goal_class = GoalClass.Negation
    neg_b.relation_name = "b"
    neg_b.args = []
    neg_b.arg_cols = []
    neg_b.segment_var_cols = []
    stmt_a.goals = [neg_b]

    stmt_b = AnalyzedStatement()
    stmt_b.relation_name = "b"
    stmt_b.source = "rule_b"
    stmt_b.layer = 0

    neg_a = AnalyzedGoal()
    neg_a.goal_class = GoalClass.Negation
    neg_a.relation_name = "a"
    neg_a.args = []
    neg_a.arg_cols = []
    neg_a.segment_var_cols = []
    stmt_b.goals = [neg_a]

    result = layer_rules([stmt_a, stmt_b])
    assert result == False, "mutual negation cycle should return False"

    print("PASS: test_layer_rules_cycle")


def test_validate_builtin_arity_accepts():
    """Valid arity should not produce errors (we check by not crashing)."""
    goal = AnalyzedGoal()
    goal.predicate = "add"
    goal.builtin_op = BuiltinOp.add
    goal.args = [Term.init_variable("X"), Term.init_variable("Y"), Term.init_variable("Z")]
    goal.arg_cols = [0, 1, 2]

    # Should not raise or print errors for valid arity
    validate_builtin_arity(goal, "test")

    # Test set
    goal2 = AnalyzedGoal()
    goal2.predicate = "set"
    goal2.builtin_op = BuiltinOp.op_set
    goal2.args = [Term.init_variable("Target"), Term.init_number(42)]
    goal2.arg_cols = [0, -1]
    validate_builtin_arity(goal2, "test")

    print("PASS: test_validate_builtin_arity_accepts")


def test_validate_builtin_arity_rejects():
    """Invalid arity should report to stderr but not crash."""
    import io
    import sys

    old_stderr = sys.stderr
    sys.stderr = io.StringIO()

    try:
        goal = AnalyzedGoal()
        goal.predicate = "add"
        goal.builtin_op = BuiltinOp.add
        goal.args = [Term.init_variable("X"), Term.init_variable("Y")]
        goal.arg_cols = [0, 1]
        validate_builtin_arity(goal, "test")

        output = sys.stderr.getvalue()
        assert "arity" in output.lower() or "needs 3" in output, "expected arity error, got: %s" % output

        print("PASS: test_validate_builtin_arity_rejects")
    finally:
        sys.stderr = old_stderr


def test_builtin_from_name():
    assert builtin_from_name("gte") == BuiltinOp.gte
    assert builtin_from_name("@gte") == BuiltinOp.gte
    assert builtin_from_name("add") == BuiltinOp.add
    assert builtin_from_name("set") == BuiltinOp.op_set
    assert builtin_from_name("count") == BuiltinOp.count
    assert builtin_from_name("vdr_sqrt") == BuiltinOp.vdr_sqrt
    assert builtin_from_name("not_a_builtin") is None
    assert builtin_from_name("has_item") is None

    print("PASS: test_builtin_from_name")


def test_is_aggregate():
    assert is_aggregate(BuiltinOp.count) == True
    assert is_aggregate(BuiltinOp.op_sum) == True
    assert is_aggregate(BuiltinOp.op_min) == True
    assert is_aggregate(BuiltinOp.op_max) == True
    assert is_aggregate(BuiltinOp.add) == False
    assert is_aggregate(BuiltinOp.eq) == False

    print("PASS: test_is_aggregate")


def test_analyze_statement_headed():
    """A headed statement should have relation_name set and head args mapped."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.head = "item_name"
        rule.head_fact = Fact("item_name", [Term.init_variable("X"), Term.init_variable("Name")])
        rule.body = [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        assert stmt.relation_name == "item_name"
        assert len(stmt.head_args) == 2
        assert len(stmt.head_arg_cols) == 2

        x_col = columns.index_of("X")
        name_col = columns.index_of("Name")
        assert stmt.head_arg_cols[0] == x_col
        assert stmt.head_arg_cols[1] == name_col

        print("PASS: test_analyze_statement_headed")
    finally:
        os.unlink(path)


def test_analyze_statement_unheaded():
    """An unheaded statement should have empty relation_name."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        assert stmt.relation_name == ""
        assert not stmt.self_invalid

        print("PASS: test_analyze_statement_unheaded")
    finally:
        os.unlink(path)


def test_analyze_statement_uses_prior():
    """A statement that reads columns from prior statements should set uses_prior."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        # Simulate prior columns
        columns.assign("PriorVar", -1)  # column 0 from a prior statement

        rule = Rule()
        rule.head = ""
        rule.body = [
            # This goal references PriorVar which was assigned before prior_columns
            Fact("gte", [Term.init_variable("PriorVar"), Term.init_number(10)]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, prior_columns=1, templates=templates)

        assert stmt.uses_prior, "should detect prior column reference"

        print("PASS: test_analyze_statement_uses_prior")
    finally:
        os.unlink(path)


def test_pattern_with_literal_record():
    """A pattern with a literal record id should not enumerate."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()
        stmt = AnalyzedStatement()

        fact = Fact("store.items.1.name", [Term.init_variable("Name")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.Pattern
        assert goal.plan is not None
        assert goal.plan.record_literal == "1"
        assert goal.plan.record_var_col == -1

        print("PASS: test_pattern_with_literal_record")
    finally:
        os.unlink(path)


def test_negation_on_dotted_path():
    """Negation on a dotted path should be rejected."""
    import io
    import sys

    registry, path = _make_registry()
    old_stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        columns = ColumnMap()
        stmt = AnalyzedStatement()

        fact = Fact("!store.items.X.name", [Term.init_variable("Name")])
        goal = analyze_goal(columns, fact, 0, registry, "test", stmt)

        assert goal.goal_class == GoalClass.ZeroRows
        output = sys.stderr.getvalue()
        assert "negation" in output.lower()

        print("PASS: test_negation_on_dotted_path")
    finally:
        sys.stderr = old_stderr
        os.unlink(path)


def test_template_building():
    """Templates should be built for pattern goals."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.head = ""
        rule.body = [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
            Fact("store.items.X.value", [Term.init_variable("Value")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        assert len(templates) == 2, "got %d templates" % len(templates)

        t0 = templates[0]
        assert t0.segments == ["store", "items", "X", "name"]
        assert t0.leaf_column == columns.index_of("Name")

        t1 = templates[1]
        assert t1.segments == ["store", "items", "X", "value"]
        assert t1.leaf_column == columns.index_of("Value")

        # Both templates should have the same hole column for X
        x_col = columns.index_of("X")
        assert t0.hole_columns[2] == x_col
        assert t1.hole_columns[2] == x_col

        print("PASS: test_template_building")
    finally:
        os.unlink(path)


def test_order_set_before_pattern():
    """A set() goal should be placeable even when its target is unbound,
    because set only requires its source to be bound."""
    registry, path = _make_registry()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.head = ""
        rule.body = [
            # set(RecordId, 1) — binds RecordId to 1
            Fact("set", [Term.init_variable("RecordId"), Term.init_number(1)]),
            # Then use RecordId to look up a specific item
            Fact("store.items.RecordId.name", [Term.init_variable("Name")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        assert not stmt.self_invalid, "should be orderable"
        # set should come first because its source (number 1) is a literal
        assert stmt.goals[0].builtin_op == BuiltinOp.op_set
        assert stmt.goals[1].goal_class == GoalClass.Pattern

        print("PASS: test_order_set_before_pattern")
    finally:
        os.unlink(path)


def test_layer_rules_aggregate():
    """Aggregate over a relation should require layer + 1."""
    stmt_base = AnalyzedStatement()
    stmt_base.relation_name = "scores"
    stmt_base.source = "rule_base"
    stmt_base.layer = 0
    stmt_base.goals = []

    stmt_agg = AnalyzedStatement()
    stmt_agg.relation_name = "total"
    stmt_agg.source = "rule_agg"
    stmt_agg.layer = 0

    agg_goal = AnalyzedGoal()
    agg_goal.goal_class = GoalClass.Aggregate
    agg_goal.builtin_op = BuiltinOp.op_sum
    agg_goal.args = [Term.init_atom("scores"), Term.init_variable("T")]
    agg_goal.arg_cols = [-1, 0]
    agg_goal.segment_var_cols = []
    stmt_agg.goals = [agg_goal]

    result = layer_rules([stmt_base, stmt_agg])
    assert result == True
    assert stmt_base.layer == 0
    assert stmt_agg.layer == 1, "aggregate over layer 0 should require layer 1, got %d" % stmt_agg.layer

    print("PASS: test_layer_rules_aggregate")


def test_head_variable_unbound_in_body():
    """A head variable not appearing in the body should be reported."""
    import io
    import sys

    registry, path = _make_registry()
    old_stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        columns = ColumnMap()

        rule = Rule()
        rule.head = "result"
        rule.head_fact = Fact("result", [Term.init_variable("X"), Term.init_variable("Ghost")])
        rule.body = [
            Fact("store.items.X.name", [Term.init_variable("Name")]),
        ]

        templates = []
        stmt = analyze_statement(columns, rule, "test", registry, 0, templates)

        output = sys.stderr.getvalue()
        assert "Ghost" in output, "should report unbound head variable Ghost"

        # Ghost should have col -1
        ghost_idx = None
        for i in range(len(stmt.head_args)):
            if stmt.head_args[i].variable_name == "Ghost":
                ghost_idx = i
                break
        assert ghost_idx is not None
        assert stmt.head_arg_cols[ghost_idx] == -1

        print("PASS: test_head_variable_unbound_in_body")
    finally:
        sys.stderr = old_stderr
        os.unlink(path)


def run_all():
    test_column_map()
    test_builtin_from_name()
    test_is_aggregate()
    test_analyze_goal_pattern()
    test_analyze_goal_builtin()
    test_analyze_goal_relation()
    test_analyze_goal_negation()
    test_analyze_goal_aggregate()
    test_order_goals_bound_before_unbound()
    test_order_goals_unorderable()
    test_layer_rules_basic()
    test_layer_rules_cycle()
    test_layer_rules_aggregate()
    test_validate_builtin_arity_accepts()
    test_validate_builtin_arity_rejects()
    test_analyze_statement_headed()
    test_analyze_statement_unheaded()
    test_analyze_statement_uses_prior()
    test_pattern_with_literal_record()
    test_negation_on_dotted_path()
    test_template_building()
    test_order_set_before_pattern()
    test_head_variable_unbound_in_body()

    print("\nAll Turn 2 tests passed.")


if __name__ == "__main__":
    run_all()
    