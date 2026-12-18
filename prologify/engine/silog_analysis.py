# engine/silog_analysis.py
# Analysis phase: runs once per statement before evaluation.
# Classifies goals, builds pattern plans, assigns columns, orders goals.
# No evaluation happens here. Pure structural analysis.

import sys
from prologify.core.enums import TermType, GoalClass, BuiltinOp, LeafKind
from prologify.core.types import Term, Fact, Rule, PatternTemplate, PathNotFound
from prologify.engine.path_resolve import is_variable_segment

MAX_VARS = 256
MAX_GOALS = 256

class ColumnMap:
    """Maps variable names to column indices.
    Each variable gets one column. First assignment wins."""

    def __init__(self):
        self.names = []
        self.first_pattern = []

    def index_of(self, name):
        """Returns column index for a name, or None."""
        for i in range(len(self.names)):
            if self.names[i] == name:
                return i
        return None

    def assign(self, name, pattern_index=-1):
        """Assign a column for a variable name. Returns the column index.
        Creates a new column if the name is not yet known."""
        existing = self.index_of(name)
        if existing is not None:
            return existing
        idx = len(self.names)
        self.names.append(name)
        self.first_pattern.append(pattern_index)
        return idx

    def count(self):
        return len(self.names)


class TailStep:
    """One step in a pattern path walk below the record level.
    kind is 'key' (dict key lookup) or 'index' (list index lookup)."""

    def __init__(self):
        self.kind = "key"
        self.segment_text = ""
        self.var_col = -1
        self.literal_value = ""
        self.seg_index = 0


class PatternPlan:
    """Resolved plan for a pattern goal.
    Built during analysis by walking the mount structure."""

    def __init__(self):
        self.mount_name = ""
        self.record_segment_index = -1
        self.record_var_col = -1
        self.record_literal = ""
        self.tail_steps = []
        self.leaf_kind = LeafKind.str_val
        self.enumerable_keys = None


class AnalyzedGoal:
    """One analyzed goal. Produced by analyze_goal."""

    def __init__(self):
        self.goal_class = GoalClass.ZeroRows
        self.predicate = ""
        self.segments = []
        self.segment_var_cols = []
        self.leaf_arg = None
        self.leaf_col = -1
        self.builtin_op = None
        self.relation_name = ""
        self.args = []
        self.arg_cols = []
        self.authored_index = 0
        self.plan = None


class AnalyzedStatement:
    """One analyzed statement. Produced by analyze_statement."""

    def __init__(self):
        self.goals = []
        self.head_args = []
        self.head_arg_cols = []
        self.relation_name = ""
        self.layer = 0
        self.source = ""
        self.uses_prior = False
        self.self_invalid = False
        self.relation_goal_count = 0


# Builtin name to BuiltinOp mapping

_BUILTIN_MAP = {
    "==": BuiltinOp.eq,
    "!=": BuiltinOp.neq,
    "lt": BuiltinOp.lt,
    "lte": BuiltinOp.lte,
    "gt": BuiltinOp.gt,
    "gte": BuiltinOp.gte,
    "add": BuiltinOp.add,
    "sub": BuiltinOp.sub,
    "mul": BuiltinOp.mul,
    "div": BuiltinOp.div,
    "mod": BuiltinOp.mod,
    "set": BuiltinOp.op_set,
    "eq": BuiltinOp.eq,
    "neq": BuiltinOp.neq,
    "count": BuiltinOp.count,
    "sum": BuiltinOp.op_sum,
    "min": BuiltinOp.op_min,
    "max": BuiltinOp.op_max,
    "vdr_construct": BuiltinOp.vdr_construct,
    "vdr_decompose": BuiltinOp.vdr_decompose,
    "vdr_rebase": BuiltinOp.vdr_rebase,
    "vdr_normalize": BuiltinOp.vdr_normalize,
    "vdr_to_float": BuiltinOp.vdr_to_float,
    "vdr_is_closed": BuiltinOp.vdr_is_closed,
    "vdr_sqrt": BuiltinOp.vdr_sqrt,
    "vdr_pow": BuiltinOp.vdr_pow,
    "vdr_gcd": BuiltinOp.vdr_gcd,
    "vdr_lcm": BuiltinOp.vdr_lcm,
    "vdr_mod": BuiltinOp.vdr_mod,
    "vdr_sin": BuiltinOp.vdr_sin,
    "vdr_cos": BuiltinOp.vdr_cos,
    "vdr_ln": BuiltinOp.vdr_ln,
    "vdr_exp": BuiltinOp.vdr_exp,
    "vdr_arctan": BuiltinOp.vdr_arctan,
    "vdr_pi_machin": BuiltinOp.vdr_pi_machin,
    "vdr_elliptic_k": BuiltinOp.vdr_elliptic_k,
    "vdr_elliptic_e": BuiltinOp.vdr_elliptic_e,
    "vdr_zeta": BuiltinOp.vdr_zeta,
    "vdr_vec_dot": BuiltinOp.vdr_vec_dot,
    "vdr_vec_norm_sq": BuiltinOp.vdr_vec_norm_sq,
    "vdr_mat_mul": BuiltinOp.vdr_mat_mul,
    "vdr_mat_det": BuiltinOp.vdr_mat_det,
    "vdr_mat_inv": BuiltinOp.vdr_mat_inv,
    "vdr_mat_solve": BuiltinOp.vdr_mat_solve,
    "vdr_mat_trace": BuiltinOp.vdr_mat_trace,
    "vdr_within_tolerance": BuiltinOp.vdr_within_tolerance,
}

