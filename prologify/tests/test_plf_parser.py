# tests/test_plf_parser.py
# Parser tests for PLF syntax.

from prologify.plf.parser import parse_text, parse_to_rule_set
from prologify.core.enums import TermType
from prologify.plf.tokens import TT


def test_parse_simple_query():
    r = parse_text("?- sm.particles.X.name(Name).")
    assert len(r.errors) == 0, r.errors
    assert len(r.queries) == 1
    assert len(r.queries[0].body) == 1
    g = r.queries[0].body[0]
    assert g.predicate == "sm.particles.X.name"
    assert len(g.args) == 1
    assert g.args[0].term_type == TermType.Variable
    assert g.args[0].variable_name == "Name"
    print("PASS: test_parse_simple_query")


def test_parse_multi_goal_query():
    r = parse_text("?- sm.particles.X.charge(Q), Q > (1, 3), sm.particles.X.name(Name).")
    assert len(r.errors) == 0, r.errors
    assert len(r.queries) == 1
    body = r.queries[0].body
    assert len(body) == 3
    assert body[0].predicate == "sm.particles.X.charge"
    assert body[1].predicate == "gt"
    assert body[2].predicate == "sm.particles.X.name"
    print("PASS: test_parse_multi_goal_query")


def test_parse_headed_rule():
    r = parse_text("heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).")
    assert len(r.errors) == 0, r.errors
    assert len(r.rules) == 1
    rule = r.rules[0]
    assert rule.head == "heavy"
    assert len(rule.head_fact.args) == 2
    assert len(rule.body) == 3
    print("PASS: test_parse_headed_rule")


def test_parse_vdr_literal():
    r = parse_text("?- eq(X, (13, 264)).")
    assert len(r.errors) == 0, r.errors
    body = r.queries[0].body
    assert len(body) == 1
    arg = body[0].args[1]
    assert arg.term_type == TermType.Vdr
    assert arg.vdr_value.v == 13
    assert arg.vdr_value.d == 264
    print("PASS: test_parse_vdr_literal")


def test_parse_vdr_three_component():
    r = parse_text("?- eq(X, (1, 3, 0)).")
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.Vdr
    assert arg.vdr_value.v == 1
    assert arg.vdr_value.d == 3
    print("PASS: test_parse_vdr_three_component")


def test_parse_string_atom():
    r = parse_text('?- eq(Name, "sword").')
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.Atom
    assert arg.atom_str == "sword"
    print("PASS: test_parse_string_atom")


def test_parse_integer_arg():
    r = parse_text("?- gte(X, 42).")
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.Number
    assert arg.number_value == 42.0
    print("PASS: test_parse_integer_arg")


def test_parse_negation():
    r = parse_text("?- !visited(X).")
    assert len(r.errors) == 0, r.errors
    g = r.queries[0].body[0]
    assert g.predicate == "!visited"
    print("PASS: test_parse_negation")


def test_parse_comparison_operators():
    cases = [
        ("?- A == B.", "eq"),
        ("?- A != B.", "neq"),
        ("?- A < B.", "lt"),
        ("?- A <= B.", "lte"),
        ("?- A > B.", "gt"),
        ("?- A >= B.", "gte"),
    ]
    for source, expected in cases:
        r = parse_text(source)
        assert len(r.errors) == 0, "%s: %s" % (source, r.errors)
        assert r.queries[0].body[0].predicate == expected, "%s: got %s" % (source, r.queries[0].body[0].predicate)
    print("PASS: test_parse_comparison_operators")


def test_parse_assignment_simple():
    r = parse_text("?- X = 42.")
    assert len(r.errors) == 0, r.errors
    g = r.queries[0].body[0]
    assert g.predicate == "set"
    assert g.args[0].variable_name == "X"
    assert g.args[1].number_value == 42.0
    print("PASS: test_parse_assignment_simple")


def test_parse_assignment_expression():
    r = parse_text("?- set(A, 10), set(B, 20), Sum = A + B.")
    assert len(r.errors) == 0, r.errors
    body = r.queries[0].body
    assert len(body) >= 3
    # Last goal(s) should include an add
    preds = [g.predicate for g in body]
    assert "add" in preds, "expected add in %s" % preds
    print("PASS: test_parse_assignment_expression")


