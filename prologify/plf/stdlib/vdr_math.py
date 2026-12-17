# plf/stdlib/vdr_math.py
# VDR function registrations for the PLF stdlib system.
# VDR is the first extension, not a privileged one.
# Any Python library registers through the same mechanism.

REGISTRY = [
    {
        "plf_name": "sqrt",
        "module": "vdr.math.transcendental",
        "function": "sqrt_newton",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Value to take square root of."},
            {"name": "depth", "type": "int", "desc": "Newton iteration depth.", "default": 10},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Square root as exact rational."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "sin",
        "module": "vdr.math.transcendental",
        "function": "sin_series",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Input value in radians."},
            {"name": "depth", "type": "int", "desc": "Number of Taylor terms.", "default": 16},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational partial sum of sin(value)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "cos",
        "module": "vdr.math.transcendental",
        "function": "cos_series",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Input value in radians."},
            {"name": "depth", "type": "int", "desc": "Number of Taylor terms.", "default": 16},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational partial sum of cos(value)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "ln",
        "module": "vdr.math.transcendental",
        "function": "ln_series",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Positive value."},
            {"name": "depth", "type": "int", "desc": "Number of series terms.", "default": 16},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational approximation of ln(value)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "exp",
        "module": "vdr.math.transcendental",
        "function": "exp_series",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Input value."},
            {"name": "depth", "type": "int", "desc": "Number of Taylor terms.", "default": 20},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational partial sum of exp(value)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "arctan",
        "module": "vdr.math.transcendental",
        "function": "arctan_series",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Input value. Converges for |x| <= 1."},
            {"name": "depth", "type": "int", "desc": "Number of series terms.", "default": 160},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational partial sum of arctan(value)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "pi",
        "module": "vdr.math.transcendental",
        "function": "pi_machin",
        "args_in": [
            {"name": "terms", "type": "int", "desc": "Number of arctangent series terms.", "default": 160},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational approximation of pi."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "zeta",
        "module": "vdr.math.transcendental",
        "function": "borwein_zeta",
        "args_in": [
            {"name": "s", "type": "int", "desc": "Zeta argument. Must be integer >= 2."},
            {"name": "terms", "type": "int", "desc": "Number of Borwein terms.", "default": 210},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Exact rational approximation of zeta(s)."},
        ],
        "category": "math.transcendental",
    },
    {
        "plf_name": "harmonic",
        "module": "vdr.math.number_theory",
        "function": "harmonic",
        "args_in": [
            {"name": "n", "type": "int", "desc": "Harmonic number index."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "H_n as exact rational."},
        ],
        "category": "math.number_theory",
    },
    {
        "plf_name": "factorial",
        "module": "vdr.math.number_theory",
        "function": "factorial",
        "args_in": [
            {"name": "n", "type": "int", "desc": "Non-negative integer."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "n! as exact integer."},
        ],
        "category": "math.combinatorics",
    },
    {
        "plf_name": "binom",
        "module": "vdr.math.combinatorics",
        "function": "binom",
        "args_in": [
            {"name": "n", "type": "int", "desc": "Upper index."},
            {"name": "k", "type": "int", "desc": "Lower index."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Binomial coefficient C(n,k)."},
        ],
        "category": "math.combinatorics",
    },
    {
        "plf_name": "catalan",
        "module": "vdr.math.combinatorics",
        "function": "catalan",
        "args_in": [
            {"name": "n", "type": "int", "desc": "Catalan number index."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "C_n as exact integer."},
        ],
        "category": "math.combinatorics",
    },
    {
        "plf_name": "totient",
        "module": "vdr.math.number_theory",
        "function": "euler_totient",
        "args_in": [
            {"name": "n", "type": "int", "desc": "Positive integer."},
        ],
        "args_out": [
            {"name": "result", "type": "int", "desc": "Euler totient phi(n)."},
        ],
        "category": "math.number_theory",
    },
    {
        "plf_name": "gcd",
        "module": "vdr.math.number_theory",
        "function": "vdr_gcd",
        "args_in": [
            {"name": "a", "type": "vdr", "desc": "First value."},
            {"name": "b", "type": "vdr", "desc": "Second value."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "GCD of a and b."},
        ],
        "category": "math.number_theory",
    },
    {
        "plf_name": "lcm",
        "module": "vdr.math.number_theory",
        "function": "vdr_lcm",
        "args_in": [
            {"name": "a", "type": "vdr", "desc": "First value."},
            {"name": "b", "type": "vdr", "desc": "Second value."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "LCM of a and b."},
        ],
        "category": "math.number_theory",
    },
    {
        "plf_name": "det",
        "module": "vdr.linalg",
        "function": "det",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Square matrix."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Determinant."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "inv",
        "module": "vdr.linalg",
        "function": "inv",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Square matrix."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr_mat", "desc": "Inverse matrix."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "solve",
        "module": "vdr.linalg",
        "function": "solve",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Coefficient matrix A."},
            {"name": "b", "type": "vdr_vec", "desc": "Right-hand side vector b."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr_vec", "desc": "Solution vector x."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "dot",
        "module": "vdr.linalg",
        "function": "dot",
        "args_in": [
            {"name": "a", "type": "vdr_vec", "desc": "First vector."},
            {"name": "b", "type": "vdr_vec", "desc": "Second vector."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Dot product scalar."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "norm_sq",
        "module": "vdr.linalg",
        "function": "norm_sq",
        "args_in": [
            {"name": "v", "type": "vdr_vec", "desc": "Vector."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Squared Euclidean norm."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "trace",
        "module": "vdr.linalg",
        "function": "trace",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Square matrix."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Sum of diagonal elements."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "rank",
        "module": "vdr.linalg",
        "function": "rank",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Matrix."},
        ],
        "args_out": [
            {"name": "result", "type": "int", "desc": "Matrix rank."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "rref",
        "module": "vdr.linalg",
        "function": "rref",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Matrix."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr_mat", "desc": "Reduced row echelon form."},
        ],
        "category": "math.linalg",
        "method": True,
    },
    {
        "plf_name": "normalize",
        "module": "vdr.core",
        "function": "normalize",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "VDR value to normalize."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Canonical form."},
        ],
        "category": "vdr.core",
        "method": True,
    },
    {
        "plf_name": "rebase",
        "module": "vdr.core",
        "function": "rebase",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "VDR value to rebase."},
            {"name": "new_d", "type": "int", "desc": "New denominator."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Rebased value."},
        ],
        "category": "vdr.core",
        "method": True,
    },
    {
        "plf_name": "to_float",
        "module": "vdr.export",
        "function": "to_float",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "VDR value."},
        ],
        "args_out": [
            {"name": "result", "type": "number", "desc": "Lossy 64-bit float."},
        ],
        "category": "vdr.export",
    },
    {
        "plf_name": "to_decimal",
        "module": "vdr.export",
        "function": "to_decimal",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "VDR value."},
            {"name": "digits", "type": "int", "desc": "Number of decimal digits.", "default": 50},
        ],
        "args_out": [
            {"name": "result", "type": "atom", "desc": "Decimal string representation."},
        ],
        "category": "vdr.export",
    },
    {
        "plf_name": "vdr_is_closed",
        "module": "vdr.core",
        "function": "is_closed",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "VDR value to check."},
        ],
        "args_out": [],
        "category": "vdr.core",
        "method": True,
        "filter": True,
    },
    {
        "plf_name": "abs",
        "module": "builtins",
        "function": "abs",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Value to take absolute value of."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Absolute value."},
        ],
        "category": "math.arithmetic",
        "builtin": True,
    },
    {
        "plf_name": "neg",
        "module": "builtins",
        "function": "neg",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Value to negate."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Negated value."},
        ],
        "category": "math.arithmetic",
        "builtin": True,
    },
    {
        "plf_name": "floordiv_reduce",
        "module": "builtins",
        "function": "floordiv_reduce",
        "args_in": [
            {"name": "value", "type": "vdr", "desc": "Quotient to floor."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr", "desc": "Integer part."},
        ],
        "category": "math.arithmetic",
        "builtin": True,
    },
    {
        "plf_name": "transpose",
        "module": "vdr.linalg",
        "function": "transpose",
        "args_in": [
            {"name": "matrix", "type": "vdr_mat", "desc": "Matrix to transpose."},
        ],
        "args_out": [
            {"name": "result", "type": "vdr_mat", "desc": "Transposed matrix."},
        ],
        "category": "math.linalg",
        "method": True,
    },
]