_AGGREGATE_OPS = set([BuiltinOp.count, BuiltinOp.op_sum, BuiltinOp.op_min, BuiltinOp.op_max])


def builtin_from_name(name):
    """Returns BuiltinOp or None. Strips leading '@' if present."""
    effective = name
    if len(effective) > 0 and effective[0] == "@":
        effective = effective[1:]
    return _BUILTIN_MAP.get(effective, None)


def is_aggregate(op):
    """Returns True for count/sum/min/max."""
    return op in _AGGREGATE_OPS


def _report(source, message):
    """Print an analysis error to stderr."""
    sys.stderr.write("SILOG: %s: %s\n" % (source, message))


# --- Leaf kind detection ---

def _detect_leaf_kind(value):
    """Determine the LeafKind for a resolved value."""
    if isinstance(value, bool):
        return LeafKind.bool_val
    if isinstance(value, int):
        return LeafKind.int_val
    if isinstance(value, float):
        return LeafKind.float_val
    if isinstance(value, str):
        return LeafKind.str_val
    if isinstance(value, list):
        return LeafKind.list_val
    if isinstance(value, dict):
        # Check if this is a VDR dict
        if "v" in value and "d" in value:
            return LeafKind.vdr_val
        return LeafKind.dict_val
    return LeafKind.str_val


# --- Pattern plan building ---

