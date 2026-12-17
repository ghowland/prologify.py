# engine/silog_engine.py
# The waterfall evaluator. Runs analyzed statements against mounted data.
# No analysis here — that is silog_analysis. This module only evaluates.

import sys
from prologify.core.enums import TermType, GoalClass, BuiltinOp, LeafKind
from prologify.core.types import Term, Row, PathNotFound
from prologify.engine.path_resolve import is_variable_segment
from prologify.engine import vdr_builtins

MAX_STAGED = 12


class Staged:
    """Temporary bindings within a goal pass.
    Fixed-size parallel arrays of column indices and values."""

    def __init__(self):
        self.cols = [-1] * MAX_STAGED
        self.values = [None] * MAX_STAGED
        self.count = 0

    def mark(self):
        return self.count

    def rewind(self, saved):
        self.count = saved

    def stage(self, col, value):
        if self.count >= MAX_STAGED:
            return
        self.cols[self.count] = col
        self.values[self.count] = value
        self.count += 1

    def find(self, col):
        """Search staged bindings last-to-first. Returns Term or None."""
        i = self.count
        while i > 0:
            i -= 1
            if self.cols[i] == col:
                return self.values[i]
        return None


class Relation:
    """Accumulated relation rows with dedup."""

    def __init__(self, name, arity):
        self.name = name
        self.arity = arity
        self.rows = []
        self.dedup = set()
        self.window_lo = 0


class EvalState:
    """Evaluation context for one statement execution."""

    def __init__(self):
        self.columns = None
        self.statement = None
        self.registry = None
        self.relations = []
        self.restricted = False
        self.templates = []
        self.fn_registry = None
        self.fn_registry = None


# --- Helpers ---

def is_unbound(term):
    """The unbound sentinel is a Variable-typed Term."""
    return term.term_type == TermType.Variable


def bound_value(row, staged, col):
    """Returns the ground term at a column, checking staged first then row.
    Returns None if unbound or out of range."""
    if col < 0:
        return None
    if staged is not None:
        found = staged.find(col)
        if found is not None:
            return found
    if col >= len(row.cols):
        return None
    term = row.cols[col]
    if is_unbound(term):
        return None
    return term


def new_row_from(col_count, base_row, staged):
    """Allocate a new Row with staged values applied on top of base_row."""
    cols = []
    for i in range(col_count):
        if base_row is not None and i < len(base_row.cols):
            cols.append(base_row.cols[i])
        else:
            cols.append(Term.init_variable("_unbound"))
    if staged is not None:
        for si in range(staged.count):
            target_col = staged.cols[si]
            if 0 <= target_col < col_count:
                cols[target_col] = staged.values[si]
    return Row(cols)


def copy_row(col_count, source_row):
    """Copy a row, extending or truncating to col_count columns."""
    cols = []
    for i in range(col_count):
        if i < len(source_row.cols):
            cols.append(source_row.cols[i])
        else:
            cols.append(Term.init_variable("_unbound"))
    return Row(cols)


def term_test_equals(left, right):
    """Ground-vs-ground equality. Type mismatch returns False."""
    if left.term_type != right.term_type:
        # Cross-type: Number vs Vdr can be compared by promoting
        if vdr_builtins.is_numeric(left) and vdr_builtins.is_numeric(right):
            if vdr_builtins.either_is_vdr(left, right):
                left_vdr = vdr_builtins.promote_to_vdr(left)
                right_vdr = vdr_builtins.promote_to_vdr(right)
                if left_vdr is not None and right_vdr is not None:
                    return left_vdr == right_vdr
        return False
    return left.equals(right)


def row_hash(row):
    """Hash a row for dedup. Uses term type + value fields."""
    parts = []
    for term in row.cols:
        parts.append(term.term_type)
        if term.term_type == TermType.Atom:
            parts.append(hash(term.atom_str))
        elif term.term_type == TermType.Number:
            parts.append(hash(term.number_value))
        elif term.term_type == TermType.Vdr and term.vdr_value is not None:
            parts.append(hash(term.vdr_value))
        elif term.term_type == TermType.Variable:
            parts.append(hash(term.variable_name))
        else:
            parts.append(0)
    return hash(tuple(parts))


def arg_value(row, goal, arg_index):
    """Resolve one argument: if it has a column mapping, look up bound value.
    Otherwise return the literal term."""
    if goal.arg_cols[arg_index] != -1:
        return bound_value(row, None, goal.arg_cols[arg_index])
    return goal.args[arg_index]


def trim_quotes(atom_text):
    """Strip one layer of double quotes if present."""
    if len(atom_text) >= 2 and atom_text[0] == '"' and atom_text[-1] == '"':
        return atom_text[1:-1]
    return atom_text


