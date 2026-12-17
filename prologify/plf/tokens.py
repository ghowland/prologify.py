# plf/tokens.py
# Token type constants and Token class for the PLF tokenizer.


class TT:
    """Token type constants. Plain integer tags."""

    EOF = 0
    INTEGER = 1
    FLOAT = 2
    STRING = 3
    IDENT = 4
    DOTPATH = 5
    LPAREN = 6
    RPAREN = 7
    LBRACKET = 8
    RBRACKET = 9
    COMMA = 10
    PERIOD = 11
    QUERY = 12
    RULE_SEP = 13
    BANG = 14
    VARMARK = 15
    COMMENT = 16
    NEWLINE = 17

    # Operators
    OP_PLUS = 30
    OP_MINUS = 31
    OP_STAR = 32
    OP_SLASH = 33
    OP_PERCENT = 34
    OP_STARSTAR = 35
    OP_SLASHSLASH = 36
    OP_EQ = 37
    OP_EQEQ = 38
    OP_NEQ = 39
    OP_LT = 40
    OP_LTE = 41
    OP_GT = 42
    OP_GTE = 43
    OP_TILDE_EQ = 44
    OP_AT = 45
    OP_PIPE = 46
    OP_DPIPE = 47
    OP_APOSTROPHE = 48
    OP_DOT = 49
    OP_DOTDOT = 50

    # Directives
    DIR_MOUNT = 60
    DIR_UNMOUNT = 61
    DIR_MOUNTS = 62
    DIR_IMPORT = 63
    DIR_SET = 64
    DIR_INSPECT = 65
    DIR_LIST = 66
    DIR_LOAD = 67
    DIR_SAVE = 68
    DIR_HELP = 69
    DIR_QUIT = 70
    DIR_STDLIB = 71
    DIR_ALIAS = 72
    DIR_OUTPUT = 73
    DIR_EXPERIMENT = 74

    # Keywords
    KW_IN = 80
    KW_NOT_IN = 81
    KW_IF = 82
    KW_ELSE = 83
    KW_AS = 84


# Maps for display
_NAMES = {
    0: "EOF", 1: "INTEGER", 2: "FLOAT", 3: "STRING", 4: "IDENT",
    5: "DOTPATH", 6: "LPAREN", 7: "RPAREN", 8: "LBRACKET", 9: "RBRACKET",
    10: "COMMA", 11: "PERIOD", 12: "QUERY", 13: "RULE_SEP", 14: "BANG",
    15: "VARMARK", 16: "COMMENT", 17: "NEWLINE",
    30: "OP_PLUS", 31: "OP_MINUS", 32: "OP_STAR", 33: "OP_SLASH",
    34: "OP_PERCENT", 35: "OP_STARSTAR", 36: "OP_SLASHSLASH",
    37: "OP_EQ", 38: "OP_EQEQ", 39: "OP_NEQ", 40: "OP_LT", 41: "OP_LTE",
    42: "OP_GT", 43: "OP_GTE", 44: "OP_TILDE_EQ", 45: "OP_AT",
    46: "OP_PIPE", 47: "OP_DPIPE", 48: "OP_APOSTROPHE", 49: "OP_DOT",
    50: "OP_DOTDOT",
    60: "DIR_MOUNT", 61: "DIR_UNMOUNT", 62: "DIR_MOUNTS", 63: "DIR_IMPORT",
    64: "DIR_SET", 65: "DIR_INSPECT", 66: "DIR_LIST", 67: "DIR_LOAD",
    68: "DIR_SAVE", 69: "DIR_HELP", 70: "DIR_QUIT", 71: "DIR_STDLIB",
    72: "DIR_ALIAS", 73: "DIR_OUTPUT", 74: "DIR_EXPERIMENT",
    80: "KW_IN", 81: "KW_NOT_IN", 82: "KW_IF", 83: "KW_ELSE", 84: "KW_AS",
}


def tt_name(tt):
    """Return display name for a token type integer."""
    return _NAMES.get(tt, "UNKNOWN(%d)" % tt)


class Token:
    """One token from the PLF tokenizer."""

    def __init__(self, tt=0, text="", line=0, col=0):
        self.tt = tt
        self.text = text
        self.line = line
        self.col = col
        # Parsed values set by tokenizer for literals
        self.int_value = 0
        self.float_value = 0.0
        self.string_value = ""

    def __repr__(self):
        return "Token(%s, %r, L%d:%d)" % (tt_name(self.tt), self.text, self.line, self.col)
        