def build_pattern_plan(columns, goal, registry, pattern_index, source):
    """Resolve a dotted path against the mount registry.
    Populates goal.plan with the resolution plan.
    Sets goal.goal_class to ZeroRows on failure."""
    segs = goal.segments

    if len(segs) < 2:
        _report(source, "pattern too short (need mount.path minimum): %s" % goal.predicate)
        goal.goal_class = GoalClass.ZeroRows
        return

    mount_name = segs[0]
    if mount_name not in registry.mounts:
        _report(source, "mount not found (zero rows): %s" % mount_name)
        goal.goal_class = GoalClass.ZeroRows
        return

    mount = registry.mounts[mount_name]

    plan = PatternPlan()
    plan.mount_name = mount_name

    # Walk segments to find variable and literal positions.
    # The first variable segment is the enumeration point (record position).
    # Subsequent segments are tail steps.

    record_seg_found = False
    tail_start = -1

    # First pass: find the first variable segment — that is the enumeration point.
    # All literal segments before it are part of the fixed prefix.
    # All segments after it (variable or literal) are tail steps.
    # A segment that starts uppercase but matches an actual child key in the mount
    # is a literal, not a variable. Probe the mount to distinguish.
    is_var_seg = [False] * len(segs)
    for seg_i in range(1, len(segs)):
        seg = segs[seg_i]
        if not is_variable_segment(seg):
            continue
        # Probe: does this segment name exist as a child key at its parent position?
        parent_parts = []
        for pi in range(0, seg_i):
            parent_parts.append(segs[pi])
        parent_path = ".".join(parent_parts)
        children = registry.list_children(parent_path)
        if seg in children:
            # This uppercase segment is an actual key in the data: treat as literal
            is_var_seg[seg_i] = False
        else:
            is_var_seg[seg_i] = True

    first_var_seg = -1
    for seg_i in range(1, len(segs)):
        if is_var_seg[seg_i]:
            first_var_seg = seg_i
            break

    for seg_i in range(1, len(segs)):
        seg = segs[seg_i]
        is_last = (seg_i == len(segs) - 1)

        if is_var_seg[seg_i]:
            col = columns.assign(seg, pattern_index)
            goal.segment_var_cols[seg_i] = col

            if seg_i == first_var_seg and not record_seg_found:
                # This is the record-level variable (enumeration point)
                plan.record_segment_index = seg_i
                plan.record_var_col = col

                # Get enumerable keys by listing children at the parent path
                parent_segs = segs[1:seg_i]
                parent_path = ".".join([mount_name] + list(parent_segs))
                keys = registry.list_children(parent_path)
                plan.enumerable_keys = keys

                record_seg_found = True
                tail_start = seg_i + 1
            else:
                # Variable in the tail: enumeration point in a nested container
                step = TailStep()
                step.seg_index = seg_i
                step.var_col = col

                # Determine if this is a list index or dict key position
                # by probing the mount structure with a known key
                probe_path_parts = []
                for probe_i in range(1, seg_i):
                    if goal.segment_var_cols[probe_i] != -1:
                        # Use first enumerable key as probe
                        if plan.enumerable_keys and len(plan.enumerable_keys) > 0:
                            probe_path_parts.append(plan.enumerable_keys[0])
                        else:
                            probe_path_parts.append("0")
                    else:
                        probe_path_parts.append(segs[probe_i])

                probe_path = ".".join([mount_name] + probe_path_parts)
                probe_children = registry.list_children(probe_path)
                if probe_children and len(probe_children) > 0:
                    # Check if children look like integer indices
                    try:
                        int(probe_children[0])
                        step.kind = "index"
                    except ValueError:
                        step.kind = "key"

                plan.tail_steps.append(step)

        else:
            # Literal segment
            if not record_seg_found:
                # Literal before any variable (or no variables at all): part of the fixed prefix, skip.
                # The record position will be set after the loop for all-literal paths.
                pass
            else:
                # Literal in the tail
                step = TailStep()
                step.kind = "key"
                step.segment_text = seg
                step.literal_value = seg
                step.seg_index = seg_i
                plan.tail_steps.append(step)

    if not record_seg_found:
        # All-literal path: no variable segments.
        # Check if any segment is an integer — if so, treat it as the record id
        # so the pattern pass can do a targeted lookup.
        found_int_seg = -1
        for seg_i in range(1, len(segs)):
            try:
                int(segs[seg_i])
                found_int_seg = seg_i
                break
            except ValueError:
                pass

        if found_int_seg != -1:
            plan.record_segment_index = found_int_seg
            plan.record_literal = segs[found_int_seg]
            # Build tail steps for segments after the integer
            for seg_i in range(found_int_seg + 1, len(segs)):
                step = TailStep()
                step.kind = "key"
                step.segment_text = segs[seg_i]
                step.literal_value = segs[seg_i]
                step.seg_index = seg_i
                plan.tail_steps.append(step)
        else:
            # Purely dict-key path: resolve the full dotted path directly.
            plan.record_segment_index = -1
            plan.record_literal = ""
            plan.tail_steps = []

        record_seg_found = True

    # Determine leaf kind by probing the mount with a fully literal path
    probe_parts = []
    for seg_i in range(1, len(segs)):
        seg = segs[seg_i]
        if is_variable_segment(seg):
            # Use first available key as probe
            if plan.enumerable_keys and len(plan.enumerable_keys) > 0:
                probe_parts.append(plan.enumerable_keys[0])
            else:
                probe_parts.append("0")
        else:
            probe_parts.append(seg)

    probe_path = ".".join([mount_name] + probe_parts)
    probe_value = registry.resolve(probe_path)

    if isinstance(probe_value, PathNotFound):
        # Path does not resolve with probe keys — could still work at runtime
        # with different keys. Set a default leaf kind.
        plan.leaf_kind = LeafKind.str_val
    else:
        plan.leaf_kind = _detect_leaf_kind(probe_value)

    goal.plan = plan
    goal.goal_class = GoalClass.Pattern


# --- Arg analysis ---

def analyze_args(columns, goal, args):
    """Map variable args to column indices. Populate goal.args and goal.arg_cols."""
    args_copy = []
    cols = []
    for arg in args:
        if arg.term_type == TermType.Variable:
            col = columns.assign(arg.variable_name, -1)
            cols.append(col)
            args_copy.append(arg)
        else:
            cols.append(-1)
            args_copy.append(arg)
    goal.args = args_copy
    goal.arg_cols = cols


# --- Arity validation ---

