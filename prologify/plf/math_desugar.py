# plf/math_desugar.py
# Desugar extended operators and math constructs into standard builtin goals.
# Each desugar function takes parsed terms and returns a list of Fact goals.

from prologify.core.types import Term, Fact
from prologify.core.enums import TermType


_desugar_counter = 0


def _fresh():
    """Generate a fresh temporary variable name."""
    global _desugar_counter
    _desugar_counter += 1
    return "_ds%d" % _desugar_counter


def reset_counter():
    """Reset the temporary variable counter. Call between independent parses."""
    global _desugar_counter
    _desugar_counter = 0


# --- Absolute value: |X| ---

def desugar_abs(inner_term, out_var_name):
    """Desugar |X| into abs(X, Out).
    Returns (facts, result_term)."""
    out = Term.init_variable(out_var_name)
    facts = [Fact("abs", [inner_term, out])]
    return facts, out


# --- Factorial: N! ---

def desugar_factorial(n_term, out_var_name):
    """Desugar N! into factorial(N, Out).
    Returns (facts, result_term)."""
    out = Term.init_variable(out_var_name)
    facts = [Fact("factorial", [n_term, out])]
    return facts, out


# --- Vector norm: ||V|| ---

def desugar_norm(vec_term, out_var_name):
    """Desugar ||V|| into norm_sq(V, _tmp), sqrt(_tmp, 10, Out).
    Returns (facts, result_term)."""
    tmp = _fresh()
    tmp_term = Term.init_variable(tmp)
    out = Term.init_variable(out_var_name)
    facts = [
        Fact("norm_sq", [vec_term, tmp_term]),
        Fact("sqrt", [tmp_term, Term.init_number(10), out]),
    ]
    return facts, out


# --- Transpose: M' ---

def desugar_transpose(mat_term, out_var_name):
    """Desugar M' into transpose(M, Out).
    Returns (facts, result_term)."""
    out = Term.init_variable(out_var_name)
    facts = [Fact("transpose", [mat_term, out])]
    return facts, out


# --- Exponentiation with rational exponent ---

def desugar_pow_rational(base_term, num_int, den_int, out_var_name):
    """Desugar X ** (N, D) into vdr_pow(X, N, _tmp), then Dth root of _tmp.
    For den_int == 2: sqrt. For den_int == 3: cbrt via Newton.
    General case: Newton nth root.
    Returns (facts, result_term)."""
    out = Term.init_variable(out_var_name)
    facts = []

    if num_int == 1 and den_int == 2:
        # Simple square root
        facts.append(Fact("sqrt", [base_term, Term.init_number(10), out]))
        return facts, out

    if num_int == 1 and den_int == 3:
        facts.append(Fact("cbrt", [base_term, Term.init_number(10), out]))
        return facts, out

    if num_int != 1:
        # Raise to numerator power first
        tmp_pow = _fresh()
        tmp_pow_term = Term.init_variable(tmp_pow)
        facts.append(Fact("vdr_pow", [base_term, Term.init_number(float(num_int)), tmp_pow_term]))
        base_for_root = tmp_pow_term
    else:
        base_for_root = base_term

    # Take denominator root
    if den_int == 2:
        facts.append(Fact("sqrt", [base_for_root, Term.init_number(10), out]))
    elif den_int == 3:
        facts.append(Fact("cbrt", [base_for_root, Term.init_number(10), out]))
    else:
        facts.append(Fact("nth_root", [base_for_root, Term.init_number(float(den_int)), Term.init_number(10), out]))

    return facts, out


# --- Chained comparisons: 0 < X < 1 ---

def desugar_chained_comparison(terms, ops):
    """Desugar a chain of comparisons into pairwise goals.
    terms is [t0, t1, t2, ...], ops is [op_name_0, op_name_1, ...].
    len(ops) == len(terms) - 1.
    Returns a list of Fact goals."""
    facts = []
    for i in range(len(ops)):
        left = terms[i]
        right = terms[i + 1]
        facts.append(Fact(ops[i], [left, right]))
    return facts


# --- Set membership: X in [a, b, c] ---

def desugar_in(var_term, elements):
    """Desugar X in [a, b, c] into a disjunction.
    Since the engine does not have native disjunction, this produces a
    single Fact with a special predicate that the engine expands.
    For now: generate a headed rule that publishes each element,
    then query the relation.
    Returns (setup_rules, query_facts) where setup_rules is a list of Rule
    and query_facts is a list of Fact."""
    rel_name = "_in_%s" % _fresh()
    setup_rules = []
    for elem in elements:
        from prologify.core.types import Rule
        r = Rule()
        r.head = rel_name
        r.head_fact = Fact(rel_name, [elem])
        r.body = []
        setup_rules.append(r)

    query_facts = [Fact(rel_name, [var_term])]
    return setup_rules, query_facts


# --- Set exclusion: X not_in [a, b, c] ---

