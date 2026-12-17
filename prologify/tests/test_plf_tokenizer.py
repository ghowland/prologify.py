# tests/test_plf_tokenizer.py
# Tokenizer tests for the PLF parser.

from prologify.plf.tokenizer import tokenize, parse_decimal_to_vdr
from prologify.plf.tokens import TT


def test_basic_tokens():
    tokens, errors = tokenize("?- sm.particles.X.charge(Charge).")
    assert len(errors) == 0, errors
    assert tokens[0].tt == TT.QUERY
    assert tokens[1].tt == TT.DOTPATH
    assert tokens[1].text == "sm.particles.X.charge"
    assert tokens[2].tt == TT.LPAREN
    assert tokens[3].tt == TT.IDENT
    assert tokens[3].text == "Charge"
    assert tokens[4].tt == TT.RPAREN
    assert tokens[5].tt == TT.PERIOD
    assert tokens[6].tt == TT.EOF
    print("PASS: test_basic_tokens")


def test_operators():
    tokens, errors = tokenize("A + B * C")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.IDENT in types
    assert TT.OP_PLUS in types
    assert TT.OP_STAR in types
    print("PASS: test_operators")


def test_two_char_operators():
    tokens, errors = tokenize("A ** B // C == D != E >= F <= G ~= H")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt not in (TT.EOF, TT.IDENT)]
    assert TT.OP_STARSTAR in types
    assert TT.OP_SLASHSLASH in types
    assert TT.OP_EQEQ in types
    assert TT.OP_NEQ in types
    assert TT.OP_GTE in types
    assert TT.OP_LTE in types
    assert TT.OP_TILDE_EQ in types
    print("PASS: test_two_char_operators")


def test_vdr_literal_tokens():
    tokens, errors = tokenize("(1, 3)")
    assert len(errors) == 0
    assert tokens[0].tt == TT.LPAREN
    assert tokens[1].tt == TT.INTEGER
    assert tokens[1].int_value == 1
    assert tokens[2].tt == TT.COMMA
    assert tokens[3].tt == TT.INTEGER
    assert tokens[3].int_value == 3
    assert tokens[4].tt == TT.RPAREN
    print("PASS: test_vdr_literal_tokens")


def test_string_token():
    tokens, errors = tokenize('"confirmed"')
    assert len(errors) == 0
    assert tokens[0].tt == TT.STRING
    assert tokens[0].string_value == "confirmed"
    print("PASS: test_string_token")


def test_comment_skipped():
    tokens, errors = tokenize("A + B % this is a comment\nC")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt not in (TT.EOF, TT.NEWLINE)]
    assert TT.COMMENT not in types
    idents = [t.text for t in tokens if t.tt == TT.IDENT]
    assert "A" in idents
    assert "B" in idents
    assert "C" in idents
    print("PASS: test_comment_skipped")


def test_directive_tokens():
    tokens, errors = tokenize(':mount sm "data/sm"')
    assert len(errors) == 0
    assert tokens[0].tt == TT.DIR_MOUNT
    assert tokens[1].tt == TT.IDENT
    assert tokens[1].text == "sm"
    assert tokens[2].tt == TT.STRING
    print("PASS: test_directive_tokens")


def test_rule_separator():
    tokens, errors = tokenize("head(X) :- body(X).")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.RULE_SEP in types
    print("PASS: test_rule_separator")


def test_bang_token():
    tokens, errors = tokenize("!visited(X)")
    assert len(errors) == 0
    assert tokens[0].tt == TT.BANG
    print("PASS: test_bang_token")


def test_varmark():
    tokens, errors = tokenize("?X")
    assert len(errors) == 0
    assert tokens[0].tt == TT.VARMARK
    assert tokens[1].tt == TT.IDENT
    assert tokens[1].text == "X"
    print("PASS: test_varmark")


def test_float_token():
    tokens, errors = tokenize("3.14")
    assert len(errors) == 0
    assert tokens[0].tt == TT.FLOAT
    assert tokens[0].int_value == 157  # v (GCD-reduced from 314/100)
    assert int(tokens[0].float_value) == 50  # d (GCD-reduced from 314/100)
    print("PASS: test_float_token")


def test_scientific_notation():
    tokens, errors = tokenize("2.5e3")
    assert len(errors) == 0
    assert tokens[0].tt == TT.FLOAT
    print("PASS: test_scientific_notation")


def test_parse_decimal_to_vdr():
    assert parse_decimal_to_vdr("3.14") == (157, 50)
    assert parse_decimal_to_vdr("0.5") == (1, 2)
    assert parse_decimal_to_vdr("-1.5") == (-3, 2)
    assert parse_decimal_to_vdr("100") == (100, 1)
    assert parse_decimal_to_vdr("0.001") == (1, 1000)
    print("PASS: test_parse_decimal_to_vdr")


def test_list_tokens():
    tokens, errors = tokenize("[1, 2, 3]")
    assert len(errors) == 0
    assert tokens[0].tt == TT.LBRACKET
    assert tokens[1].tt == TT.INTEGER
    assert tokens[-2].tt == TT.RBRACKET
    print("PASS: test_list_tokens")


def test_range_operator():
    tokens, errors = tokenize("1..100")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.OP_DOTDOT in types
    print("PASS: test_range_operator")


def test_keyword_in():
    tokens, errors = tokenize("X in [1, 2]")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.KW_IN in types
    print("PASS: test_keyword_in")


def test_modulo_vs_comment():
    tokens, errors = tokenize("A % B")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.OP_PERCENT in types
    print("PASS: test_modulo_vs_comment")


def test_modulo_comment_start_of_line():
    tokens, errors = tokenize("% this is a comment")
    assert len(errors) == 0
    types = [t.tt for t in tokens if t.tt != TT.EOF]
    assert TT.OP_PERCENT not in types
    print("PASS: test_modulo_comment_start_of_line")


def run_all():
    test_basic_tokens()
    test_operators()
    test_two_char_operators()
    test_vdr_literal_tokens()
    test_string_token()
    test_comment_skipped()
    test_directive_tokens()
    test_rule_separator()
    test_bang_token()
    test_varmark()
    test_float_token()
    test_scientific_notation()
    test_parse_decimal_to_vdr()
    test_list_tokens()
    test_range_operator()
    test_keyword_in()
    test_modulo_vs_comment()
    test_modulo_comment_start_of_line()
    print("\nAll PLF tokenizer tests passed.")


if __name__ == "__main__":
    run_all()
    