def validate_builtin_arity(goal, source):
    """Check argument count for each BuiltinOp.
    Reports errors to stderr. Does not modify goal."""
    op = goal.builtin_op
    n = len(goal.args)

    if op in (BuiltinOp.eq, BuiltinOp.neq, BuiltinOp.lt, BuiltinOp.lte,
              BuiltinOp.gt, BuiltinOp.gte):
        if n != 2:
            _report(source, "builtin arity: %s needs 2 args, got %d" % (goal.predicate, n))

    elif op in (BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul, BuiltinOp.div, BuiltinOp.mod):
        if n != 3:
            _report(source, "builtin arity: %s needs 3 args, got %d" % (goal.predicate, n))
        elif goal.args[2].term_type != TermType.Variable:
            _report(source, "builtin output slot must be a variable: %s" % goal.predicate)

    elif op == BuiltinOp.op_set:
        if n != 2:
            _report(source, "builtin arity: set needs 2 args, got %d" % n)
        elif goal.args[0].term_type != TermType.Variable:
            _report(source, "set target must be a variable: %s" % goal.predicate)

    elif op in (BuiltinOp.count, BuiltinOp.op_sum, BuiltinOp.op_min, BuiltinOp.op_max):
        if n < 2:
            _report(source, "aggregate arity: %s needs (relation, ..., OutVar), got %d" % (goal.predicate, n))
        else:
            if goal.args[0].term_type != TermType.Atom:
                _report(source, "aggregate first arg must be a relation atom: %s" % goal.predicate)
            if goal.args[n - 1].term_type != TermType.Variable:
                _report(source, "aggregate output slot must be a variable: %s" % goal.predicate)

    elif op == BuiltinOp.vdr_construct:
        if n != 4:
            _report(source, "vdr_construct needs 4 args (V, D, R, Out), got %d" % n)
        elif goal.args[3].term_type != TermType.Variable:
            _report(source, "vdr_construct output must be a variable")

    elif op == BuiltinOp.vdr_decompose:
        if n != 4:
            _report(source, "vdr_decompose needs 4 args (In, V, D, R), got %d" % n)
        else:
            for i in range(1, 4):
                if goal.args[i].term_type != TermType.Variable:
                    _report(source, "vdr_decompose outputs must be variables")
                    break

    elif op in (BuiltinOp.vdr_rebase, BuiltinOp.vdr_normalize, BuiltinOp.vdr_to_float):
        if n != 2:
            _report(source, "%s needs 2 args (In, Out), got %d" % (goal.predicate, n))

    elif op == BuiltinOp.vdr_is_closed:
        if n != 1:
            _report(source, "vdr_is_closed needs 1 arg, got %d" % n)

    elif op in (BuiltinOp.vdr_sqrt, BuiltinOp.vdr_pow, BuiltinOp.vdr_gcd,
                BuiltinOp.vdr_lcm, BuiltinOp.vdr_mod):
        if n != 3:
            _report(source, "%s needs 3 args, got %d" % (goal.predicate, n))

    elif op in (BuiltinOp.vdr_sin, BuiltinOp.vdr_cos, BuiltinOp.vdr_ln,
                BuiltinOp.vdr_exp, BuiltinOp.vdr_arctan):
        if n != 3:
            _report(source, "%s needs 3 args (In, Depth, Out), got %d" % (goal.predicate, n))

    elif op in (BuiltinOp.vdr_elliptic_k, BuiltinOp.vdr_elliptic_e, BuiltinOp.vdr_zeta):
        if n != 3:
            _report(source, "%s needs 3 args (Param, Terms, Out), got %d" % (goal.predicate, n))

    elif op == BuiltinOp.vdr_pi_machin:
        if n != 2:
            _report(source, "vdr_pi_machin needs 2 args (Terms, Out), got %d" % n)

    elif op in (BuiltinOp.vdr_vec_dot, BuiltinOp.vdr_vec_norm_sq):
        if op == BuiltinOp.vdr_vec_dot:
            if n != 3:
                _report(source, "vdr_vec_dot needs 3 args (A, B, Out), got %d" % n)
        else:
            if n != 2:
                _report(source, "vdr_vec_norm_sq needs 2 args (A, Out), got %d" % n)

    elif op in (BuiltinOp.vdr_mat_mul, BuiltinOp.vdr_mat_solve):
        if n != 3:
            _report(source, "%s needs 3 args (A, B, Out), got %d" % (goal.predicate, n))

    elif op in (BuiltinOp.vdr_mat_det, BuiltinOp.vdr_mat_inv, BuiltinOp.vdr_mat_trace):
        if n != 2:
            _report(source, "%s needs 2 args (A, Out), got %d" % (goal.predicate, n))

    elif op == BuiltinOp.vdr_within_tolerance:
        if n != 3:
            _report(source, "vdr_within_tolerance needs 3 args, got %d" % n)


