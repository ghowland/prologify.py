# plf/operators.py
# Operator-to-builtin translation table with precedence.
# Lower precedence number binds tighter.

from prologify.plf.tokens import TT


class OpInfo:
    """One operator entry in the table."""

    def __init__(self, token_type, symbol, builtin_name, precedence, arity, kind):
        self.token_type = token_type
        self.symbol = symbol
        self.builtin_name = builtin_name
        self.precedence = precedence
        self.arity = arity        # 1 = unary, 2 = binary
        self.kind = kind          # "arith", "compare", "assign", "special"


# Operator table: maps token type to OpInfo
_OP_TABLE = {}


def _reg(token_type, symbol, builtin_name, precedence, arity, kind):
    _OP_TABLE[token_type] = OpInfo(token_type, symbol, builtin_name, precedence, arity, kind)


# Arithmetic — precedence 2 (tightest for binary)
_reg(TT.OP_STARSTAR,   "**",  "vdr_pow",   2, 2, "arith")

# Arithmetic — precedence 3
_reg(TT.OP_STAR,        "*",   "mul",       3, 2, "arith")
_reg(TT.OP_SLASH,       "/",   "div",       3, 2, "arith")
_reg(TT.OP_PERCENT,     "%",   "mod",       3, 2, "arith")
_reg(TT.OP_SLASHSLASH,  "//",  "floordiv",  3, 2, "arith")
_reg(TT.OP_DOT,         ".",   "dot",       3, 2, "arith")
_reg(TT.OP_AT,          "@",   "matmul",    3, 2, "arith")

# Arithmetic — precedence 4
_reg(TT.OP_PLUS,        "+",   "add",       4, 2, "arith")
_reg(TT.OP_MINUS,       "-",   "sub",       4, 2, "arith")

# Comparison — precedence 5
_reg(TT.OP_EQEQ,        "==",  "eq",        5, 2, "compare")
_reg(TT.OP_NEQ,         "!=",  "neq",       5, 2, "compare")
_reg(TT.OP_LT,          "<",   "lt",        5, 2, "compare")
_reg(TT.OP_LTE,         "<=",  "lte",       5, 2, "compare")
_reg(TT.OP_GT,          ">",   "gt",        5, 2, "compare")
_reg(TT.OP_GTE,         ">=",  "gte",       5, 2, "compare")
_reg(TT.OP_TILDE_EQ,    "~=",  "vdr_within_tolerance", 5, 2, "compare")

# Assignment — precedence 6 (loosest)
_reg(TT.OP_EQ,          "=",   "set",       6, 2, "assign")


def get_op(token_type):
    """Returns OpInfo for a token type, or None if not an operator."""
    return _OP_TABLE.get(token_type, None)


def is_binary_op(token_type):
    """Returns True if the token type is a binary operator."""
    info = _OP_TABLE.get(token_type, None)
    if info is None:
        return False
    return info.arity == 2


def is_comparison_op(token_type):
    """Returns True if the token type is a comparison operator."""
    info = _OP_TABLE.get(token_type, None)
    if info is None:
        return False
    return info.kind == "compare"


def precedence_of(token_type):
    """Returns precedence for a token type, or -1 if not an operator."""
    info = _OP_TABLE.get(token_type, None)
    if info is None:
        return -1
    return info.precedence


def builtin_name_of(token_type):
    """Returns the builtin name for an operator token type, or None."""
    info = _OP_TABLE.get(token_type, None)
    if info is None:
        return None
    return info.builtin_name
