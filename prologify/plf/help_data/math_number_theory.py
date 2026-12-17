DATA = {
    "category": "math.number_theory",
    "title": "Number Theory Functions",
    "description": "Integer and exact rational number theory operations.",
    "entries": [
        {
            "name": "harmonic",
            "title": "Harmonic Number",
            "syntax": "Result = harmonic(N)",
            "description": "Compute the Nth harmonic number H_n = 1 + 1/2 + 1/3 + ... + 1/n as an exact rational.",
            "args": [
                {"name": "N", "type": "int", "desc": "Positive integer index."},
            ],
            "returns": {"type": "vdr", "desc": "H_n as exact rational."},
            "examples": [
                {"input": "R = harmonic(10)", "output": "(7381, 2520)  (2.928...)"},
            ],
            "related": ["zeta", "factorial"],
        },
        {
            "name": "totient",
            "title": "Euler Totient",
            "syntax": "Result = totient(N)",
            "description": "Compute Euler's totient function phi(n): the count of integers from 1 to n that are coprime to n.",
            "args": [
                {"name": "N", "type": "int", "desc": "Positive integer."},
            ],
            "returns": {"type": "int", "desc": "phi(n)."},
            "examples": [
                {"input": "R = totient(12)", "output": "4"},
            ],
            "related": ["gcd"],
        },
        {
            "name": "gcd",
            "title": "Greatest Common Divisor",
            "syntax": "Result = gcd(A, B)",
            "description": "Compute the GCD of two VDR values.",
            "args": [
                {"name": "A", "type": "vdr", "desc": "First value."},
                {"name": "B", "type": "vdr", "desc": "Second value."},
            ],
            "returns": {"type": "vdr", "desc": "GCD of A and B."},
            "examples": [
                {"input": "R = gcd(12, 8)", "output": "(4, 1)  (4.0)"},
            ],
            "related": ["lcm", "totient"],
        },
        {
            "name": "lcm",
            "title": "Least Common Multiple",
            "syntax": "Result = lcm(A, B)",
            "description": "Compute the LCM of two VDR values.",
            "args": [
                {"name": "A", "type": "vdr", "desc": "First value."},
                {"name": "B", "type": "vdr", "desc": "Second value."},
            ],
            "returns": {"type": "vdr", "desc": "LCM of A and B."},
            "examples": [
                {"input": "R = lcm(4, 6)", "output": "(12, 1)  (12.0)"},
            ],
            "related": ["gcd"],
        },
        {
            "name": "factorial",
            "title": "Factorial",
            "syntax": "Result = factorial(N)  or  Result = N!",
            "description": "Compute n! as an exact integer. Postfix ! operator is also available.",
            "args": [
                {"name": "N", "type": "int", "desc": "Non-negative integer."},
            ],
            "returns": {"type": "vdr", "desc": "n! as exact integer."},
            "examples": [
                {"input": "R = factorial(10)", "output": "(3628800, 1)  (3628800.0)"},
                {"input": "R = 10!", "output": "(3628800, 1)  (3628800.0)"},
            ],
            "related": ["binom", "**"],
        },
    ],
}
