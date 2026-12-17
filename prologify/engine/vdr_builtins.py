# engine/vdr_builtins.py
# VDR-specific builtin implementations.
# All functions are procedural. Delegates to vdr-math.

from prologify.core.enums import TermType
from prologify.core.types import Term


def promote_to_vdr(term):
    """Promote a Number or VDR term to a VDR object.
    Returns VDR object or None."""
    if term.term_type == TermType.Vdr:
        return term.vdr_value
    if term.term_type == TermType.Number:
        try:
            from vdr import VDR
        except ImportError:
            return None
        int_val = int(term.number_value)
        if float(int_val) == term.number_value:
            return VDR(int_val)
        scale = 10 ** 15
        numerator = int(round(term.number_value * scale))
        return VDR(numerator, scale)
    return None


def is_numeric(term):
    """Returns True if the term is Number or Vdr."""
    return term.term_type == TermType.Number or term.term_type == TermType.Vdr


def either_is_vdr(left, right):
    """Returns True if either term is a VDR type."""
    return left.term_type == TermType.Vdr or right.term_type == TermType.Vdr


def numeric_value(term):
    """Extract a float from a Number or VDR term. Returns float or None."""
    if term.term_type == TermType.Number:
        return term.number_value
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return term.vdr_value.to_float()
    return None


def vdr_arithmetic(op_name, left_term, right_term):
    """Perform arithmetic on two terms. If either is VDR, promote both and
    compute in VDR. Otherwise compute in float.
    op_name is one of: 'add', 'sub', 'mul', 'div', 'mod'.
    Returns a Term or None on error."""
    if either_is_vdr(left_term, right_term):
        left_vdr = promote_to_vdr(left_term)
        right_vdr = promote_to_vdr(right_term)
        if left_vdr is None or right_vdr is None:
            return None

        try:
            from vdr import VDR
        except ImportError:
            return None

        if op_name == "add":
            result = left_vdr + right_vdr
        elif op_name == "sub":
            result = left_vdr - right_vdr
        elif op_name == "mul":
            result = left_vdr * right_vdr
        elif op_name == "div":
            if right_vdr == VDR(0):
                return None
            result = left_vdr / right_vdr
        elif op_name == "mod":
            if right_vdr == VDR(0):
                return None
            from vdr.math.number_theory import vdr_mod as _vdr_mod
            result = _vdr_mod(left_vdr, int(right_vdr.to_float()))
        else:
            return None

        return Term.init_vdr_from_obj(result)

    # Both are Number
    left_val = numeric_value(left_term)
    right_val = numeric_value(right_term)
    if left_val is None or right_val is None:
        return None

    if op_name == "add":
        return Term.init_number(left_val + right_val)
    if op_name == "sub":
        return Term.init_number(left_val - right_val)
    if op_name == "mul":
        return Term.init_number(left_val * right_val)
    if op_name == "div":
        if right_val == 0.0:
            return None
        return Term.init_number(left_val / right_val)
    if op_name == "mod":
        if right_val == 0.0:
            return None
        return Term.init_number(left_val % right_val)
    return None


def vdr_comparison(op_name, left_term, right_term):
    """Compare two numeric terms. Returns bool or None on type error.
    op_name is one of: 'lt', 'lte', 'gt', 'gte'."""
    if either_is_vdr(left_term, right_term):
        left_vdr = promote_to_vdr(left_term)
        right_vdr = promote_to_vdr(right_term)
        if left_vdr is None or right_vdr is None:
            return None
        if op_name == "lt":
            return left_vdr < right_vdr
        if op_name == "lte":
            return left_vdr <= right_vdr
        if op_name == "gt":
            return left_vdr > right_vdr
        if op_name == "gte":
            return left_vdr >= right_vdr
        return None

    left_val = numeric_value(left_term)
    right_val = numeric_value(right_term)
    if left_val is None or right_val is None:
        return None

    if op_name == "lt":
        return left_val < right_val
    if op_name == "lte":
        return left_val <= right_val
    if op_name == "gt":
        return left_val > right_val
    if op_name == "gte":
        return left_val >= right_val
    return None
