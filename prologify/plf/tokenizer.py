# plf/tokenizer.py
# Tokenize PLF text into a token stream.
# Handles comments, VDR tuples, decimal-to-VDR conversion, operators, directives.

import sys
from prologify.plf.tokens import TT, Token


# Directive keyword map
_DIRECTIVE_MAP = {
    "mount": TT.DIR_MOUNT,
    "unmount": TT.DIR_UNMOUNT,
    "mounts": TT.DIR_MOUNTS,
    "import": TT.DIR_IMPORT,
    "set": TT.DIR_SET,
    "inspect": TT.DIR_INSPECT,
    "list": TT.DIR_LIST,
    "load": TT.DIR_LOAD,
    "save": TT.DIR_SAVE,
    "help": TT.DIR_HELP,
    "quit": TT.DIR_QUIT,
    "exit": TT.DIR_QUIT,
    "stdlib": TT.DIR_STDLIB,
    "alias": TT.DIR_ALIAS,
    "output": TT.DIR_OUTPUT,
    "experiment": TT.DIR_EXPERIMENT,
}

# Keyword map
_KEYWORD_MAP = {
    "in": TT.KW_IN,
    "not_in": TT.KW_NOT_IN,
    "if": TT.KW_IF,
    "else": TT.KW_ELSE,
    "as": TT.KW_AS,
}


def _is_ident_start(c):
    """Returns True if c can start an identifier."""
    return (c >= "a" and c <= "z") or (c >= "A" and c <= "Z") or c == "_"


def _is_ident_char(c):
    """Returns True if c can continue an identifier."""
    return _is_ident_start(c) or (c >= "0" and c <= "9")


def _is_digit(c):
    return c >= "0" and c <= "9"


def parse_decimal_to_vdr(text):
    """Convert a decimal string to (v, d) integers for VDR construction.
    Handles optional sign, integer part, fractional part, and scientific notation.
    Returns (v_int, d_int) or None on failure."""
    s = text.strip()
    if len(s) == 0:
        return None

    # Handle sign
    negative = False
    pos = 0
    if s[pos] == "-":
        negative = True
        pos += 1
    elif s[pos] == "+":
        pos += 1

    # Split on 'e' or 'E' for scientific notation
    e_pos = -1
    for i in range(pos, len(s)):
        if s[i] == "e" or s[i] == "E":
            e_pos = i
            break

    if e_pos != -1:
        mantissa_str = s[pos:e_pos]
        exp_str = s[e_pos + 1:]
    else:
        mantissa_str = s[pos:]
        exp_str = ""

    # Parse mantissa: integer and fractional parts
    dot_pos = mantissa_str.find(".")
    if dot_pos == -1:
        int_part = mantissa_str
        frac_part = ""
    else:
        int_part = mantissa_str[:dot_pos]
        frac_part = mantissa_str[dot_pos + 1:]

    if len(int_part) == 0:
        int_part = "0"

    # Strip trailing zeros from frac_part for cleaner representation
    # But preserve the count for denominator calculation
    frac_digits = len(frac_part)

    # Build numerator: int_part concatenated with frac_part
    combined = int_part + frac_part
    # Remove leading zeros
    combined = combined.lstrip("0")
    if len(combined) == 0:
        combined = "0"

    try:
        numerator = int(combined)
    except ValueError:
        return None

    # Denominator from fractional digits
    denominator = 1
    for _ in range(frac_digits):
        denominator = denominator * 10

    # Apply scientific notation exponent
    if exp_str:
        try:
            exp_val = int(exp_str)
        except ValueError:
            return None
        if exp_val >= 0:
            for _ in range(exp_val):
                numerator = numerator * 10
        else:
            for _ in range(-exp_val):
                denominator = denominator * 10

    # Apply sign
    if negative:
        numerator = -numerator

    # GCD reduce
    a = abs(numerator)
    b = denominator
    while b != 0:
        a, b = b, a % b
    if a > 0:
        numerator = numerator // a
        denominator = denominator // a

    return (numerator, denominator)