def test_parse_function_call_assignment():
    r = parse_text("?- R = sqrt(X, 10).")
    assert len(r.errors) == 0, r.errors
    body = r.queries[0].body
    # Should produce: sqrt(X, 10, R)
    assert len(body) >= 1
    g = body[0]
    assert g.predicate == "sqrt"
    assert len(g.args) == 3
    assert g.args[2].variable_name == "R"
    print("PASS: test_parse_function_call_assignment")


def test_parse_list_literal():
    r = parse_text("?- eq(X, [1, 2, 3]).")
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.List
    assert len(arg.list_items) == 3
    print("PASS: test_parse_list_literal")


def test_parse_directive_mount():
    r = parse_text(':mount sm "data/sm"')
    assert len(r.errors) == 0, r.errors
    assert len(r.directives) == 1
    dt, args = r.directives[0]
    assert dt == TT.DIR_MOUNT
    print("PASS: test_parse_directive_mount")


def test_parse_directive_import():
    r = parse_text(":import vdr.math.number_theory.harmonic as harmonic")
    assert len(r.errors) == 0, r.errors
    assert len(r.directives) == 1
    dt, args = r.directives[0]
    assert dt == TT.DIR_IMPORT
    print("PASS: test_parse_directive_import")


def test_parse_chained_comparison():
    r = parse_text("?- 0 < X, X < 1.")
    assert len(r.errors) == 0, r.errors
    body = r.queries[0].body
    assert len(body) == 2
    assert body[0].predicate == "lt"
    assert body[1].predicate == "lt"
    print("PASS: test_parse_chained_comparison")


def test_parse_approx_eq():
    r = parse_text("?- A ~= B @ (1, 1000).")
    assert len(r.errors) == 0, r.errors
    g = r.queries[0].body[0]
    assert g.predicate == "vdr_within_tolerance"
    assert len(g.args) == 3
    print("PASS: test_parse_approx_eq")


def test_parse_unary_minus():
    r = parse_text("?- eq(X, -5).")
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.Number
    assert arg.number_value == -5.0
    print("PASS: test_parse_unary_minus")


def test_parse_float_to_vdr():
    r = parse_text("?- eq(X, 3.14).")
    assert len(r.errors) == 0, r.errors
    arg = r.queries[0].body[0].args[1]
    assert arg.term_type == TermType.Vdr
    print("PASS: test_parse_float_to_vdr")


def test_parse_to_rule_set():
    rs, directives, errors = parse_to_rule_set(
        "heavy(N, M) :- sm.particles.X.name(N), sm.particles.X.mass(M), M > (1, 1).\n"
        "?- heavy(Name, Mass).",
        name="test"
    )
    assert len(errors) == 0, errors
    assert rs.name == "test"
    assert len(rs.rules) == 2  # 1 headed + 1 query
    assert rs.rules[0].head == "heavy"
    assert rs.rules[1].head == ""
    print("PASS: test_parse_to_rule_set")


def test_parse_multiple_rules():
    source = """
    reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To).
    reachable(From, To) :- reachable(From, Mid), reachable(Mid, To).
    ?- reachable(From, To).
    """
    r = parse_text(source)
    assert len(r.errors) == 0, r.errors
    assert len(r.rules) == 2
    assert len(r.queries) == 1
    print("PASS: test_parse_multiple_rules")


def test_parse_varmark():
    r = parse_text("?- sm.particles.?X.charge(Q).")
    assert len(r.errors) == 0, r.errors
    # The ?X should produce a variable term in the predicate
    # Since it is part of a dotpath, the parser handles it at a higher level
    print("PASS: test_parse_varmark")


def run_all():
    test_parse_simple_query()
    test_parse_multi_goal_query()
    test_parse_headed_rule()
    test_parse_vdr_literal()
    test_parse_vdr_three_component()
    test_parse_string_atom()
    test_parse_integer_arg()
    test_parse_negation()
    test_parse_comparison_operators()
    test_parse_assignment_simple()
    test_parse_assignment_expression()
    test_parse_function_call_assignment()
    test_parse_list_literal()
    test_parse_directive_mount()
    test_parse_directive_import()
    test_parse_chained_comparison()
    test_parse_approx_eq()
    test_parse_unary_minus()
    test_parse_float_to_vdr()
    test_parse_to_rule_set()
    test_parse_multiple_rules()
    test_parse_varmark()
    print("\nAll PLF parser tests passed.")


if __name__ == "__main__":
    run_all()
    