# --- Goal analysis ---

def analyze_goal(columns, fact, authored_index, registry, source, statement):
    """Analyze a single goal Fact. Returns an AnalyzedGoal."""
    goal = AnalyzedGoal()
    goal.authored_index = authored_index

    name = fact.predicate
    negated = False

    if len(name) > 0 and name[0] == "!":
        negated = True
        name = name[1:]

    goal.predicate = name

    contains_dot = "." in name

    if contains_dot:
        if negated:
            _report(source, "negation applies to relations only: !%s" % name)
            goal.goal_class = GoalClass.ZeroRows
            return goal

        # Pattern goal
        if len(fact.args) > 1:
            _report(source, "pattern arity > 1: %s" % name)

        segs = name.split(".")
        goal.segments = segs
        goal.segment_var_cols = [-1] * len(segs)

        pattern_index = -1  # Will be set by append_template

        # Determine the pattern index (count of templates so far)
        # This is passed in from the caller's template list length

        build_pattern_plan(columns, goal, registry, pattern_index, source)

        # Process leaf arg
        if len(fact.args) == 1:
            leaf = fact.args[0]
            if leaf.term_type == TermType.Variable:
                col = columns.assign(leaf.variable_name, pattern_index)
                goal.leaf_col = col
                goal.leaf_arg = leaf
            elif leaf.term_type == TermType.Atom:
                goal.leaf_arg = leaf
            else:
                goal.leaf_arg = leaf

        return goal

    # Check for builtin
    op = builtin_from_name(name)
    if op is not None:
        goal.builtin_op = op
        goal.goal_class = GoalClass.Aggregate if is_aggregate(op) else GoalClass.BuiltinFunction
        analyze_args(columns, goal, fact.args)
        validate_builtin_arity(goal, source)
        return goal

    # Relation or negation
    goal.goal_class = GoalClass.Negation if negated else GoalClass.Relation
    goal.relation_name = name
    if goal.goal_class == GoalClass.Relation:
        statement.relation_goal_count += 1
    analyze_args(columns, goal, fact.args)
    return goal


# --- Template building ---

def append_template(goal, templates_list):
    """Build a PatternTemplate from a pattern goal and append to the list."""
    if goal.goal_class != GoalClass.Pattern:
        return

    template = PatternTemplate()
    template.segments = list(goal.segments)
    template.hole_columns = list(goal.segment_var_cols)
    template.leaf_column = goal.leaf_col
    templates_list.append(template)


# --- Goal ordering ---

def _goal_binds_columns(goal, bound):
    """Mark columns that this goal binds as True in the bound array."""
    for col in goal.segment_var_cols:
        if col != -1 and col < len(bound):
            bound[col] = True

    if goal.leaf_col != -1 and goal.leaf_col < len(bound):
        bound[goal.leaf_col] = True

    if goal.goal_class == GoalClass.BuiltinFunction:
        op = goal.builtin_op
        if op == BuiltinOp.op_set:
            # set binds arg 0 (target)
            if len(goal.args) == 2 and len(goal.arg_cols) == 2:
                if goal.arg_cols[0] != -1 and goal.arg_cols[0] < len(bound):
                    bound[goal.arg_cols[0]] = True

        elif op in (BuiltinOp.vdr_construct, BuiltinOp.vdr_decompose,
                     BuiltinOp.vdr_rebase, BuiltinOp.vdr_normalize,
                     BuiltinOp.vdr_to_float, BuiltinOp.vdr_sqrt, BuiltinOp.vdr_pow,
                     BuiltinOp.vdr_gcd, BuiltinOp.vdr_lcm, BuiltinOp.vdr_mod,
                     BuiltinOp.vdr_sin, BuiltinOp.vdr_cos, BuiltinOp.vdr_ln,
                     BuiltinOp.vdr_exp, BuiltinOp.vdr_arctan, BuiltinOp.vdr_pi_machin,
                     BuiltinOp.vdr_elliptic_k, BuiltinOp.vdr_elliptic_e, BuiltinOp.vdr_zeta,
                     BuiltinOp.vdr_vec_dot, BuiltinOp.vdr_vec_norm_sq,
                     BuiltinOp.vdr_mat_mul, BuiltinOp.vdr_mat_det, BuiltinOp.vdr_mat_inv,
                     BuiltinOp.vdr_mat_solve, BuiltinOp.vdr_mat_trace):
            # Last arg is typically the output
            if len(goal.arg_cols) > 0:
                out_col = goal.arg_cols[-1]
                if out_col != -1 and out_col < len(bound):
                    bound[out_col] = True
            # vdr_decompose also binds args 1, 2
            if op == BuiltinOp.vdr_decompose:
                for i in range(1, min(4, len(goal.arg_cols))):
                    if goal.arg_cols[i] != -1 and goal.arg_cols[i] < len(bound):
                        bound[goal.arg_cols[i]] = True

        elif op in (BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul,
                     BuiltinOp.div, BuiltinOp.mod):
            # arg 2 is the output
            if len(goal.arg_cols) == 3:
                if goal.arg_cols[2] != -1 and goal.arg_cols[2] < len(bound):
                    bound[goal.arg_cols[2]] = True

    elif goal.goal_class == GoalClass.Aggregate:
        # Last arg is the output
        if len(goal.arg_cols) > 0:
            out_col = goal.arg_cols[-1]
            if out_col != -1 and out_col < len(bound):
                bound[out_col] = True

    elif goal.goal_class == GoalClass.Relation:
        # All args get bound
        for col in goal.arg_cols:
            if col != -1 and col < len(bound):
                bound[col] = True