def desugar_not_in(var_term, elements):
    """Desugar X not_in [a, b, c] into conjunction of neq goals.
    Returns a list of Fact goals."""
    facts = []
    for elem in elements:
        facts.append(Fact("neq", [var_term, elem]))
    return facts


# --- Range: I in 1..100 or I in 0..2..20 ---

def desugar_range(var_term, start_int, end_int, step_int=1):
    """Desugar I in start..end into a relation of enumerated values.
    Returns (setup_rules, query_facts)."""
    rel_name = "_range_%s" % _fresh()
    from prologify.core.types import Rule
    setup_rules = []

    i = start_int
    while i <= end_int:
        r = Rule()
        r.head = rel_name
        r.head_fact = Fact(rel_name, [Term.init_number(float(i))])
        r.body = []
        setup_rules.append(r)
        i += step_int

    query_facts = [Fact(rel_name, [var_term])]
    return setup_rules, query_facts


# --- Summation: sum(I, start, end, expr_goals) ---

def desugar_summation(index_name, start_int, end_int, expr_facts, expr_result_term, out_var_name):
    """Desugar sum(I, start, end, expr) into:
    1. A headed rule that computes expr for each I value and publishes (I, Value)
    2. A sum aggregate over that relation.
    Returns (setup_rules, query_facts)."""
    rel_name = "_sum_rel_%s" % _fresh()
    from prologify.core.types import Rule
    setup_rules = []

    # For each integer I in [start, end]:
    # Publish rel_name(I, ExprResult)
    for i_val in range(start_int, end_int + 1):
        r = Rule()
        r.head = rel_name
        r.head_fact = Fact(rel_name, [
            Term.init_number(float(i_val)),
            Term.init_variable(out_var_name + "_v"),
        ])
        # Body: set I to current value, then all expr goals
        body = [Fact("set", [Term.init_variable(index_name), Term.init_number(float(i_val))])]
        # Substitute index variable in expr_facts
        for ef in expr_facts:
            body.append(ef)
        # Bind the expr result to the head projection variable
        body.append(Fact("set", [
            Term.init_variable(out_var_name + "_v"),
            expr_result_term,
        ]))
        r.body = body
        setup_rules.append(r)

    out = Term.init_variable(out_var_name)
    query_facts = [Fact("sum", [Term.init_atom(rel_name), out])]
    return setup_rules, query_facts


# --- Product: prod(I, start, end, expr_goals) ---

def desugar_product(index_name, start_int, end_int, expr_facts, expr_result_term, out_var_name):
    """Desugar prod(I, start, end, expr) into iterative multiplication.
    Since there is no built-in product aggregate, this generates a chain
    of multiplication goals.
    Returns (facts, result_term)."""
    facts = []
    # Start with 1
    acc_name = _fresh()
    facts.append(Fact("set", [Term.init_variable(acc_name), Term.init_number(1.0)]))

    for i_val in range(start_int, end_int + 1):
        # Set index variable
        facts.append(Fact("set", [Term.init_variable(index_name), Term.init_number(float(i_val))]))
        # Compute expr for this I
        for ef in expr_facts:
            facts.append(ef)
        # Multiply accumulator by expr result
        new_acc = _fresh()
        facts.append(Fact("mul", [
            Term.init_variable(acc_name),
            expr_result_term,
            Term.init_variable(new_acc),
        ]))
        acc_name = new_acc

    out = Term.init_variable(out_var_name)
    facts.append(Fact("set", [out, Term.init_variable(acc_name)]))
    return facts, out


# --- Conditional: Result = A if A > B else B ---

def desugar_conditional(condition_facts, then_term, else_term, out_var_name):
    """Desugar a conditional expression.
    This cannot be done in a single rule — it requires two rules.
    Returns (then_rule_body, else_rule_body) as two lists of Fact.
    The caller must create two separate rules, one with condition goals
    and the then binding, one with negated condition and the else binding."""
    out = Term.init_variable(out_var_name)

    then_body = list(condition_facts) + [Fact("set", [out, then_term])]

    # Negate condition: prefix each comparison with !
    neg_facts = []
    for f in condition_facts:
        neg_facts.append(Fact("!" + f.predicate, list(f.args)))
    else_body = neg_facts + [Fact("set", [out, else_term])]

    return then_body, else_body


# --- Approximate equality: A ~= B @ T ---

def desugar_approx_eq(a_term, b_term, tol_term):
    """Desugar A ~= B @ T into vdr_within_tolerance(A, B, T).
    Returns a single Fact."""
    return Fact("vdr_within_tolerance", [a_term, b_term, tol_term])


# --- Floor division ---

def desugar_floordiv(a_term, b_term, out_var_name):
    """Desugar A // B into div(A, B, _tmp), floor(_tmp, Out).
    For VDR: integer part of the quotient.
    Returns (facts, result_term)."""
    out = Term.init_variable(out_var_name)
    tmp = _fresh()
    tmp_term = Term.init_variable(tmp)
    facts = [
        Fact("div", [a_term, b_term, tmp_term]),
        Fact("floordiv_reduce", [tmp_term, out]),
    ]
    return facts, out
