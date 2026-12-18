# plf/parser.py
# Parse PLF token stream into Term/Fact/Rule/RuleSet.
# Output is the same data structures the prologify engine executes.
# No new AST or IR is created.

import sys
from prologify.plf.tokens import TT, tt_name
from prologify.plf.operators import get_op, is_binary_op, is_comparison_op, precedence_of, builtin_name_of
from prologify.core.types import Term, Fact, Rule, RuleSet
from prologify.core.enums import TermType


class ParseError:
    """One parse error with location."""

    def __init__(self, message, line, col):
        self.message = message
        self.line = line
        self.col = col

    def __repr__(self):
        return "ParseError(L%d:%d: %s)" % (self.line, self.col, self.message)


class ParseResult:
    """Output of parsing one PLF source."""

    def __init__(self):
        self.directives = []     # list of (directive_type, args_list) tuples
        self.rules = []          # list of Rule (headed)
        self.queries = []        # list of Rule (unheaded, from ?- lines)
        self.errors = []         # list of ParseError


class Parser:
    """Parse a token list into ParseResult."""

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.result = ParseResult()
        self._temp_counter = 0

    def _peek(self):
        if self.pos >= len(self.tokens):
            return self.tokens[-1]  # EOF
        return self.tokens[self.pos]

    def _peek_tt(self):
        return self._peek().tt

    def _advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, tt):
        tok = self._peek()
        if tok.tt != tt:
            self._error("expected %s, got %s (%r)" % (tt_name(tt), tt_name(tok.tt), tok.text))
            return None
        return self._advance()

    def _error(self, msg):
        tok = self._peek()
        self.result.errors.append(ParseError(msg, tok.line, tok.col))

    def _skip_newlines(self):
        while self._peek_tt() == TT.NEWLINE:
            self._advance()

    def _fresh_temp(self):
        """Generate a fresh temporary variable name."""
        self._temp_counter += 1
        return "_t%d" % self._temp_counter

    # --- Top-level parsing ---

    def parse(self):
        """Parse the entire token stream. Returns ParseResult."""
        while self._peek_tt() != TT.EOF:
            self._skip_newlines()
            if self._peek_tt() == TT.EOF:
                break

            tt = self._peek_tt()

            # Directive
            if tt >= TT.DIR_MOUNT and tt <= TT.DIR_EXPERIMENT:
                self._parse_directive()
                continue

            # Query: ?- goals.
            if tt == TT.QUERY:
                self._parse_query()
                continue

            # Headed rule or bare goal: starts with IDENT or DOTPATH
            if tt == TT.IDENT or tt == TT.DOTPATH:
                self._parse_rule_or_query()
                continue

            # Skip unknown tokens
            self._error("unexpected token: %s (%r)" % (tt_name(tt), self._peek().text))
            self._advance()

        return self.result

    def _parse_directive(self):
        """Parse a directive line. Consumes tokens to end of line or period.
        Joins IDENT/OP_SLASH/IDENT sequences into single path strings."""
        tok = self._advance()
        dir_type = tok.tt
        args = []

        while self._peek_tt() != TT.NEWLINE and self._peek_tt() != TT.EOF and self._peek_tt() != TT.PERIOD:
            t = self._peek()
            if t.tt == TT.STRING:
                args.append(("string", t.string_value))
                self._advance()
            elif t.tt == TT.IDENT or t.tt == TT.DOTPATH:
                # Collect path: join IDENT (/ IDENT)* sequences
                path_text = t.text
                self._advance()
                while (self._peek_tt() == TT.OP_SLASH
                       and self._peek_at_offset(1) in (TT.IDENT, TT.DOTPATH)):
                    self._advance()  # skip /
                    path_text += "/" + self._peek().text
                    self._advance()  # skip next ident
                args.append(("ident", path_text))
            elif t.tt == TT.INTEGER:
                args.append(("int", t.int_value))
                self._advance()
            elif t.tt == TT.LPAREN:
                vdr = self._parse_vdr_literal()
                if vdr is not None:
                    args.append(("vdr", vdr))
            elif t.tt == TT.KW_AS:
                args.append(("ident", "as"))
                self._advance()
            else:
                args.append(("raw", t.text))
                self._advance()

        # Consume trailing period or newline
        if self._peek_tt() == TT.PERIOD:
            self._advance()

        self.result.directives.append((dir_type, args))

    def _parse_query(self):
        """Parse ?- goal_list. into an unheaded Rule."""
        self._advance()  # skip ?-
        goals = self._parse_goal_list()
        if self._peek_tt() == TT.PERIOD:
            self._advance()

        rule = Rule()
        rule.head = ""
        rule.head_fact = Fact()
        rule.body = goals
        self.result.queries.append(rule)

    def _parse_rule_or_query(self):
        """Parse either a headed rule (name(...) :- ...) or a bare query line."""
        # Save position to backtrack if needed
        save_pos = self.pos

        # Try to read: IDENT LPAREN arg_list RPAREN
        head_tok = self._peek()
        if head_tok.tt == TT.IDENT:
            # Could be head of a rule, or a bare builtin/relation goal
            self._advance()
            if self._peek_tt() == TT.LPAREN:
                # Read head args
                self._advance()  # skip (
                head_args = self._parse_arg_list()
                if self._peek_tt() == TT.RPAREN:
                    self._advance()  # skip )
                else:
                    self._error("expected ) after head arguments")

                # Check for :- (rule separator)
                if self._peek_tt() == TT.RULE_SEP:
                    self._advance()  # skip :-
                    goals = self._parse_goal_list()
                    if self._peek_tt() == TT.PERIOD:
                        self._advance()

                    rule = Rule()
                    rule.head = head_tok.text
                    rule.head_fact = Fact(head_tok.text, head_args)
                    rule.body = goals
                    self.result.rules.append(rule)
                    return
                else:
                    # Not a headed rule — backtrack and parse as goal list
                    self.pos = save_pos

            elif head_tok.text and self._peek_tt() == TT.OP_EQ:
                # Assignment: Name = expr
                self.pos = save_pos
            else:
                self.pos = save_pos

        # Parse as bare goal list (implicit query)
        if head_tok.tt == TT.DOTPATH:
            # Dotpath at start is definitely a pattern goal, treat as query
            pass

        goals = self._parse_goal_list()
        if self._peek_tt() == TT.PERIOD:
            self._advance()

        if len(goals) > 0:
            rule = Rule()
            rule.head = ""
            rule.head_fact = Fact()
            rule.body = goals
            self.result.queries.append(rule)

    # --- Goal list parsing ---

    def _parse_goal_list(self):
        """Parse comma-separated goals. Returns list of Fact."""
        goals = []
        first = self._parse_goal()
        if first is not None:
            if isinstance(first, list):
                goals.extend(first)
            else:
                goals.append(first)

        while self._peek_tt() == TT.COMMA:
            self._advance()  # skip comma
            self._skip_newlines()
            g = self._parse_goal()
            if g is not None:
                if isinstance(g, list):
                    goals.extend(g)
                else:
                    goals.append(g)

        return goals

    def _parse_goal(self):
        """Parse one goal. Returns a Fact, a list of Facts (from operator expansion), or None."""
        self._skip_newlines()
        tt = self._peek_tt()

        # Negation
        if tt == TT.BANG:
            self._advance()
            inner = self._parse_goal()
            if inner is None:
                return None
            if isinstance(inner, list):
                # Negate only the first goal in a list
                if len(inner) > 0:
                    inner[0].predicate = "!" + inner[0].predicate
                return inner
            inner.predicate = "!" + inner.predicate
            return inner

        # Dotpath pattern goal: mount.path.X.field(Arg)
        if tt == TT.DOTPATH:
            return self._parse_pattern_goal()

        # Identifier: could be builtin call, relation, or assignment
        if tt == TT.IDENT:
            return self._parse_ident_goal()

        # Variable marker: ?X = expr
        if tt == TT.VARMARK:
            self._advance()
            return self._parse_ident_goal()

        # Parenthesised expression as a standalone goal (rare)
        if tt == TT.LPAREN:
            # Could be a VDR literal at start of a comparison: (1, 3) > X
            return self._parse_expr_goal()

        # Integer or float at start of a comparison: 0 < X
        if tt == TT.INTEGER or tt == TT.FLOAT:
            return self._parse_expr_goal()

        self._error("expected a goal, got %s (%r)" % (tt_name(tt), self._peek().text))
        return None

    def _parse_pattern_goal(self):
        """Parse a dotpath pattern goal: mount.path.X.field(Arg)"""
        tok = self._advance()
        predicate = tok.text

        args = []
        if self._peek_tt() == TT.LPAREN:
            self._advance()  # skip (
            args = self._parse_arg_list()
            if self._peek_tt() == TT.RPAREN:
                self._advance()
            else:
                self._error("expected ) after pattern arguments")

        fact = Fact(predicate, args)

        # Check for postfix operator or comparison after the pattern
        if is_binary_op(self._peek_tt()) and self._peek_tt() != TT.OP_EQ:
            # Comparison or arithmetic on the leaf: sm.particles.X.charge(Q), Q > (1, 3)
            # This is handled at the goal_list level, not here
            pass

        return fact

    def _parse_ident_goal(self):
        """Parse a goal starting with an identifier.
        Could be: builtin(args), relation(args), or Name = expr."""
        tok = self._advance()
        name = tok.text

        # Check for assignment: Name = expr
        if self._peek_tt() == TT.OP_EQ:
            self._advance()  # skip =
            return self._parse_assignment(name)

        # Check for function call: name(args)
        if self._peek_tt() == TT.LPAREN:
            self._advance()  # skip (
            args = self._parse_arg_list()
            if self._peek_tt() == TT.RPAREN:
                self._advance()
            else:
                self._error("expected ) after arguments")
            return Fact(name, args)

        # Check for comparison: Name > value
        if is_comparison_op(self._peek_tt()):
            return self._parse_comparison_from_ident(name)

        # Bare identifier: relation with no args
        return Fact(name, [])

    def _parse_assignment(self, target_name):
        """Parse Name = expr. Returns one or more Facts.
        Simple case: Name = value → set(Name, value)
        Complex case: Name = A + B → add(A, B, Name)"""
        target_term = Term.init_variable(target_name)

        # Check for simple function call: Name = fn(args)
        if self._peek_tt() == TT.IDENT and self._peek_at_offset(1) == TT.LPAREN:
            fn_tok = self._advance()
            self._advance()  # skip (
            args = self._parse_arg_list()
            if self._peek_tt() == TT.RPAREN:
                self._advance()
            else:
                self._error("expected ) after function arguments")

            # fn(args, Name) — append target as output arg
            args.append(target_term)
            return Fact(fn_tok.text, args)

        # Parse expression
        expr_facts, result_term = self._parse_expression(0)

        if len(expr_facts) == 0:
            # Simple assignment: Name = value
            return Fact("set", [target_term, result_term])

        # Complex expression: the last fact's output is the result
        # Rebind the last fact's output variable to the target
        last_fact = expr_facts[-1]
        if len(last_fact.args) >= 3:
            last_fact.args[-1] = target_term
        else:
            # Fallback: add a set
            expr_facts.append(Fact("set", [target_term, result_term]))

        return expr_facts

    def _parse_comparison_from_ident(self, left_name):
        """Parse Name > value, Name == value, etc.
        Returns a Fact or list of Facts for chained comparisons."""
        left_term = Term.init_variable(left_name)
        facts = []

        while is_comparison_op(self._peek_tt()):
            op_tok = self._advance()
            op_name = builtin_name_of(op_tok.tt)

            # Handle ~= with @ tolerance
            if op_tok.tt == TT.OP_TILDE_EQ:
                right = self._parse_atom()
                tol = None
                if self._peek_tt() == TT.OP_AT:
                    self._advance()  # skip @
                    tol = self._parse_atom()
                if tol is not None:
                    facts.append(Fact("vdr_within_tolerance", [left_term, right, tol]))
                else:
                    self._error("~= requires @ tolerance")
                left_term = right
                continue

            right = self._parse_atom()
            facts.append(Fact(op_name, [left_term, right]))

            # For chained comparisons: 0 < X < 1
            # The right becomes the left for the next comparison
            left_term = right

        if len(facts) == 1:
            return facts[0]
        return facts

    def _parse_expr_goal(self):
        """Parse a goal that starts with a value (for chained comparisons like 0 < X < 1)."""
        left = self._parse_atom()

        if is_comparison_op(self._peek_tt()):
            facts = []
            left_term = left

            while is_comparison_op(self._peek_tt()):
                op_tok = self._advance()
                op_name = builtin_name_of(op_tok.tt)

                if op_tok.tt == TT.OP_TILDE_EQ:
                    right = self._parse_atom()
                    tol = None
                    if self._peek_tt() == TT.OP_AT:
                        self._advance()
                        tol = self._parse_atom()
                    if tol is not None:
                        facts.append(Fact("vdr_within_tolerance", [left_term, right, tol]))
                    left_term = right
                    continue

                right = self._parse_atom()
                facts.append(Fact(op_name, [left_term, right]))
                left_term = right

            if len(facts) == 1:
                return facts[0]
            return facts

        self._error("expected comparison operator after value in goal position")
        return None

    # --- Expression parsing (precedence climbing) ---

    def _parse_expression(self, min_prec):
        """Parse an expression with precedence climbing.
        Returns (facts_list, result_term) where facts_list is a list of
        Fact goals that compute intermediate values, and result_term is
        the Term holding the final result."""
        facts = []
        left_term = self._parse_atom()

        while True:
            tt = self._peek_tt()
            if not is_binary_op(tt):
                break
            prec = precedence_of(tt)
            if prec < min_prec:
                break
            # Do not consume comparison operators in expression context
            # (they are goal-level, not expression-level)
            op_info = get_op(tt)
            if op_info.kind == "compare":
                break

            op_tok = self._advance()
            op_name = builtin_name_of(op_tok.tt)

            # Parse right side with tighter precedence
            right_facts, right_term = self._parse_expression(prec - 1)
            facts.extend(right_facts)

            # Generate temp variable for result
            temp_name = self._fresh_temp()
            temp_term = Term.init_variable(temp_name)

            facts.append(Fact(op_name, [left_term, right_term, temp_term]))
            left_term = temp_term

        return facts, left_term

    # --- Atom parsing (single value) ---

    def _parse_atom(self):
        """Parse a single atomic value. Returns a Term."""
        tt = self._peek_tt()

        if tt == TT.INTEGER:
            tok = self._advance()
            return Term.init_number(float(tok.int_value))

        if tt == TT.FLOAT:
            tok = self._advance()
            # Float was converted to VDR at tokenize time
            v_val = tok.int_value
            d_val = int(tok.float_value)
            if d_val == 0:
                d_val = 1
            return Term.init_vdr(v_val, d_val, 0)

        if tt == TT.STRING:
            tok = self._advance()
            return Term.init_atom(tok.string_value)

        if tt == TT.IDENT:
            tok = self._advance()
            # Bare identifier: variable or atom depending on context
            # In arg position, identifiers are variables by default
            return Term.init_variable(tok.text)

        if tt == TT.VARMARK:
            self._advance()  # skip ?
            tok = self._expect(TT.IDENT)
            if tok is None:
                return Term.init_variable("_error")
            return Term.init_variable(tok.text)

        if tt == TT.LPAREN:
            # VDR literal: (V, D) or (V, D, R)
            vdr = self._parse_vdr_literal()
            if vdr is not None:
                return vdr
            return Term.init_number(0)

        if tt == TT.LBRACKET:
            return self._parse_list_literal()

        if tt == TT.OP_MINUS:
            # Unary minus
            self._advance()
            inner = self._parse_atom()
            if inner.term_type == TermType.Number:
                return Term.init_number(-inner.number_value)
            if inner.term_type == TermType.Vdr and inner.vdr_value is not None:
                neg = -inner.vdr_value
                return Term.init_vdr_from_obj(neg)
            self._error("unary minus requires a numeric value")
            return inner

        self._error("expected a value, got %s (%r)" % (tt_name(tt), self._peek().text))
        self._advance()
        return Term.init_variable("_error")

    def _parse_vdr_literal(self):
        """Parse (V, D) or (V, D, R). Returns a Term or None."""
        self._advance()  # skip (

        v_term = self._parse_atom()
        v_val = self._term_to_int(v_term)
        if v_val is None:
            self._error("VDR V component must be an integer")
            # Try to recover: skip to closing paren
            self._skip_to_rparen()
            return None

        if self._peek_tt() != TT.COMMA:
            # Not a VDR literal — this is a parenthesised expression
            # Return the inner value as-is
            if self._peek_tt() == TT.RPAREN:
                self._advance()
            return v_term

        self._advance()  # skip comma

        d_term = self._parse_atom()
        d_val = self._term_to_int(d_term)
        if d_val is None:
            self._error("VDR D component must be an integer")
            self._skip_to_rparen()
            return None

        r_val = 0
        if self._peek_tt() == TT.COMMA:
            self._advance()  # skip comma
            r_term = self._parse_atom()
            r_int = self._term_to_int(r_term)
            if r_int is not None:
                r_val = r_int
            else:
                # R could be a nested VDR — for now treat as int
                self._error("VDR R component must be an integer (nested VDR remainder not yet supported)")

        if self._peek_tt() == TT.RPAREN:
            self._advance()
        else:
            self._error("expected ) after VDR literal")

        if d_val == 0:
            self._error("VDR denominator must be nonzero")
            d_val = 1

        return Term.init_vdr(v_val, d_val, r_val)

    def _parse_list_literal(self):
        """Parse [a, b, c]. Returns a List Term."""
        self._advance()  # skip [
        items = []

        if self._peek_tt() != TT.RBRACKET:
            items.append(self._parse_atom())
            while self._peek_tt() == TT.COMMA:
                self._advance()
                items.append(self._parse_atom())

        if self._peek_tt() == TT.RBRACKET:
            self._advance()
        else:
            self._error("expected ] after list")

        return Term.init_list(items)

    def _parse_arg_list(self):
        """Parse comma-separated arguments inside parentheses. Returns list of Term."""
        args = []
        if self._peek_tt() == TT.RPAREN:
            return args

        args.append(self._parse_atom())
        while self._peek_tt() == TT.COMMA:
            self._advance()
            args.append(self._parse_atom())

        return args

    # --- Helpers ---

    def _term_to_int(self, term):
        """Extract an integer from a Term. Returns int or None."""
        if term.term_type == TermType.Number:
            int_val = int(term.number_value)
            if float(int_val) == term.number_value:
                return int_val
        return None

    def _skip_to_rparen(self):
        """Skip tokens until a closing paren or end of line."""
        depth = 1
        while self.pos < len(self.tokens):
            tt = self._peek_tt()
            if tt == TT.LPAREN:
                depth += 1
            elif tt == TT.RPAREN:
                depth -= 1
                if depth <= 0:
                    self._advance()
                    return
            elif tt == TT.NEWLINE or tt == TT.EOF:
                return
            self._advance()

    def _peek_at_offset(self, offset):
        """Peek at token type at pos + offset."""
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return TT.EOF
        return self.tokens[idx].tt


def parse(tokens):
    """Parse a token list into a ParseResult."""
    p = Parser(tokens)
    return p.parse()


def parse_text(source):
    """Tokenize and parse PLF source text. Returns ParseResult."""
    from prologify.plf.tokenizer import tokenize
    tokens, tok_errors = tokenize(source)
    result = parse(tokens)
    for err in tok_errors:
        result.errors.append(ParseError(err, 0, 0))
    return result


def parse_to_rule_set(source, name=""):
    """Parse PLF source text into a RuleSet ready for execution.
    Headed rules go into the RuleSet. Queries are appended as unheaded rules.
    Returns (RuleSet, directives, errors)."""
    pr = parse_text(source)
    rs = RuleSet(name)
    rs.rules = list(pr.rules) + list(pr.queries)
    return rs, pr.directives, pr.errors