def _goal_width(goal, bound):
    """Estimate the row multiplication factor for placing this goal.
    Returns int or None (None = unplaceable now)."""

    if goal.goal_class == GoalClass.ZeroRows:
        return 1

    if goal.goal_class == GoalClass.Pattern:
        width = 1
        plan = goal.plan
        if plan is not None:
            if plan.record_var_col != -1:
                col = plan.record_var_col
                if col < len(bound) and not bound[col]:
                    keys = plan.enumerable_keys
                    if keys is not None:
                        width = width * max(len(keys), 1)
                    else:
                        width = width * 8  # estimate

            for step in plan.tail_steps:
                if step.var_col != -1:
                    col = step.var_col
                    if col < len(bound) and not bound[col]:
                        width = width * 8  # estimate for nested enumeration

        if goal.leaf_col != -1 and goal.leaf_col < len(bound) and bound[goal.leaf_col]:
            if width == 1:
                return 1  # leaf bound, record bound: pure filter
        return width

    if goal.goal_class == GoalClass.BuiltinFunction:
        op = goal.builtin_op

        if op in (BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul,
                  BuiltinOp.div, BuiltinOp.mod):
            # Both inputs must be bound
            if len(goal.arg_cols) >= 2:
                if goal.arg_cols[0] != -1 and goal.arg_cols[0] < len(bound) and not bound[goal.arg_cols[0]]:
                    return None
                if goal.arg_cols[1] != -1 and goal.arg_cols[1] < len(bound) and not bound[goal.arg_cols[1]]:
                    return None
            return 1

        if op == BuiltinOp.op_set:
            # Source (arg 1) must be bound. Target does not block.
            if len(goal.arg_cols) >= 2:
                if goal.arg_cols[1] != -1 and goal.arg_cols[1] < len(bound) and not bound[goal.arg_cols[1]]:
                    return None
            return 1

        if op == BuiltinOp.vdr_is_closed:
            if len(goal.arg_cols) >= 1:
                if goal.arg_cols[0] != -1 and goal.arg_cols[0] < len(bound) and not bound[goal.arg_cols[0]]:
                    return None
            return 1

        if op in (BuiltinOp.vdr_construct,):
            # V, D, R must be bound. Out does not block.
            for i in range(min(3, len(goal.arg_cols))):
                if goal.arg_cols[i] != -1 and goal.arg_cols[i] < len(bound) and not bound[goal.arg_cols[i]]:
                    return None
            return 1

        if op == BuiltinOp.vdr_decompose:
            # Input must be bound
            if len(goal.arg_cols) >= 1:
                if goal.arg_cols[0] != -1 and goal.arg_cols[0] < len(bound) and not bound[goal.arg_cols[0]]:
                    return None
            return 1

        # General: all non-output args must be bound. Width 2 for resource-like ops.
        # For most VDR builtins: input args bound, output arg does not block.
        for i in range(len(goal.arg_cols)):
            # Skip the last arg (output) for ops that produce output
            if _op_has_output(op) and i == len(goal.arg_cols) - 1:
                continue
            if goal.arg_cols[i] != -1 and goal.arg_cols[i] < len(bound) and not bound[goal.arg_cols[i]]:
                return None
        return 1

    if goal.goal_class == GoalClass.Relation:
        # If all args are bound: width 1. Otherwise: estimated relation size.
        all_bound = True
        for col in goal.arg_cols:
            if col != -1 and col < len(bound) and not bound[col]:
                all_bound = False
                break
        return 1 if all_bound else 4

    if goal.goal_class == GoalClass.Negation:
        # All args must be bound
        for col in goal.arg_cols:
            if col != -1 and col < len(bound) and not bound[col]:
                return None
        return 1

    if goal.goal_class == GoalClass.Aggregate:
        # Middle args must be bound. Output (last arg) does not block.
        for i in range(1, len(goal.arg_cols) - 1):
            if goal.arg_cols[i] != -1 and goal.arg_cols[i] < len(bound) and not bound[goal.arg_cols[i]]:
                return None
        return 2

    return None


