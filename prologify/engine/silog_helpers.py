# engine/silog_helpers.py
# Term builders, substitution, sort, format, extraction.

from prologify.core.enums import TermType
from prologify.core.types import Term, Fact, Rule, RuleSet, Row, QueryResult

# --- Term builders ---

def v(name):
    """Returns a Variable Term."""
    return Term.init_variable(name)


def atom(text):
    """Returns an Atom Term."""
    return Term.init_atom(text)


def num(value):
    """Returns a Number Term."""
    return Term.init_number(value)


def vdr_term(v_int, d_int, r_int=0):
    """Returns a VDR Term."""
    return Term.init_vdr(v_int, d_int, r_int)


def goal(predicate, args):
    """Returns a Fact (goal)."""
    return Fact(predicate, list(args))


# --- Substitution ---

def substitute_goals(goals, variable_name, replacement_term):
    """Replace a variable with a replacement term across all goal predicates and args.
    For dotted predicates: variable segments matching variable_name are rebuilt.
    For args: matching variable Terms are replaced.
    Returns a new list of Fact."""
    result = []

    for g in goals:
        new_fact = Fact()

        # Predicate: rebuild dotted segments
        pred_raw = g.predicate
        if "." in pred_raw:
            parts = pred_raw.split(".")
            rebuilt = []
            for part in parts:
                if part == variable_name:
                    if replacement_term.term_type == TermType.Number:
                        int_val = int(replacement_term.number_value)
                        rebuilt.append(str(int_val))
                    elif replacement_term.term_type == TermType.Variable:
                        rebuilt.append(replacement_term.variable_name)
                    elif replacement_term.term_type == TermType.Atom:
                        rebuilt.append(replacement_term.atom_str)
                    elif replacement_term.term_type == TermType.Vdr and replacement_term.vdr_value is not None:
                        int_val = int(replacement_term.vdr_value.to_float())
                        rebuilt.append(str(int_val))
                    else:
                        rebuilt.append(part)
                else:
                    rebuilt.append(part)
            new_fact.predicate = ".".join(rebuilt)
        else:
            new_fact.predicate = pred_raw

        # Args: replace matching variable terms
        new_args = []
        for arg in g.args:
            if arg.term_type == TermType.Variable and arg.variable_name == variable_name:
                new_args.append(replacement_term)
            else:
                new_args.append(arg)
        new_fact.args = new_args

        result.append(new_fact)

    return result


def substitute_rule_set(rule_set, variable_name, literal_value):
    """Substitute a variable with an integer literal across all rules in a set.
    Returns a new RuleSet."""
    replacement = Term.init_number(float(literal_value))
    new_rs = RuleSet()
    new_rs.name = rule_set.name
    new_rules = []

    for rule in rule_set.rules:
        new_rule = Rule()
        new_rule.head = rule.head
        new_rule.head_fact = rule.head_fact
        new_rule.body = substitute_goals(rule.body, variable_name, replacement)
        new_rules.append(new_rule)

    new_rs.rules = new_rules
    return new_rs


# --- Sorting ---

def term_less_than(left, right):
    """Ordering for sort: numbers by value, atoms by bytes, numbers before atoms.
    VDR terms compare by float value against numbers."""
    left_is_num = left.term_type == TermType.Number or left.term_type == TermType.Vdr
    right_is_num = right.term_type == TermType.Number or right.term_type == TermType.Vdr

    if left_is_num and right_is_num:
        left_val = _sort_numeric_value(left)
        right_val = _sort_numeric_value(right)
        return left_val < right_val

    if left_is_num and not right_is_num:
        return True  # numbers before atoms
    if not left_is_num and right_is_num:
        return False

    # Both non-numeric: compare as strings
    left_str = left.atom_str if left.term_type == TermType.Atom else left.to_text()
    right_str = right.atom_str if right.term_type == TermType.Atom else right.to_text()
    return left_str < right_str


def _sort_numeric_value(term):
    """Extract a sortable numeric value from a Number or VDR term."""
    if term.term_type == TermType.Number:
        return term.number_value
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return term.vdr_value.to_float()
    return 0.0


def sort_rows(result, column, ascending=True):
    """Stable insertion sort on a single column of a QueryResult.
    Numbers by value, atoms by bytes, numbers before atoms."""
    col_index = result.col(column)
    if col_index is None:
        sys.stderr.write("SILOG HELPERS: sort column not found (unsorted): %s\n" % column)
        return

    rows = result.rows
    for outer in range(1, len(rows)):
        moving = rows[outer]
        moving_key = moving.cols[col_index]
        insert_at = outer

        while insert_at > 0:
            compare_key = rows[insert_at - 1].cols[col_index]
            if ascending:
                should_move = term_less_than(moving_key, compare_key)
            else:
                should_move = term_less_than(compare_key, moving_key)
            if not should_move:
                break
            rows[insert_at] = rows[insert_at - 1]
            insert_at -= 1

        rows[insert_at] = moving


import sys


# --- Format rows ---

def render_term(term):
    """Render a term to a display string.
    VDR: [V, D, R]  (float). Numbers: int if integral. Atoms: raw string."""
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return "%s  (%s)" % (term.vdr_value.bracket(), term.vdr_value.to_float())
    if term.term_type == TermType.Number:
        int_val = int(term.number_value)
        if float(int_val) == term.number_value:
            return str(int_val)
        return str(term.number_value)
    if term.term_type == TermType.Atom:
        return term.atom_str
    if term.term_type == TermType.Variable:
        return "(unbound)"
    return term.to_text()


def format_rows(result, template):
    """Render {ColumnName} holes against row values.
    Returns a list of strings, one per row."""
    lines = []
    for row in result.rows:
        line = _format_one_row(row, result.columns, template)
        lines.append(line)
    return lines


def _format_one_row(row, columns, template):
    """Render one row against a template string."""
    rendered = ""
    i = 0
    t = template

    while i < len(t):
        open_brace = t.find("{", i)
        if open_brace == -1:
            rendered += t[i:]
            break

        rendered += t[i:open_brace]
        close_brace = t.find("}", open_brace)
        if close_brace == -1:
            rendered += t[open_brace:]
            break

        hole_name = t[open_brace + 1:close_brace]
        filled = False

        for ci in range(len(columns)):
            if columns[ci] == hole_name:
                if ci < len(row.cols):
                    rendered += render_term(row.cols[ci])
                    filled = True
                break

        if not filled:
            rendered += "{?}"

        i = close_brace + 1

    return rendered


# --- Extraction ---

def extract_targets(result, column):
    """Pull int values from a named column across all rows.
    Returns a list of int."""
    extracted = []
    col_index = result.col(column)
    if col_index is None:
        return extracted

    for row in result.rows:
        if col_index >= len(row.cols):
            continue
        term = row.cols[col_index]
        if term.term_type == TermType.Number:
            extracted.append(int(term.number_value))
        elif term.term_type == TermType.Vdr and term.vdr_value is not None:
            extracted.append(int(term.vdr_value.to_float()))

    return extracted