def _value_to_term(value, leaf_kind):
    """Convert a resolved mount value to a Term based on leaf_kind."""
    if isinstance(value, PathNotFound):
        return None

    if isinstance(value, bool):
        return Term.init_number(1.0 if value else 0.0)

    if isinstance(value, int):
        return Term.init_number(float(value))

    if isinstance(value, float):
        return Term.init_number(value)

    if isinstance(value, str):
        return Term.init_atom(value)

    if isinstance(value, dict):
        if "v" in value and "d" in value:
            v = value.get("v", 0)
            d = value.get("d", 1)
            r = value.get("r", 0)
            try:
                return Term.init_vdr(v, d, r)
            except Exception:
                return Term.init_atom(str(value))
        return Term.init_atom(str(value))

    if isinstance(value, list):
        items = []
        for item in value:
            t = _value_to_term(item, LeafKind.str_val)
            if t is not None:
                items.append(t)
        return Term.init_list(items)

    return Term.init_atom(str(value))


# --- Unify and emit ---

def unify_leaf_and_emit(state, goal, row, staged, leaf_term, out_rows):
    """Bind-once discipline: unbound variable binds, bound variable tests equality.
    Emits a new row to out_rows on success."""
    col_count = state.columns.count()

    if is_unbound(leaf_term):
        return  # unsupported leaf, absence

    if goal.leaf_arg is None:
        # No leaf arg: pattern matched, emit with staged
        out_rows.append(new_row_from(col_count, row, staged))
        return

    arg = goal.leaf_arg

    if arg.term_type == TermType.Variable:
        existing = bound_value(row, staged, goal.leaf_col)
        if existing is not None:
            if not term_test_equals(existing, leaf_term):
                return  # mismatch, drop row
            out_rows.append(new_row_from(col_count, row, staged))
            return
        saved = staged.mark()
        staged.stage(goal.leaf_col, leaf_term)
        out_rows.append(new_row_from(col_count, row, staged))
        staged.rewind(saved)
        return

    if arg.term_type == TermType.Number:
        if not vdr_builtins.is_numeric(leaf_term):
            return
        if term_test_equals(arg, leaf_term):
            out_rows.append(new_row_from(col_count, row, staged))
        return

    if arg.term_type == TermType.Vdr:
        if not vdr_builtins.is_numeric(leaf_term):
            return
        if term_test_equals(arg, leaf_term):
            out_rows.append(new_row_from(col_count, row, staged))
        return

    if arg.term_type == TermType.Atom:
        if leaf_term.term_type != TermType.Atom:
            return
        expected = trim_quotes(arg.atom_str)
        if leaf_term.atom_str == expected:
            out_rows.append(new_row_from(col_count, row, staged))
        return


# --- Pattern pass ---

def pass_pattern(state, goal, in_rows):
    """Enumerate mount data against pattern segments.
    Returns list of output rows."""
    out_rows = []
    for row in in_rows:
        staged = Staged()
        _pattern_enumerate(state, goal, row, staged, out_rows)
    return out_rows


def _pattern_enumerate(state, goal, row, staged, out_rows):
    """Enumerate records for a pattern goal."""
    plan = goal.plan
    if plan is None:
        return

    registry = state.registry
    segs = goal.segments

    if plan.record_segment_index == -1 and plan.record_var_col == -1 and not plan.record_literal:
        # All-literal path: resolve the full dotted predicate directly
        full_path = goal.predicate
        value = state.registry.resolve(full_path)
        if isinstance(value, PathNotFound):
            return
        leaf_term = _value_to_term(value, plan.leaf_kind)
        if leaf_term is None:
            return
        unify_leaf_and_emit(state, goal, row, staged, leaf_term, out_rows)
    elif plan.record_var_col != -1:
        # Variable at record position
        existing = bound_value(row, staged, plan.record_var_col)
        if existing is not None:
            # Bound: resolve with the bound value
            record_key = _term_to_path_segment(existing)
            if record_key is None:
                return
            _pattern_resolve_leaf(state, goal, row, staged, segs, plan, record_key, out_rows)
        else:
            # Unbound: enumerate all keys
            keys = plan.enumerable_keys
            if keys is None:
                return
            for key in keys:
                saved = staged.mark()
                key_term = _key_to_term(key)
                staged.stage(plan.record_var_col, key_term)
                _pattern_resolve_leaf(state, goal, row, staged, segs, plan, key, out_rows)
                staged.rewind(saved)
    elif plan.record_literal:
        # Literal record position
        _pattern_resolve_leaf(state, goal, row, staged, segs, plan, plan.record_literal, out_rows)
    else:
        # No record position: direct path resolution
        _pattern_resolve_leaf(state, goal, row, staged, segs, plan, None, out_rows)


