DATA = {
    "category": "operators",
    "title": "PLF Operators",
    "description": "Operator syntax that desugars to builtin function calls.",
    "entries": [
        {
            "name": "**",
            "title": "Exponentiation",
            "syntax": "Result = Base ** Exponent",
            "description": "Raise a value to a power. Integer exponents use exact repeated squaring. Rational exponents use Newton iteration.",
            "examples": [
                {"input": "R = (2, 1) ** 10", "output": "(1024, 1)  (1024.0)"},
                {"input": "R = (1, 2) ** 3", "output": "(1, 8)  (0.125)"},
            ],
            "related": ["sqrt", "factorial"],
        },
        {
            "name": "|X|",
            "title": "Absolute Value",
            "syntax": "Result = |Value|",
            "description": "Absolute value. Pipe delimiters around the expression.",
            "examples": [
                {"input": "R = |(-3, 1)|", "output": "(3, 1)  (3.0)"},
            ],
        },
        {
            "name": "N!",
            "title": "Factorial Operator",
            "syntax": "Result = N!",
            "description": "Factorial of a non-negative integer. Postfix operator. Disambiguated from negation prefix by position.",
            "examples": [
                {"input": "R = 10!", "output": "(3628800, 1)"},
            ],
            "related": ["binom", "**"],
        },
        {
            "name": ".",
            "title": "Dot Product",
            "syntax": "Result = A . B",
            "description": "Dot product of two VDR vectors.",
            "examples": [
                {"input": "R = vec[1,2,3] . vec[4,5,6]", "output": "(32, 1)  (32.0)"},
            ],
            "related": ["norm_sq", "@"],
        },
        {
            "name": "@",
            "title": "Matrix Multiplication",
            "syntax": "Result = A @ B",
            "description": "Matrix-matrix multiplication. Inner dimensions must match.",
            "related": [".", "det", "inv"],
        },
        {
            "name": "'",
            "title": "Transpose",
            "syntax": "Result = M'",
            "description": "Matrix transpose. Postfix apostrophe.",
            "related": ["@", "det"],
        },
        {
            "name": "||V||",
            "title": "Vector Norm",
            "syntax": "Result = ||V||",
            "description": "Euclidean norm. Computed as sqrt(V . V). Double-pipe delimiters.",
            "examples": [
                {"input": "R = ||vec[3, 4]||", "output": "(5, 1)  (5.0)"},
            ],
            "related": [".", "norm_sq"],
            "notes": "Use ||V|| ** 2 (norm_sq) to stay exact without square root.",
        },
        {
            "name": "~=",
            "title": "Approximate Equality",
            "syntax": "A ~= B @ Tolerance",
            "description": "Filter: keep row if |A - B| <= Tolerance. VDR arithmetic is exact. This operator is for data with measurement uncertainty.",
            "examples": [
                {"input": "Pred ~= Meas @ (1, 1000)", "output": "keeps row if |Pred - Meas| <= 0.001"},
            ],
            "related": ["==", "!="],
        },
        {
            "name": "in",
            "title": "Set Membership",
            "syntax": "X in [a, b, c]",
            "description": "Filter: keep row if X equals any element in the list.",
            "examples": [
                {"input": 'Status in ["confirmed", "predicted"]', "output": "keeps matching rows"},
            ],
            "related": ["not_in", "=="],
        },
        {
            "name": "not_in",
            "title": "Set Exclusion",
            "syntax": "X not_in [a, b, c]",
            "description": "Filter: keep row if X does not equal any element in the list.",
            "related": ["in", "!="],
        },
        {
            "name": "..",
            "title": "Range",
            "syntax": "I in Start..End  or  I in Start..Step..End",
            "description": "Enumerate integer values from Start to End inclusive.",
            "examples": [
                {"input": "I in 1..10", "output": "I takes values 1 through 10"},
                {"input": "I in 0..2..20", "output": "I takes values 0, 2, 4, ..., 20"},
            ],
            "related": ["in", "sum()", "prod()"],
        },
        {
            "name": "< X <",
            "title": "Chained Comparison",
            "syntax": "A < X < B",
            "description": "Chained comparisons desugar to multiple pairwise comparisons.",
            "examples": [
                {"input": "0 < Mass < (1, 1)", "output": "gt(Mass, 0), lt(Mass, VDR(1,1))"},
            ],
        },
        {
            "name": "sum()",
            "title": "Summation",
            "syntax": "Result = sum(I, Start, End, Expr)",
            "description": "Compute the sum of Expr for I from Start to End inclusive. Uses exact VDR addition.",
            "examples": [
                {"input": "R = sum(I, 1, 100, I ** 2)", "output": "338350"},
            ],
            "related": ["prod()", ".."],
        },
        {
            "name": "prod()",
            "title": "Product",
            "syntax": "Result = prod(I, Start, End, Expr)",
            "description": "Compute the product of Expr for I from Start to End inclusive.",
            "examples": [
                {"input": "R = prod(I, 1, 10, I)", "output": "10! = 3628800"},
            ],
            "related": ["sum()", "N!"],
        },
    ],
}