def _op_has_output(op):
    """Returns True if the builtin op produces an output in the last arg slot."""
    return op in (
        BuiltinOp.add, BuiltinOp.sub, BuiltinOp.mul, BuiltinOp.div, BuiltinOp.mod,
        BuiltinOp.vdr_construct, BuiltinOp.vdr_rebase, BuiltinOp.vdr_normalize,
        BuiltinOp.vdr_to_float, BuiltinOp.vdr_sqrt, BuiltinOp.vdr_pow,
        BuiltinOp.vdr_gcd, BuiltinOp.vdr_lcm, BuiltinOp.vdr_mod,
        BuiltinOp.vdr_sin, BuiltinOp.vdr_cos, BuiltinOp.vdr_ln,
        BuiltinOp.vdr_exp, BuiltinOp.vdr_arctan, BuiltinOp.vdr_pi_machin,
        BuiltinOp.vdr_elliptic_k, BuiltinOp.vdr_elliptic_e, BuiltinOp.vdr_zeta,
        BuiltinOp.vdr_vec_dot, BuiltinOp.vdr_vec_norm_sq,
        BuiltinOp.vdr_mat_mul, BuiltinOp.vdr_mat_det, BuiltinOp.vdr_mat_inv,
        BuiltinOp.vdr_mat_solve, BuiltinOp.vdr_mat_trace,
        BuiltinOp.count, BuiltinOp.op_sum, BuiltinOp.op_min, BuiltinOp.op_max,
    )


def order_goals(columns, statement):
    """Greedy reordering: repeatedly place the cheapest currently-placeable goal.
    Returns True on success, False if any goal is unplaceable."""
    goal_count = len(statement.goals)
    if goal_count <= 1:
        return True

    col_count = max(columns.count(), 1)
    bound = [False] * col_count

    # uses_prior: start with prior columns bound
    if statement.uses_prior:
        for i in range(col_count):
            bound[i] = True

    placed = [False] * goal_count
    ordered = []

    placed_count = 0
    while placed_count < goal_count:
        best_index = None
        best_width = None

        for gi in range(goal_count):
            if placed[gi]:
                continue
            # Extend bound array if columns were added during analysis
            while len(bound) < columns.count():
                bound.append(False)

            w = _goal_width(statement.goals[gi], bound)
            if w is None:
                continue
            if best_width is None or w < best_width:
                best_width = w
                best_index = gi

        if best_index is None:
            return False

        placed[best_index] = True

        # Extend bound array before binding
        while len(bound) < columns.count():
            bound.append(False)

        _goal_binds_columns(statement.goals[best_index], bound)
        ordered.append(statement.goals[best_index])
        placed_count += 1

    statement.goals = ordered
    return True


# --- Layering ---

def _layer_of_relation(statements, relation_name):
    """Find the highest layer of any statement that produces the named relation."""
    highest = 0
    for stmt in statements:
        if stmt.relation_name == relation_name:
            if stmt.layer > highest:
                highest = stmt.layer
    return highest