def _pattern_resolve_leaf(state, goal, row, staged, segs, plan, record_key, out_rows):
    """Resolve the full path and handle tail steps with variable enumeration."""
    registry = state.registry

    # Build the path, substituting bound variables and the record key
    if plan.tail_steps:
        _pattern_tail_enumerate(state, goal, row, staged, segs, plan, record_key, 0, out_rows)
    else:
        # No tail steps: resolve directly
        path = _build_resolved_path(segs, goal, row, staged, record_key, plan)
        if path is None:
            return
        value = registry.resolve(path)
        if isinstance(value, PathNotFound):
            return
        leaf_term = _value_to_term(value, plan.leaf_kind)
        if leaf_term is None:
            return
        unify_leaf_and_emit(state, goal, row, staged, leaf_term, out_rows)


def _pattern_tail_enumerate(state, goal, row, staged, segs, plan, record_key, step_index, out_rows):
    """Walk tail steps, enumerating at variable positions."""
    if step_index >= len(plan.tail_steps):
        # All tail steps resolved: build path and resolve leaf
        path = _build_resolved_path(segs, goal, row, staged, record_key, plan)
        if path is None:
            return
        value = state.registry.resolve(path)
        if isinstance(value, PathNotFound):
            return
        leaf_term = _value_to_term(value, plan.leaf_kind)
        if leaf_term is None:
            return
        unify_leaf_and_emit(state, goal, row, staged, leaf_term, out_rows)
        return

    step = plan.tail_steps[step_index]

    if step.var_col == -1:
        # Literal step: proceed to next
        _pattern_tail_enumerate(state, goal, row, staged, segs, plan, record_key, step_index + 1, out_rows)
        return

    # Variable step: check if bound
    existing = bound_value(row, staged, step.var_col)
    if existing is not None:
        # Bound: proceed with this value
        _pattern_tail_enumerate(state, goal, row, staged, segs, plan, record_key, step_index + 1, out_rows)
        return

    # Unbound: enumerate children at this position
    partial_path = _build_partial_path(segs, goal, row, staged, record_key, plan, step.seg_index)
    if partial_path is None:
        return

    children = state.registry.list_children(partial_path)
    for child_key in children:
        saved = staged.mark()
        key_term = _key_to_term(child_key)
        staged.stage(step.var_col, key_term)
        _pattern_tail_enumerate(state, goal, row, staged, segs, plan, record_key, step_index + 1, out_rows)
        staged.rewind(saved)


def _build_resolved_path(segs, goal, row, staged, record_key, plan):
    """Build a fully resolved dotted path from segments, substituting variables."""
    parts = []
    for si in range(len(segs)):
        seg = segs[si]
        var_col = goal.segment_var_cols[si]

        if var_col != -1:
            # Variable segment: use bound value
            bound = bound_value(row, staged, var_col)
            if bound is not None:
                part = _term_to_path_segment(bound)
                if part is None:
                    return None
                parts.append(part)
            else:
                return None  # unbound variable in path
        elif si == plan.record_segment_index and record_key is not None:
            parts.append(record_key)
        else:
            parts.append(seg)
    return ".".join(parts)


def _build_partial_path(segs, goal, row, staged, record_key, plan, up_to_seg_index):
    """Build a path up to (but not including) the given segment index."""
    parts = []
    for si in range(up_to_seg_index):
        seg = segs[si]
        var_col = goal.segment_var_cols[si]

        if var_col != -1:
            bound = bound_value(row, staged, var_col)
            if bound is not None:
                part = _term_to_path_segment(bound)
                if part is None:
                    return None
                parts.append(part)
            else:
                return None
        elif si == plan.record_segment_index and record_key is not None:
            parts.append(record_key)
        else:
            parts.append(seg)
    return ".".join(parts)


def _term_to_path_segment(term):
    """Convert a bound term to a path segment string."""
    if term.term_type == TermType.Number:
        int_val = int(term.number_value)
        if float(int_val) == term.number_value:
            return str(int_val)
        return str(term.number_value)
    if term.term_type == TermType.Atom:
        return term.atom_str
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        int_val = int(term.vdr_value.to_float())
        return str(int_val)
    return None


def _key_to_term(key):
    """Convert a mount child key string to a Term.
    Integer keys become Number terms. String keys become Atom terms."""
    try:
        int_val = int(key)
        return Term.init_number(float(int_val))
    except ValueError:
        return Term.init_atom(key)


# --- Builtin pass ---

