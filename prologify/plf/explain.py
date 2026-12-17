# plf/explain.py
# Explain command: parse PLF fragment, run analysis, format output.
# Shows goal types, column bindings, width estimates, execution order.

import sys
from prologify.plf.parser import parse_text
from prologify.core.types import Term, Fact, Rule
from prologify.core.enums import TermType, GoalClass, BuiltinOp
from prologify.engine.silog_analysis import ColumnMap, analyze_statement, AnalyzedStatement


def explain(source, registry):
    """Explain a PLF fragment. Parses, analyzes, and returns a formatted string."""
    result = parse_text(source)

    if len(result.errors) > 0:
        lines = ["Parse errors:"]
        for err in result.errors:
            lines.append("  L%d:%d: %s" % (err.line, err.col, err.message))
        return "\n".join(lines)

    # Collect all rules and queries
    all_rules = list(result.rules) + list(result.queries)
    if len(all_rules) == 0:
        return "No rules or queries found in input."

    output_parts = []
    for rule in all_rules:
        part = _explain_rule(rule, registry)
        output_parts.append(part)

    return "\n".join(output_parts)


def _explain_rule(rule, registry):
    """Explain one rule. Returns a formatted string."""
    lines = []
    is_headed = bool(rule.head)

    if is_headed:
        lines.append("")
        lines.append("  Rule Analysis:")
        lines.append("")
        head_args = ", ".join([_term_text(a) for a in rule.head_fact.args])
        lines.append("  Head:   %s(%s)" % (rule.head, head_args))
        lines.append("  Type:   Headed rule -- publishes to relation '%s'" % rule.head)
    else:
        lines.append("")
        lines.append("  Statement Analysis (%d goals):" % len(rule.body))

    # Run analysis
    columns = ColumnMap()
    templates = []
    try:
        stmt = analyze_statement(columns, rule, "explain", registry, 0, templates)
    except Exception as e:
        lines.append("  Analysis failed: %s" % e)
        return "\n".join(lines)

    if is_headed:
        lines.append("  Layer:  %d" % stmt.layer)

    lines.append("")

    # Explain each goal
    for gi in range(len(stmt.goals)):
        goal = stmt.goals[gi]
        lines.extend(_explain_goal(goal, gi + 1, columns, registry))

    # Execution order
    lines.append("  Execution Order (after optimisation):")
    for gi in range(len(stmt.goals)):
        goal = stmt.goals[gi]
        authored = goal.authored_index + 1
        gc_name = _goal_class_name(goal.goal_class)
        width = _estimate_width(goal)
        lines.append("    %d. Goal %d -- %s (width %s)" % (gi + 1, authored, gc_name, width))
    lines.append("")

    # Column summary
    col_names = list(columns.names)
    lines.append("  Columns at completion: %s" % ", ".join(col_names))

    if is_headed:
        # Projection
        head_cols = []
        for i in range(len(stmt.head_arg_cols)):
            col_idx = stmt.head_arg_cols[i]
            if col_idx != -1 and col_idx < len(col_names):
                head_cols.append(col_names[col_idx])
            else:
                head_cols.append(_term_text(stmt.head_args[i]))
        lines.append("  Projection: %s -> relation '%s'" % (", ".join(head_cols), stmt.relation_name))

    lines.append("")
    return "\n".join(lines)


