DATA = {
    "category": "math.transcendental",
    "title": "Transcendental Functions",
    "description": "Exact rational series expansions for transcendental functions.",
    "entries": [
        {
            "name": "sqrt",
            "title": "Square Root (Newton Iteration)",
            "syntax": "Result = sqrt(Value, Depth)",
            "description": "Compute the square root of a VDR value using Newton iteration. Each depth doubles the number of correct digits. Depth 7 produces over 100 correct digits. Depth 10 produces over 300.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Value to take square root of. Must be non-negative."},
                {"name": "Depth", "type": "int", "desc": "Newton iteration count.", "default": 10},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational approximation of sqrt(Value)"},
            "examples": [
                {"input": "R = sqrt((2, 1), 10)", "output": "(6369051672525773, 4503599627370496)  (1.414...)", "note": "sqrt(2) to >100 digits"},
                {"input": "R = sqrt((9, 1))", "output": "(3, 1)  (3.0)", "note": "Perfect square returns exact integer"},
                {"input": "R = sqrt((2, 1), 3)", "output": "(577, 408)  (1.414215...)", "note": "Depth 3 gives ~6 correct digits"},
            ],
            "related": ["exp", "**"],
            "notes": "The residual R^2 - Value is an exact inspectable rational at every depth.",
        },
        {
            "name": "sin",
            "title": "Sine (Taylor Series)",
            "syntax": "Result = sin(Value, Depth)",
            "description": "Compute sin(x) via Taylor series. Each term adds one odd power. The result is an exact rational partial sum.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Input value in radians."},
                {"name": "Depth", "type": "int", "desc": "Number of Taylor terms.", "default": 16},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational partial sum of sin(Value)"},
            "examples": [
                {"input": "R = sin((1, 4), 16)", "output": "exact rational sin(1/4)"},
            ],
            "related": ["cos", "arctan"],
            "notes": "Series convergence is faster for |x| < 1. Reduce the input before computing.",
        },
        {
            "name": "cos",
            "title": "Cosine (Taylor Series)",
            "syntax": "Result = cos(Value, Depth)",
            "description": "Compute cos(x) via Taylor series. Same structure as sin but with even powers.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Input value in radians."},
                {"name": "Depth", "type": "int", "desc": "Number of Taylor terms.", "default": 16},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational partial sum of cos(Value)"},
            "examples": [
                {"input": "R = cos((1, 4), 16)", "output": "exact rational cos(1/4)"},
            ],
            "related": ["sin", "arctan"],
        },
        {
            "name": "ln",
            "title": "Natural Logarithm (Arctanh Series)",
            "syntax": "Result = ln(Value, Depth)",
            "description": "Compute ln(x) via the arctanh identity: ln(x) = 2 * arctanh((x-1)/(x+1)). Converges for all positive x.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Positive value."},
                {"name": "Depth", "type": "int", "desc": "Number of series terms.", "default": 16},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational approximation of ln(Value)"},
            "examples": [
                {"input": "R = ln((2, 1), 16)", "output": "ln(2) exact rational"},
            ],
            "related": ["exp"],
        },
        {
            "name": "exp",
            "title": "Exponential (Taylor Series)",
            "syntax": "Result = exp(Value, Depth)",
            "description": "Compute e^x via Taylor series: sum of x^k/k! from k=0 to depth.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Input value."},
                {"name": "Depth", "type": "int", "desc": "Number of Taylor terms.", "default": 20},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational partial sum of exp(Value)"},
            "examples": [
                {"input": "R = exp((1, 1), 20)", "output": "e to ~18 digits"},
            ],
            "related": ["ln", "sqrt"],
        },
        {
            "name": "arctan",
            "title": "Arctangent (Taylor Series)",
            "syntax": "Result = arctan(Value, Depth)",
            "description": "Compute arctan(x) via Taylor series. Used internally by pi_machin.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Input value. Converges for |x| <= 1."},
                {"name": "Depth", "type": "int", "desc": "Number of series terms.", "default": 160},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational partial sum of arctan(Value)"},
            "examples": [
                {"input": "R = arctan((1, 5), 160)", "output": "arctan(1/5) exact rational"},
            ],
            "related": ["pi", "sin", "cos"],
        },
        {
            "name": "pi",
            "title": "Pi (Machin Formula)",
            "syntax": "Result = pi(Terms)",
            "description": "Compute pi via Machin's formula: pi = 16*arctan(1/5) - 4*arctan(1/239). 160 terms gives ~67 correct digits.",
            "args": [
                {"name": "Terms", "type": "int", "desc": "Number of arctangent series terms.", "default": 160},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational approximation of pi"},
            "examples": [
                {"input": "R = pi(160)", "output": "pi to ~67 digits"},
                {"input": "R = pi(10)", "output": "pi to ~4 digits"},
            ],
            "related": ["arctan", "sin", "cos"],
            "notes": "For 100-digit pi, use the Q335 constant: vdr_constants.pi",
        },
        {
            "name": "zeta",
            "title": "Riemann Zeta (Borwein Acceleration)",
            "syntax": "Result = zeta(S, Terms)",
            "description": "Compute zeta(s) via Borwein acceleration. Geometric convergence 3^(-n). Universal for any integer s >= 2. 210 terms gives 100+ correct digits.",
            "args": [
                {"name": "S", "type": "int", "desc": "Zeta argument. Must be integer >= 2."},
                {"name": "Terms", "type": "int", "desc": "Number of Borwein terms.", "default": 210},
            ],
            "returns": {"type": "vdr", "desc": "Exact rational approximation of zeta(S)"},
            "examples": [
                {"input": "R = zeta(3, 210)", "output": "Apery's constant to 100+ digits"},
                {"input": "R = zeta(5, 210)", "output": "zeta(5) to 100+ digits"},
            ],
            "related": ["pi", "harmonic"],
        },
    ],
}