def pass_builtin(state, goal, in_rows):
    """Evaluate builtin operations. Returns list of output rows."""
    col_count = state.columns.count()
    out_rows = []
    op = goal.builtin_op

    for row in in_rows:
        if op == BuiltinOp.eq or op == BuiltinOp.neq:
            left = arg_value(row, goal, 0)
            right = arg_value(row, goal, 1)
            if left is None or right is None:
                continue
            equal = term_test_equals(left, right)
            keep = equal if op == BuiltinOp.eq else not equal
            if keep:
                out_rows.append(copy_row(col_count, row))

        elif op in (BuiltinOp.lt, BuiltinOp.lte, BuiltinOp.gt, BuiltinOp.gte):
            left = arg_value(row, goal, 0)
            right = arg_value(row, goal, 1)
            if left is None or right is None:
                continue
            op_name = {BuiltinOp.lt: "lt", BuiltinOp.lte: "lte",
                       BuiltinOp.gt: "gt", BuiltinOp.gte: "gte"}[op]
            result = vdr_builtins.vdr_comparison(op_name, left, right)
            if result is not None and result:
                out_rows.append(copy_row(col_count, row))

        elif op in (BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul,
                     BuiltinOp.div, BuiltinOp.mod):
            left = arg_value(row, goal, 0)
            right = arg_value(row, goal, 1)
            if left is None or right is None:
                continue
            op_name = {BuiltinOp.add: "add", BuiltinOp.sub: "sub",
                       BuiltinOp.mul: "mul", BuiltinOp.div: "div",
                       BuiltinOp.mod: "mod"}[op]
            computed = vdr_builtins.vdr_arithmetic(op_name, left, right)
            if computed is None:
                continue  # div by zero or type error
            staged = Staged()
            staged.stage(goal.arg_cols[2], computed)
            out_rows.append(new_row_from(col_count, row, staged))

        elif op == BuiltinOp.op_set:
            source = arg_value(row, goal, 1)
            if source is None:
                continue
            if goal.arg_cols[0] == -1:
                # Both sides literal: equality test
                if term_test_equals(goal.args[0], source):
                    out_rows.append(copy_row(col_count, row))
                continue
            existing = bound_value(row, None, goal.arg_cols[0])
            if existing is not None:
                if not term_test_equals(existing, source):
                    continue
                out_rows.append(copy_row(col_count, row))
                continue
            staged = Staged()
            staged.stage(goal.arg_cols[0], source)
            out_rows.append(new_row_from(col_count, row, staged))

        elif op == BuiltinOp.vdr_construct:
            _pass_vdr_construct(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_decompose:
            _pass_vdr_decompose(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_rebase:
            _pass_vdr_rebase(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_normalize:
            _pass_vdr_normalize(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_to_float:
            _pass_vdr_to_float(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_is_closed:
            _pass_vdr_is_closed(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_sqrt:
            _pass_vdr_unary_fn(row, goal, col_count, out_rows, "sqrt")

        elif op == BuiltinOp.vdr_pow:
            _pass_vdr_binary_fn(row, goal, col_count, out_rows, "pow")

        elif op in (BuiltinOp.vdr_gcd, BuiltinOp.vdr_lcm, BuiltinOp.vdr_mod):
            fn_name = {BuiltinOp.vdr_gcd: "gcd", BuiltinOp.vdr_lcm: "lcm",
                       BuiltinOp.vdr_mod: "vdr_mod"}[op]
            _pass_vdr_binary_fn(row, goal, col_count, out_rows, fn_name)

        elif op in (BuiltinOp.vdr_sin, BuiltinOp.vdr_cos, BuiltinOp.vdr_ln,
                     BuiltinOp.vdr_exp, BuiltinOp.vdr_arctan):
            fn_name = {BuiltinOp.vdr_sin: "sin", BuiltinOp.vdr_cos: "cos",
                       BuiltinOp.vdr_ln: "ln", BuiltinOp.vdr_exp: "exp",
                       BuiltinOp.vdr_arctan: "arctan"}[op]
            _pass_vdr_unary_fn(row, goal, col_count, out_rows, fn_name)

        elif op == BuiltinOp.vdr_pi_machin:
            _pass_vdr_pi_machin(row, goal, col_count, out_rows)

        elif op in (BuiltinOp.vdr_elliptic_k, BuiltinOp.vdr_elliptic_e):
            fn_name = "elliptic_k" if op == BuiltinOp.vdr_elliptic_k else "elliptic_e"
            _pass_vdr_unary_fn(row, goal, col_count, out_rows, fn_name)

        elif op == BuiltinOp.vdr_zeta:
            _pass_vdr_unary_fn(row, goal, col_count, out_rows, "zeta")

        elif op == BuiltinOp.vdr_vec_dot:
            _pass_vdr_vec_dot(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_vec_norm_sq:
            _pass_vdr_vec_norm_sq(row, goal, col_count, out_rows)

        elif op == BuiltinOp.vdr_mat_mul:
            _pass_vdr_mat_binary(row, goal, col_count, out_rows, "matmul")

        elif op == BuiltinOp.vdr_mat_det:
            _pass_vdr_mat_unary(row, goal, col_count, out_rows, "det")

        elif op == BuiltinOp.vdr_mat_inv:
            _pass_vdr_mat_unary(row, goal, col_count, out_rows, "inv")

        elif op == BuiltinOp.vdr_mat_solve:
            _pass_vdr_mat_binary(row, goal, col_count, out_rows, "solve")

        elif op == BuiltinOp.vdr_mat_trace:
            _pass_vdr_mat_unary(row, goal, col_count, out_rows, "trace")

        elif op == BuiltinOp.vdr_within_tolerance:
            _pass_vdr_within_tolerance(row, goal, col_count, out_rows)

    return out_rows


# --- VDR builtin helpers ---

def _pass_vdr_construct(row, goal, col_count, out_rows):
    v_term = arg_value(row, goal, 0)
    d_term = arg_value(row, goal, 1)
    r_term = arg_value(row, goal, 2)
    if v_term is None or d_term is None or r_term is None:
        return
    v_val = int(vdr_builtins.numeric_value(v_term) or 0)
    d_val = int(vdr_builtins.numeric_value(d_term) or 1)
    r_val = int(vdr_builtins.numeric_value(r_term) or 0)
    if d_val == 0:
        return
    result = Term.init_vdr(v_val, d_val, r_val)
    staged = Staged()
    staged.stage(goal.arg_cols[3], result)
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_decompose(row, goal, col_count, out_rows):
    in_term = arg_value(row, goal, 0)
    if in_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    if vdr_obj is None:
        return
    staged = Staged()
    staged.stage(goal.arg_cols[1], Term.init_number(float(vdr_obj.v)))
    staged.stage(goal.arg_cols[2], Term.init_number(float(vdr_obj.d)))
    r_val = 0
    if hasattr(vdr_obj, 'r') and vdr_obj.r is not None:
        if hasattr(vdr_obj.r, 'base'):
            r_val = vdr_obj.r.base
        elif isinstance(vdr_obj.r, int):
            r_val = vdr_obj.r
    staged.stage(goal.arg_cols[3], Term.init_number(float(r_val)))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_rebase(row, goal, col_count, out_rows):
    in_term = arg_value(row, goal, 0)
    if in_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    if vdr_obj is None:
        return
    # For rebase, arg 0 is input VDR, arg 1 is new denominator (output)
    # Actually: vdr_rebase(In, NewD, Out) — 3 args
    if len(goal.args) == 3:
        new_d_term = arg_value(row, goal, 1)
        if new_d_term is None:
            return
        new_d = int(vdr_builtins.numeric_value(new_d_term) or 1)
        result = vdr_obj.rebase(new_d)
        staged = Staged()
        staged.stage(goal.arg_cols[2], Term.init_vdr_from_obj(result))
        out_rows.append(new_row_from(col_count, row, staged))
    else:
        # 2-arg form: vdr_rebase(In, Out)
        result = vdr_obj.normalize()
        staged = Staged()
        staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
        out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_normalize(row, goal, col_count, out_rows):
    in_term = arg_value(row, goal, 0)
    if in_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    if vdr_obj is None:
        return
    result = vdr_obj.normalize()
    staged = Staged()
    staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_to_float(row, goal, col_count, out_rows):
    in_term = arg_value(row, goal, 0)
    if in_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    if vdr_obj is None:
        return
    staged = Staged()
    staged.stage(goal.arg_cols[1], Term.init_number(vdr_obj.to_float()))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_is_closed(row, goal, col_count, out_rows):
    in_term = arg_value(row, goal, 0)
    if in_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    if vdr_obj is None:
        return
    if vdr_obj.is_closed:
        out_rows.append(copy_row(col_count, row))


def _pass_vdr_unary_fn(row, goal, col_count, out_rows, fn_name):
    """Handle VDR unary functions: vdr_sqrt, vdr_sin, vdr_cos, etc.
    Arg pattern: (In, Depth_or_Terms, Out)."""
    in_term = arg_value(row, goal, 0)
    depth_term = arg_value(row, goal, 1)
    if in_term is None or depth_term is None:
        return
    vdr_obj = vdr_builtins.promote_to_vdr(in_term)
    depth = int(vdr_builtins.numeric_value(depth_term) or 10)
    if vdr_obj is None:
        return

    result = None
    try:
        if fn_name == "sqrt":
            from vdr.math.transcendental import sqrt_newton
            result = sqrt_newton(vdr_obj, depth=depth)
        elif fn_name == "sin":
            from vdr.math.transcendental import sin_series
            result = sin_series(vdr_obj, depth=depth)
        elif fn_name == "cos":
            from vdr.math.transcendental import cos_series
            result = cos_series(vdr_obj, depth=depth)
        elif fn_name == "ln":
            from vdr.math.transcendental import ln_series
            result = ln_series(vdr_obj, depth=depth)
        elif fn_name == "exp":
            from vdr.math.transcendental import exp_series
            result = exp_series(vdr_obj, depth=depth)
        elif fn_name == "arctan":
            from vdr.math.transcendental import arctan_series
            result = arctan_series(vdr_obj, depth=depth)
        elif fn_name == "elliptic_k":
            from vdr.math.transcendental import elliptic_k
            result = elliptic_k(vdr_obj, terms=depth)
        elif fn_name == "elliptic_e":
            from vdr.math.transcendental import elliptic_e
            result = elliptic_e(vdr_obj, terms=depth)
        elif fn_name == "zeta":
            from vdr.math.transcendental import borwein_zeta
            s_val = int(vdr_obj.to_float())
            result = borwein_zeta(s_val, n=depth)
    except Exception as e:
        sys.stderr.write("SILOG: vdr_%s failed: %s\n" % (fn_name, e))
        return

    if result is None:
        return
    staged = Staged()
    staged.stage(goal.arg_cols[2], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_binary_fn(row, goal, col_count, out_rows, fn_name):
    """Handle VDR binary functions: vdr_pow, vdr_gcd, vdr_lcm, vdr_mod.
    Arg pattern: (A, B, Out)."""
    a_term = arg_value(row, goal, 0)
    b_term = arg_value(row, goal, 1)
    if a_term is None or b_term is None:
        return
    a_vdr = vdr_builtins.promote_to_vdr(a_term)
    if a_vdr is None:
        return

    result = None
    try:
        if fn_name == "pow":
            from vdr.math.number_theory import vdr_pow
            exp = int(vdr_builtins.numeric_value(b_term) or 0)
            result = vdr_pow(a_vdr, exp)
        elif fn_name == "gcd":
            from vdr.math.number_theory import vdr_gcd
            b_vdr = vdr_builtins.promote_to_vdr(b_term)
            if b_vdr is None:
                return
            result = vdr_gcd(a_vdr, b_vdr)
        elif fn_name == "lcm":
            from vdr.math.number_theory import vdr_lcm
            b_vdr = vdr_builtins.promote_to_vdr(b_term)
            if b_vdr is None:
                return
            result = vdr_lcm(a_vdr, b_vdr)
        elif fn_name == "vdr_mod":
            from vdr.math.number_theory import vdr_mod
            b_val = int(vdr_builtins.numeric_value(b_term) or 1)
            if b_val == 0:
                return
            result = vdr_mod(a_vdr, b_val)
    except Exception as e:
        sys.stderr.write("SILOG: vdr_%s failed: %s\n" % (fn_name, e))
        return

    if result is None:
        return
    staged = Staged()
    staged.stage(goal.arg_cols[2], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_pi_machin(row, goal, col_count, out_rows):
    terms_term = arg_value(row, goal, 0)
    if terms_term is None:
        return
    terms = int(vdr_builtins.numeric_value(terms_term) or 160)
    try:
        from vdr.math.transcendental import pi_machin
        result = pi_machin(terms=terms)
    except Exception as e:
        sys.stderr.write("SILOG: vdr_pi_machin failed: %s\n" % e)
        return
    staged = Staged()
    staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_vec_dot(row, goal, col_count, out_rows):
    a_term = arg_value(row, goal, 0)
    b_term = arg_value(row, goal, 1)
    if a_term is None or b_term is None:
        return
    if a_term.term_type != TermType.VdrVec or b_term.term_type != TermType.VdrVec:
        return
    result = a_term.vdr_vec_value.dot(b_term.vdr_vec_value)
    staged = Staged()
    staged.stage(goal.arg_cols[2], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_vec_norm_sq(row, goal, col_count, out_rows):
    a_term = arg_value(row, goal, 0)
    if a_term is None or a_term.term_type != TermType.VdrVec:
        return
    result = a_term.vdr_vec_value.norm_sq()
    staged = Staged()
    staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
    out_rows.append(new_row_from(col_count, row, staged))


def _pass_vdr_mat_unary(row, goal, col_count, out_rows, method):
    a_term = arg_value(row, goal, 0)
    if a_term is None or a_term.term_type != TermType.VdrMat:
        return
    mat = a_term.vdr_mat_value
    try:
        if method == "det":
            result = mat.det()
            staged = Staged()
            staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
            out_rows.append(new_row_from(col_count, row, staged))
        elif method == "inv":
            result = mat.inv()
            staged = Staged()
            staged.stage(goal.arg_cols[1], Term.init_vdr_mat(result))
            out_rows.append(new_row_from(col_count, row, staged))
        elif method == "trace":
            result = mat.trace()
            staged = Staged()
            staged.stage(goal.arg_cols[1], Term.init_vdr_from_obj(result))
            out_rows.append(new_row_from(col_count, row, staged))
    except Exception as e:
        sys.stderr.write("SILOG: vdr_mat_%s failed: %s\n" % (method, e))


def _pass_vdr_mat_binary(row, goal, col_count, out_rows, method):
    a_term = arg_value(row, goal, 0)
    b_term = arg_value(row, goal, 1)
    if a_term is None or b_term is None:
        return
    if a_term.term_type != TermType.VdrMat:
        return
    mat = a_term.vdr_mat_value
    try:
        if method == "matmul":
            if b_term.term_type != TermType.VdrMat:
                return
            result = mat.matmul(b_term.vdr_mat_value)
            staged = Staged()
            staged.stage(goal.arg_cols[2], Term.init_vdr_mat(result))
            out_rows.append(new_row_from(col_count, row, staged))
        elif method == "solve":
            if b_term.term_type != TermType.VdrVec:
                return
            result = mat.solve(b_term.vdr_vec_value)
            staged = Staged()
            staged.stage(goal.arg_cols[2], Term.init_vdr_vec(result))
            out_rows.append(new_row_from(col_count, row, staged))
    except Exception as e:
        sys.stderr.write("SILOG: vdr_mat_%s failed: %s\n" % (method, e))


def _pass_vdr_within_tolerance(row, goal, col_count, out_rows):
    predicted = arg_value(row, goal, 0)
    measured = arg_value(row, goal, 1)
    tolerance = arg_value(row, goal, 2)
    if predicted is None or measured is None or tolerance is None:
        return
    p_vdr = vdr_builtins.promote_to_vdr(predicted)
    m_vdr = vdr_builtins.promote_to_vdr(measured)
    t_vdr = vdr_builtins.promote_to_vdr(tolerance)
    if p_vdr is None or m_vdr is None or t_vdr is None:
        return
    diff = p_vdr - m_vdr
    if diff < type(diff)(0):
        diff = -diff
    if diff <= t_vdr:
        out_rows.append(copy_row(col_count, row))


# --- Relation pass ---

def find_relation(relations, name):
    """Find a relation by name. Returns Relation or None."""
    for rel in relations:
        if rel.name == name:
            return rel
    return None


def get_or_create_relation(relations, name, arity):
    """Find or create a relation. Returns the Relation."""
    existing = find_relation(relations, name)
    if existing is not None:
        return existing
    rel = Relation(name, arity)
    relations.append(rel)
    return rel


def relation_append(relation, projected):
    """Append a row to a relation with dedup. Returns True if new."""
    h = row_hash(projected)
    if h in relation.dedup:
        return False
    relation.dedup.add(h)
    relation.rows.append(projected)
    return True


def pass_relation(state, goal, in_rows):
    """Join against accumulated relation rows. Returns list of output rows."""
    col_count = state.columns.count()
    out_rows = []

    rel = find_relation(state.relations, goal.relation_name)
    if rel is None:
        return out_rows  # absence

    start_index = rel.window_lo if state.restricted else 0

    for row in in_rows:
        ri = start_index
        while ri < len(rel.rows):
            rel_row = rel.rows[ri]
            ri += 1
            _match_relation_row(state, goal, row, rel_row, col_count, out_rows)

    return out_rows


def _match_relation_row(state, goal, row, rel_row, col_count, out_rows):
    """Try to match one relation row against goal args. Emit on success."""
    if len(rel_row.cols) != len(goal.args):
        return

    staged = Staged()
    for ai in range(len(goal.args)):
        rel_value = rel_row.cols[ai]
        arg = goal.args[ai]

        if arg.term_type == TermType.Variable:
            existing = bound_value(row, staged, goal.arg_cols[ai])
            if existing is not None:
                if not term_test_equals(existing, rel_value):
                    return
            else:
                staged.stage(goal.arg_cols[ai], rel_value)
        else:
            if not term_test_equals(arg, rel_value):
                return

    out_rows.append(new_row_from(col_count, row, staged))


# --- Negation pass ---

def pass_negation(state, goal, in_rows):
    """Keep rows that have no match in the named relation.
    Returns list of output rows."""
    col_count = state.columns.count()
    out_rows = []

    rel = find_relation(state.relations, goal.relation_name)

    for row in in_rows:
        any_match = False
        if rel is not None:
            for rel_row in rel.rows:
                if len(rel_row.cols) != len(goal.args):
                    continue
                all_equal = True
                for ai in range(len(goal.args)):
                    arg = goal.args[ai]
                    if arg.term_type == TermType.Variable:
                        ground = bound_value(row, None, goal.arg_cols[ai])
                    else:
                        ground = arg
                    if ground is None:
                        all_equal = False
                        break
                    if not term_test_equals(ground, rel_row.cols[ai]):
                        all_equal = False
                        break
                if all_equal:
                    any_match = True
                    break
        if not any_match:
            out_rows.append(copy_row(col_count, row))

    return out_rows


# --- Aggregate pass ---

def pass_aggregate(state, goal, in_rows):
    """Count/sum/min/max over a named relation.
    Returns list of output rows."""
    col_count = state.columns.count()
    out_rows = []
    op = goal.builtin_op
    out_arg_index = len(goal.args) - 1

    rel = find_relation(state.relations, goal.args[0].atom_str) if goal.args[0].term_type == TermType.Atom else None

    for row in in_rows:
        matched_count = 0
        fold_sum = 0.0
        fold_min = 0.0
        fold_max = 0.0
        fold_seen = False

        # VDR-aware accumulators
        vdr_sum = None
        vdr_min = None
        vdr_max = None
        use_vdr = False

        if rel is not None:
            for rel_row in rel.rows:
                # Filter by middle args
                match = True
                for fi in range(1, out_arg_index):
                    if fi >= len(goal.args):
                        break
                    rel_col = fi - 1
                    if rel_col >= len(rel_row.cols):
                        match = False
                        break
                    arg = goal.args[fi]
                    if arg.term_type == TermType.Variable:
                        ground = bound_value(row, None, goal.arg_cols[fi])
                    else:
                        ground = arg
                    if ground is None:
                        continue  # wildcard
                    if not term_test_equals(ground, rel_row.cols[rel_col]):
                        match = False
                        break
                if not match:
                    continue

                matched_count += 1

                if op != BuiltinOp.count and len(rel_row.cols) > 0:
                    last_val = rel_row.cols[len(rel_row.cols) - 1]
                    if last_val.term_type == TermType.Vdr:
                        use_vdr = True
                        vdr_obj = last_val.vdr_value
                        if vdr_obj is not None:
                            if vdr_sum is None:
                                try:
                                    from vdr import VDR
                                    vdr_sum = VDR(0)
                                except ImportError:
                                    pass
                            if vdr_sum is not None:
                                vdr_sum = vdr_sum + vdr_obj
                            if vdr_min is None or vdr_obj < vdr_min:
                                vdr_min = vdr_obj
                            if vdr_max is None or vdr_obj > vdr_max:
                                vdr_max = vdr_obj
                            fold_seen = True
                    elif last_val.term_type == TermType.Number:
                        fold_sum += last_val.number_value
                        if not fold_seen or last_val.number_value < fold_min:
                            fold_min = last_val.number_value
                        if not fold_seen or last_val.number_value > fold_max:
                            fold_max = last_val.number_value
                        fold_seen = True

        # Build output
        output_term = None
        emit = True

        if op == BuiltinOp.count:
            output_term = Term.init_number(float(matched_count))
        elif op == BuiltinOp.op_sum:
            if use_vdr and vdr_sum is not None:
                output_term = Term.init_vdr_from_obj(vdr_sum)
            else:
                output_term = Term.init_number(fold_sum)
        elif op == BuiltinOp.op_min:
            if not fold_seen:
                emit = False
            elif use_vdr and vdr_min is not None:
                output_term = Term.init_vdr_from_obj(vdr_min)
            else:
                output_term = Term.init_number(fold_min)
        elif op == BuiltinOp.op_max:
            if not fold_seen:
                emit = False
            elif use_vdr and vdr_max is not None:
                output_term = Term.init_vdr_from_obj(vdr_max)
            else:
                output_term = Term.init_number(fold_max)

        if not emit or output_term is None:
            continue

        staged = Staged()
        staged.stage(goal.arg_cols[out_arg_index], output_term)
        out_rows.append(new_row_from(col_count, row, staged))

    return out_rows


# --- Main evaluation ---

def eval_statement(state, start_rows=None):
    """The waterfall: run each goal pass in order.
    Returns list of Row."""
    col_count = state.columns.count()

    if start_rows is not None and len(start_rows) > 0:
        current = [copy_row(col_count, r) for r in start_rows]
    else:
        current = [new_row_from(col_count, None, None)]

    for goal in state.statement.goals:
        if goal.goal_class == GoalClass.ZeroRows:
            current = []
        elif goal.goal_class == GoalClass.Pattern:
            current = pass_pattern(state, goal, current)
        elif goal.goal_class == GoalClass.BuiltinFunction:
            current = pass_builtin(state, goal, current)
        elif goal.goal_class == GoalClass.Relation:
            if state.fn_registry is not None:
                from prologify.plf.importer import FunctionRegistry
                rf = state.fn_registry.lookup(goal.relation_name)
                if rf is not None:
                    from prologify.plf.engine_ext import pass_registered
                    current = pass_registered(state, goal, current, state.fn_registry)
                    if len(current) == 0:
                        break
                    continue
            current = pass_relation(state, goal, current)
        elif goal.goal_class == GoalClass.Negation:
            current = pass_negation(state, goal, current)
        elif goal.goal_class == GoalClass.Aggregate:
            current = pass_aggregate(state, goal, current)

        if len(current) == 0:
            break

    return current