class Tokenizer:
    """Tokenize PLF source text into a list of Token objects."""

    def __init__(self, source):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = []
        self.errors = []

    def _peek(self):
        if self.pos >= len(self.source):
            return "\0"
        return self.source[self.pos]

    def _peek_at(self, offset):
        idx = self.pos + offset
        if idx >= len(self.source):
            return "\0"
        return self.source[idx]

    def _advance(self):
        c = self.source[self.pos]
        self.pos += 1
        if c == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return c

    def _make_token(self, tt, text, line, col):
        t = Token(tt, text, line, col)
        return t

    def _error(self, msg):
        self.errors.append("Line %d, col %d: %s" % (self.line, self.col, msg))

    def _prev_value_token_type(self):
        """Return the token type of the last non-whitespace, non-newline token, or -1."""
        if len(self.tokens) == 0:
            return -1
        i = len(self.tokens) - 1
        while i >= 0:
            tt = self.tokens[i].tt
            if tt != TT.NEWLINE and tt != TT.COMMENT:
                return tt
            i -= 1
        return -1

    def _skip_whitespace(self):
        """Skip spaces and tabs. Newlines are not skipped here."""
        while self.pos < len(self.source):
            c = self._peek()
            if c == " " or c == "\t" or c == "\r":
                self._advance()
            else:
                break

    def _read_comment(self):
        """Read from % to end of line."""
        start_line = self.line
        start_col = self.col
        self._advance()  # skip %
        text = "%"
        while self.pos < len(self.source):
            c = self._peek()
            if c == "\n":
                break
            text += self._advance()
        return self._make_token(TT.COMMENT, text, start_line, start_col)

    def _read_string(self):
        """Read a quoted string. Returns STRING token."""
        start_line = self.line
        start_col = self.col
        self._advance()  # skip opening quote
        text = ""
        while self.pos < len(self.source):
            c = self._peek()
            if c == '"':
                self._advance()
                tok = self._make_token(TT.STRING, '"' + text + '"', start_line, start_col)
                tok.string_value = text
                return tok
            if c == "\n":
                self._error("unterminated string")
                break
            if c == "\\" and self.pos + 1 < len(self.source):
                self._advance()
                nc = self._advance()
                if nc == "n":
                    text += "\n"
                elif nc == "t":
                    text += "\t"
                elif nc == "\\":
                    text += "\\"
                elif nc == '"':
                    text += '"'
                else:
                    text += "\\"
                    text += nc
            else:
                text += self._advance()
        tok = self._make_token(TT.STRING, '"' + text + '"', start_line, start_col)
        tok.string_value = text
        return tok

    def _read_number(self):
        """Read an integer or float. Floats are converted to VDR at tokenize time."""
        start_line = self.line
        start_col = self.col
        text = ""
        has_dot = False
        has_exp = False

        # Optional leading minus is handled by the parser as unary operator,
        # not here, to avoid ambiguity with subtraction.

        while self.pos < len(self.source):
            c = self._peek()
            if _is_digit(c):
                text += self._advance()
            elif c == "." and not has_dot and not has_exp:
                # Check if next char is a digit (decimal point) vs a dotpath separator
                nc = self._peek_at(1)
                if _is_digit(nc):
                    has_dot = True
                    text += self._advance()
                elif nc == ".":
                    # This is a range operator .., stop number parsing
                    break
                else:
                    break
            elif (c == "e" or c == "E") and not has_exp:
                has_exp = True
                text += self._advance()
                # Optional sign after e
                if self.pos < len(self.source):
                    sc = self._peek()
                    if sc == "+" or sc == "-":
                        text += self._advance()
            else:
                break

        if has_dot or has_exp:
            # Float: convert to VDR immediately
            vdr_pair = parse_decimal_to_vdr(text)
            tok = self._make_token(TT.FLOAT, text, start_line, start_col)
            if vdr_pair is not None:
                tok.int_value = vdr_pair[0]  # v
                tok.float_value = float(vdr_pair[1])  # d stored as float for now
            else:
                self._error("invalid decimal literal: %s" % text)
                tok.int_value = 0
                tok.float_value = 1.0
            return tok
        else:
            tok = self._make_token(TT.INTEGER, text, start_line, start_col)
            try:
                tok.int_value = int(text)
            except ValueError:
                self._error("invalid integer literal: %s" % text)
                tok.int_value = 0
            return tok

    def _read_ident_or_dotpath(self):
        """Read an identifier or dotted path.
        A dotpath is an identifier containing at least one internal dot
        where segments on both sides are identifier characters."""
        start_line = self.line
        start_col = self.col
        text = ""

        # Read first segment
        while self.pos < len(self.source):
            c = self._peek()
            if _is_ident_char(c):
                text += self._advance()
            else:
                break

        # Check for dots forming a dotpath
        while self.pos < len(self.source):
            c = self._peek()
            if c == ".":
                nc = self._peek_at(1)
                if nc == ".":
                    # This is a range operator .., stop
                    break
                if _is_ident_start(nc) or _is_digit(nc):
                    # Continue dotpath
                    text += self._advance()  # consume .
                    while self.pos < len(self.source):
                        c2 = self._peek()
                        if _is_ident_char(c2):
                            text += self._advance()
                        else:
                            break
                else:
                    # Dot followed by non-ident: this is a statement-terminating period
                    break
            else:
                break

        # Classify
        if "." in text:
            return self._make_token(TT.DOTPATH, text, start_line, start_col)

        # Check for keywords
        kw = _KEYWORD_MAP.get(text, None)
        if kw is not None:
            return self._make_token(kw, text, start_line, start_col)

        return self._make_token(TT.IDENT, text, start_line, start_col)

    def _read_directive(self):
        """Read a directive starting with ':'."""
        start_line = self.line
        start_col = self.col
        self._advance()  # skip :

        # Check for :- (rule separator)
        if self._peek() == "-":
            self._advance()
            return self._make_token(TT.RULE_SEP, ":-", start_line, start_col)

        # Read directive keyword
        word = ""
        while self.pos < len(self.source):
            c = self._peek()
            if _is_ident_char(c):
                word += self._advance()
            else:
                break

        dt = _DIRECTIVE_MAP.get(word, None)
        if dt is not None:
            return self._make_token(dt, ":" + word, start_line, start_col)

        self._error("unknown directive: :%s" % word)
        return self._make_token(TT.IDENT, ":" + word, start_line, start_col)

    def tokenize(self):
        """Tokenize the entire source. Returns the token list.
        Errors are accumulated in self.errors."""
        while self.pos < len(self.source):
            self._skip_whitespace()

            if self.pos >= len(self.source):
                break

            c = self._peek()
            start_line = self.line
            start_col = self.col

            # Newline
            if c == "\n":
                self._advance()
                self.tokens.append(self._make_token(TT.NEWLINE, "\n", start_line, start_col))
                continue

            # Comment or modulo operator
            if c == "%":
                # % is a comment if at start of line or after newline/whitespace
                # with no preceding expression token.
                # Check if the previous non-whitespace token was a value
                # (IDENT, INTEGER, FLOAT, RPAREN, RBRACKET) — if so, it is modulo.
                prev_tt = self._prev_value_token_type()
                if prev_tt in (TT.IDENT, TT.INTEGER, TT.FLOAT, TT.RPAREN,
                               TT.RBRACKET, TT.DOTPATH):
                    self._advance()
                    if self._peek() == "%":
                        # %% is alternative mod syntax, same as %
                        self._advance()
                        self.tokens.append(self._make_token(TT.OP_PERCENT, "%%", start_line, start_col))
                    else:
                        self.tokens.append(self._make_token(TT.OP_PERCENT, "%", start_line, start_col))
                    continue
                else:
                    tok = self._read_comment()
                    # Comments are skipped, not added to token stream
                    continue

            # String
            if c == '"':
                self.tokens.append(self._read_string())
                continue

            # Number (digit or negative sign check is handled later via unary minus)
            if _is_digit(c):
                self.tokens.append(self._read_number())
                continue

            # Identifier or dotpath
            if _is_ident_start(c):
                self.tokens.append(self._read_ident_or_dotpath())
                continue

            # Variable marker
            if c == "?" and self.pos + 1 < len(self.source):
                nc = self._peek_at(1)
                if nc == "-":
                    # ?- query prefix
                    self._advance()
                    self._advance()
                    self.tokens.append(self._make_token(TT.QUERY, "?-", start_line, start_col))
                    continue
                if _is_ident_start(nc):
                    self._advance()  # skip ?
                    # Read the identifier
                    ident_tok = self._read_ident_or_dotpath()
                    # Wrap as VARMARK + IDENT pair
                    self.tokens.append(self._make_token(TT.VARMARK, "?", start_line, start_col))
                    self.tokens.append(ident_tok)
                    continue

            # Directive or rule separator
            if c == ":":
                self.tokens.append(self._read_directive())
                continue

            # Two-character operators (check before single-character)
            if c == "*" and self._peek_at(1) == "*":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_STARSTAR, "**", start_line, start_col))
                continue

            if c == "/" and self._peek_at(1) == "/":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_SLASHSLASH, "//", start_line, start_col))
                continue

            if c == "=" and self._peek_at(1) == "=":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_EQEQ, "==", start_line, start_col))
                continue

            if c == "!" and self._peek_at(1) == "=":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_NEQ, "!=", start_line, start_col))
                continue

            if c == "<" and self._peek_at(1) == "=":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_LTE, "<=", start_line, start_col))
                continue

            if c == ">" and self._peek_at(1) == "=":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_GTE, ">=", start_line, start_col))
                continue

            if c == "~" and self._peek_at(1) == "=":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_TILDE_EQ, "~=", start_line, start_col))
                continue

            if c == "." and self._peek_at(1) == ".":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_DOTDOT, "..", start_line, start_col))
                continue

            if c == "|" and self._peek_at(1) == "|":
                self._advance()
                self._advance()
                self.tokens.append(self._make_token(TT.OP_DPIPE, "||", start_line, start_col))
                continue

            # Single-character tokens
            if c == "(":
                self._advance()
                self.tokens.append(self._make_token(TT.LPAREN, "(", start_line, start_col))
                continue

            if c == ")":
                self._advance()
                self.tokens.append(self._make_token(TT.RPAREN, ")", start_line, start_col))
                continue

            if c == "[":
                self._advance()
                self.tokens.append(self._make_token(TT.LBRACKET, "[", start_line, start_col))
                continue

            if c == "]":
                self._advance()
                self.tokens.append(self._make_token(TT.RBRACKET, "]", start_line, start_col))
                continue

            if c == ",":
                self._advance()
                self.tokens.append(self._make_token(TT.COMMA, ",", start_line, start_col))
                continue

            if c == ".":
                # Period at end of statement (not part of a dotpath, not ..)
                self._advance()
                self.tokens.append(self._make_token(TT.PERIOD, ".", start_line, start_col))
                continue

            if c == "!":
                self._advance()
                self.tokens.append(self._make_token(TT.BANG, "!", start_line, start_col))
                continue

            if c == "+":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_PLUS, "+", start_line, start_col))
                continue

            if c == "-":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_MINUS, "-", start_line, start_col))
                continue

            if c == "*":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_STAR, "*", start_line, start_col))
                continue

            if c == "/":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_SLASH, "/", start_line, start_col))
                continue

            if c == "=":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_EQ, "=", start_line, start_col))
                continue

            if c == "<":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_LT, "<", start_line, start_col))
                continue

            if c == ">":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_GT, ">", start_line, start_col))
                continue

            if c == "@":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_AT, "@", start_line, start_col))
                continue

            if c == "|":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_PIPE, "|", start_line, start_col))
                continue

            if c == "'":
                self._advance()
                self.tokens.append(self._make_token(TT.OP_APOSTROPHE, "'", start_line, start_col))
                continue

            # Unknown character
            self._error("unexpected character: %r" % c)
            self._advance()

        # Append EOF
        self.tokens.append(self._make_token(TT.EOF, "", self.line, self.col))
        return self.tokens


def tokenize(source):
    """Tokenize PLF source text. Returns (tokens, errors).
    Tokens is a list of Token. Errors is a list of strings."""
    t = Tokenizer(source)
    tokens = t.tokenize()
    return tokens, t.errors