def layer_rules(statements):
    """Max-propagation layering for stratification.
    Returns True on success, False on negative cycle."""
    iteration_bound = len(statements) * 4 + 8
    iteration = 0
    changed = True

    while changed:
        if iteration > iteration_bound:
            sys.stderr.write("SILOG: layering cycle (rulebase skipped)\n")
            for stmt in statements:
                if stmt.relation_name:
                    sys.stderr.write("  %s -> %s (layer %d)\n" % (
                        stmt.source, stmt.relation_name, stmt.layer))
            return False

        changed = False
        for stmt in statements:
            if not stmt.relation_name:
                continue

            required = 0
            for goal in stmt.goals:
                if goal.goal_class == GoalClass.Relation:
                    dep_layer = _layer_of_relation(statements, goal.relation_name)
                    if dep_layer > required:
                        required = dep_layer

                elif goal.goal_class == GoalClass.Negation:
                    dep_layer = _layer_of_relation(statements, goal.relation_name) + 1
                    if dep_layer > required:
                        required = dep_layer

                elif goal.goal_class == GoalClass.Aggregate:
                    if len(goal.args) > 0 and goal.args[0].term_type == TermType.Atom:
                        dep_layer = _layer_of_relation(statements, goal.args[0].atom_str) + 1
                        if dep_layer > required:
                            required = dep_layer

            if required > stmt.layer:
                stmt.layer = required
                changed = True

        iteration += 1

    return True


# --- Statement analysis ---

def _statement_reads_column_below(statement, prior_columns):
    """Check if any goal references a column index below prior_columns."""
    for goal in statement.goals:
        for col in goal.segment_var_cols:
            if col != -1 and col < prior_columns:
                return True
        if goal.leaf_col != -1 and goal.leaf_col < prior_columns:
            return True
        for col in goal.arg_cols:
            if col != -1 and col < prior_columns:
                return True
    return False


def analyze_statement(columns, rule, source, registry, prior_columns=0, templates=None):
    """Analyze a Rule into an AnalyzedStatement.
    columns is a shared ColumnMap (may already have entries from prior statements).
    templates is a list of PatternTemplate to append to.
    Returns an AnalyzedStatement."""
    statement = AnalyzedStatement()
    statement.source = source

    if templates is None:
        templates = []

    # Analyze goals
    body = rule.body
    if len(body) > MAX_GOALS:
        _report(source, "too many goals: %d > %d" % (len(body), MAX_GOALS))

    analyzed_goals = []
    for gi in range(len(body)):
        goal = analyze_goal(columns, body[gi], gi, registry, source, statement)

        # Set pattern_index for template building
        if goal.goal_class == GoalClass.Pattern:
            # Update the leaf col's pattern_index if needed
            pattern_idx = len(templates)

            # Re-assign segment var cols with correct pattern index
            for si in range(len(goal.segment_var_cols)):
                if goal.segment_var_cols[si] != -1:
                    # Already assigned, just note the pattern index in first_pattern if this is the first
                    col_idx = goal.segment_var_cols[si]
                    if col_idx < len(columns.first_pattern) and columns.first_pattern[col_idx] == -1:
                        columns.first_pattern[col_idx] = pattern_idx

            if goal.leaf_col != -1:
                col_idx = goal.leaf_col
                if col_idx < len(columns.first_pattern) and columns.first_pattern[col_idx] == -1:
                    columns.first_pattern[col_idx] = pattern_idx

            append_template(goal, templates)

        analyzed_goals.append(goal)

    statement.goals = analyzed_goals

    if columns.count() > MAX_VARS:
        _report(source, "too many variables: %d > %d" % (columns.count(), MAX_VARS))

    # uses_prior detection
    statement.uses_prior = prior_columns > 0 and _statement_reads_column_below(statement, prior_columns)

    # Head processing
    head_name = rule.head
    head_args_source = []
    if not rule.head and rule.head_fact.predicate:
        head_name = rule.head_fact.predicate
        head_args_source = rule.head_fact.args
    elif rule.head:
        head_args_source = rule.head_fact.args

    if head_name:
        if "." in head_name:
            _report(source, "head must be undotted: %s" % head_name)
        if builtin_from_name(head_name) is not None:
            _report(source, "head shadows a builtin: %s" % head_name)

        statement.relation_name = head_name

        head_args_copy = []
        head_cols = []
        for ha in head_args_source:
            head_args_copy.append(ha)
            if ha.term_type == TermType.Variable:
                existing = columns.index_of(ha.variable_name)
                if existing is None:
                    _report(source, "head variable unbound in body: %s" % ha.variable_name)
                    head_cols.append(-1)
                else:
                    head_cols.append(existing)
            else:
                head_cols.append(-1)

        statement.head_args = head_args_copy
        statement.head_arg_cols = head_cols

    # Order goals
    ordered_ok = order_goals(columns, statement)
    if not ordered_ok:
        _report(source, "unorderable statement (zero rows)")
        statement.self_invalid = True

    return statement
