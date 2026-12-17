# engine/silog_saturation.py
# Fixed-point iteration for headed rules.
# Saturation: run all headed rules in layered order until no new relation rows appear.

from prologify.core.enums import TermType
from prologify.core.types import Term, Row
from prologify.engine.silog_analysis import ColumnMap, analyze_statement, layer_rules
from prologify.engine.silog_engine import (
    EvalState, Relation, eval_statement, copy_row,
    get_or_create_relation, relation_append, find_relation,
    bound_value, row_hash,
)


def publish_head(state, relations, rows):
    """Project head args from each row into the named relation.
    Returns True if any new row was added."""
    stmt = state.statement
    if not stmt.relation_name:
        return False

    rel = get_or_create_relation(relations, stmt.relation_name, len(stmt.head_args))
    any_new = False

    for row in rows:
        projected_cols = []
        for hi in range(len(stmt.head_args)):
            if stmt.head_arg_cols[hi] != -1:
                bound = bound_value(row, None, stmt.head_arg_cols[hi])
                if bound is not None:
                    projected_cols.append(bound)
                else:
                    projected_cols.append(Term.init_variable("_unbound"))
            else:
                projected_cols.append(stmt.head_args[hi])

        is_new = relation_append(rel, Row(projected_cols))
        if is_new:
            any_new = True

    return any_new


def snapshot_counts(relations):
    """Capture row counts before an iteration."""
    return [len(rel.rows) for rel in relations]


def advance_windows(relations, marks):
    """Move semi-naive window_lo forward after each iteration."""
    for i in range(len(relations)):
        if i < len(marks):
            relations[i].window_lo = marks[i]
        else:
            relations[i].window_lo = 0


def run_saturation(registry, sourced_rules, existing_relations=None):
    """Fixed-point iteration for headed rules.
    sourced_rules is a list of (Rule, source_label) tuples.
    Returns the final list of Relation."""
    if existing_relations is not None:
        relations = existing_relations
    else:
        relations = []

    # Filter to headed rules only
    headed = []
    for rule, source in sourced_rules:
        head_name = rule.head
        if not head_name and rule.head_fact.predicate:
            head_name = rule.head_fact.predicate
        if head_name:
            headed.append((rule, source))

    if len(headed) == 0:
        return relations

    # Analyze all statements with a shared ColumnMap
    columns = ColumnMap()
    templates = []
    statements = []

    for rule, source in headed:
        stmt = analyze_statement(columns, rule, source, registry, 0, templates)
        statements.append(stmt)

    # Layer rules
    if not layer_rules(statements):
        return relations

    # Find max layer
    max_layer = 0
    for stmt in statements:
        if stmt.layer > max_layer:
            max_layer = stmt.layer

    # Iterate per layer
    for layer in range(max_layer + 1):
        iteration = 0
        while True:
            marks = snapshot_counts(relations)
            any_new = False

            for stmt in statements:
                if stmt.layer != layer:
                    continue

                state = EvalState()
                state.columns = columns
                state.statement = stmt
                state.registry = registry
                state.relations = relations
                state.templates = templates
                state.restricted = iteration > 0 and stmt.relation_goal_count == 1

                produced = eval_statement(state)
                published_new = publish_head(state, relations, produced)
                if published_new:
                    any_new = True

            advance_windows(relations, marks)
            iteration += 1

            if not any_new:
                break

    return relations