def _explain_goal(goal, number, columns, registry):
    """Explain one analyzed goal. Returns a list of lines."""
    lines = []
    gc_name = _goal_class_name(goal.goal_class)

    lines.append("  Goal %d: %s" % (number, goal.predicate))
    lines.append("    Type:     %s" % gc_name)

    if goal.goal_class == GoalClass.Pattern:
        plan = goal.plan
        if plan is not None:
            lines.append("    Mount:    %s" % plan.mount_name)

            # Path walk
            path_parts = []
            for si in range(len(goal.segments)):
                seg = goal.segments[si]
                col = goal.segment_var_cols[si] if si < len(goal.segment_var_cols) else -1
                if col != -1 and col < len(columns.names):
                    var_name = columns.names[col]
                    if plan.enumerable_keys is not None and si == plan.record_segment_index:
                        path_parts.append("[%s: enumerate %d keys]" % (var_name, len(plan.enumerable_keys)))
                    else:
                        path_parts.append("[%s: bound from col %d]" % (var_name, col))
                else:
                    path_parts.append(seg)
            lines.append("    Path:     %s" % " -> ".join(path_parts))

            # Bindings
            binds = []
            for si in range(len(goal.segment_var_cols)):
                col = goal.segment_var_cols[si]
                if col != -1 and col < len(columns.names):
                    binds.append("%s (column %d)" % (columns.names[col], col))
            if goal.leaf_col != -1 and goal.leaf_col < len(columns.names):
                binds.append("%s (column %d)" % (columns.names[goal.leaf_col], goal.leaf_col))
            if len(binds) > 0:
                lines.append("    Binds:    %s" % ", ".join(binds))

            width = _estimate_width(goal)
            lines.append("    Width:    %s" % width)

    elif goal.goal_class == GoalClass.BuiltinFunction:
        op_name = _builtin_op_name(goal.builtin_op) if goal.builtin_op is not None else goal.predicate
        lines.append("    Builtin:  %s" % op_name)

        # Required bindings
        requires = []
        for i in range(len(goal.arg_cols)):
            col = goal.arg_cols[i]
            if col != -1 and col < len(columns.names):
                requires.append("%s (column %d)" % (columns.names[col], col))
        if len(requires) > 0:
            lines.append("    Uses:     %s" % ", ".join(requires))

        # Determine if filter or bind
        if goal.builtin_op in (BuiltinOp.eq, BuiltinOp.neq, BuiltinOp.lt, BuiltinOp.lte,
                                BuiltinOp.gt, BuiltinOp.gte):
            lines.append("    Effect:   Filter -- keeps or drops rows")
        elif goal.builtin_op in (BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul,
                                  BuiltinOp.div, BuiltinOp.mod):
            if len(goal.arg_cols) >= 3:
                out_col = goal.arg_cols[2]
                if out_col != -1 and out_col < len(columns.names):
                    lines.append("    Binds:    %s (column %d)" % (columns.names[out_col], out_col))
            lines.append("    Effect:   Compute -- binds output variable")

    elif goal.goal_class == GoalClass.Relation:
        lines.append("    Relation: %s" % goal.relation_name)
        binds = []
        for i in range(len(goal.arg_cols)):
            col = goal.arg_cols[i]
            if col != -1 and col < len(columns.names):
                binds.append("%s (column %d)" % (columns.names[col], col))
        if len(binds) > 0:
            lines.append("    Columns:  %s" % ", ".join(binds))

    elif goal.goal_class == GoalClass.Negation:
        lines.append("    Negates:  %s" % goal.relation_name)
        lines.append("    Effect:   Filter -- keeps rows with no match")

    elif goal.goal_class == GoalClass.Aggregate:
        op_name = _builtin_op_name(goal.builtin_op) if goal.builtin_op is not None else "aggregate"
        lines.append("    Aggregate: %s" % op_name)

    lines.append("")
    return lines


def _estimate_width(goal):
    """Estimate the row multiplication factor for a goal."""
    if goal.goal_class == GoalClass.Pattern:
        plan = goal.plan
        if plan is not None:
            if plan.record_var_col != -1 and plan.enumerable_keys is not None:
                return "%d (one row per key)" % len(plan.enumerable_keys)
            return "1 (direct resolve)"
    if goal.goal_class == GoalClass.BuiltinFunction:
        return "1 (filter or compute)"
    if goal.goal_class == GoalClass.Relation:
        return "varies (relation join)"
    if goal.goal_class == GoalClass.Negation:
        return "1 (filter)"
    if goal.goal_class == GoalClass.Aggregate:
        return "1 (aggregate)"
    return "?"


def _goal_class_name(gc):
    """Human-readable goal class name."""
    names = {
        GoalClass.Pattern: "Pattern",
        GoalClass.BuiltinFunction: "Builtin",
        GoalClass.Relation: "Relation",
        GoalClass.Negation: "Negation",
        GoalClass.Aggregate: "Aggregate",
        GoalClass.ZeroRows: "ZeroRows (invalid)",
    }
    return names.get(gc, "Unknown(%d)" % gc)


def _builtin_op_name(op):
    """Human-readable builtin op name."""
    names = {
        BuiltinOp.eq: "eq (==)", BuiltinOp.neq: "neq (!=)",
        BuiltinOp.lt: "lt (<)", BuiltinOp.lte: "lte (<=)",
        BuiltinOp.gt: "gt (>)", BuiltinOp.gte: "gte (>=)",
        BuiltinOp.add: "add (+)", BuiltinOp.sub: "sub (-)",
        BuiltinOp.mul: "mul (*)", BuiltinOp.div: "div (/)",
        BuiltinOp.mod: "mod (%)", BuiltinOp.op_set: "set (=)",
        BuiltinOp.count: "count", BuiltinOp.op_sum: "sum",
        BuiltinOp.op_min: "min", BuiltinOp.op_max: "max",
    }
    return names.get(op, "op(%d)" % op)


def _term_text(term):
    """Short text for a term."""
    if term.term_type == TermType.Variable:
        return term.variable_name
    if term.term_type == TermType.Atom:
        return '"%s"' % term.atom_str
    if term.term_type == TermType.Number:
        iv = int(term.number_value)
        if float(iv) == term.number_value:
            return str(iv)
        return str(term.number_value)
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return "(%d, %d)" % (term.vdr_value.v, term.vdr_value.d)
    return term.to_text()
