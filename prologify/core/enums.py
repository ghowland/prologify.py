# core/enums.py
# Integer enums for prologify type system.
# Each enum is a plain class with int constants. No decorator.


class TermType:
    Atom = 0
    Variable = 1
    Number = 2
    List = 3
    Vdr = 4
    VdrVec = 5
    VdrMat = 6


class GoalClass:
    Pattern = 0
    BuiltinFunction = 1
    Relation = 2
    Negation = 3
    Aggregate = 4
    ZeroRows = 5


class BuiltinOp:
    eq = 0
    neq = 1
    lt = 2
    lte = 3
    gt = 4
    gte = 5
    add = 6
    sub = 7
    mul = 8
    div = 9
    mod = 10
    op_set = 11
    count = 12
    op_sum = 13
    op_min = 14
    op_max = 15
    vdr_construct = 16
    vdr_decompose = 17
    vdr_rebase = 18
    vdr_normalize = 19
    vdr_to_float = 20
    vdr_is_closed = 21
    vdr_sqrt = 22
    vdr_pow = 23
    vdr_gcd = 24
    vdr_lcm = 25
    vdr_mod = 26
    vdr_sin = 27
    vdr_cos = 28
    vdr_ln = 29
    vdr_exp = 30
    vdr_arctan = 31
    vdr_pi_machin = 32
    vdr_elliptic_k = 33
    vdr_elliptic_e = 34
    vdr_zeta = 35
    vdr_vec_dot = 36
    vdr_vec_norm_sq = 37
    vdr_mat_mul = 38
    vdr_mat_det = 39
    vdr_mat_inv = 40
    vdr_mat_solve = 41
    vdr_mat_trace = 42
    vdr_within_tolerance = 43


class ComparisonType:
    eq = 0
    neq = 1
    gt = 2
    gte = 3
    lt = 4
    lte = 5


class PrologOperation:
    NoneOp = -1
    SilogQuery = 0
    SilogCount = 1
    SilogAsk = 2
    TestBool = 500


class LeafKind:
    int_val = 0
    float_val = 1
    str_val = 2
    bool_val = 3
    list_val = 4
    dict_val = 5
    vdr_val = 6
    