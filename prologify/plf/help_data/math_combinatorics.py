DATA = {
    "category": "math.combinatorics",
    "title": "Combinatorial Functions",
    "description": "Exact integer combinatorial computations.",
    "entries": [
        {
            "name": "binom",
            "title": "Binomial Coefficient",
            "syntax": "Result = binom(N, K)",
            "description": "Compute the binomial coefficient C(n, k) = n! / (k! * (n-k)!) as an exact integer.",
            "args": [
                {"name": "N", "type": "int", "desc": "Upper index."},
                {"name": "K", "type": "int", "desc": "Lower index."},
            ],
            "returns": {"type": "vdr", "desc": "C(n, k) as exact integer."},
            "examples": [
                {"input": "R = binom(10, 3)", "output": "(120, 1)  (120.0)"},
            ],
            "related": ["factorial", "catalan"],
        },
        {
            "name": "catalan",
            "title": "Catalan Number",
            "syntax": "Result = catalan(N)",
            "description": "Compute the Nth Catalan number C_n = C(2n, n) / (n+1) as an exact integer.",
            "args": [
                {"name": "N", "type": "int", "desc": "Non-negative integer index."},
            ],
            "returns": {"type": "vdr", "desc": "C_n as exact integer."},
            "examples": [
                {"input": "R = catalan(5)", "output": "(42, 1)  (42.0)"},
            ],
            "related": ["binom", "factorial"],
        },
    ],
}
