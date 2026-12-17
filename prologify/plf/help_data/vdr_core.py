DATA = {
    "category": "vdr",
    "title": "VDR Core Operations",
    "description": "Operations on VDR (Value, Denominator, Remainder) triples. VDR provides exact rational arithmetic with zero accumulated error.",
    "entries": [
        {
            "name": "vdr",
            "title": "VDR Construction",
            "syntax": "(V, D)  or  (V, D, R)  or  vdr(V, D, R)",
            "description": "Construct a VDR triple. V is the integer numerator. D is the nonzero integer denominator. R is the remainder, default 0.",
            "examples": [
                {"input": "(1, 3)", "output": "exact 1/3"},
                {"input": "(0, 1)", "output": "exact zero"},
                {"input": "42", "output": "integer, promoted to (42, 1) in VDR context"},
            ],
            "related": ["normalize", "rebase", "vdr_is_closed"],
        },
        {
            "name": "normalize",
            "title": "Normalize",
            "syntax": "Result = normalize(Value)",
            "description": "Produce the canonical form of a VDR value. GCD-reduces V and D. Applies sign convention (D always positive). Idempotent.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "VDR value to normalize."},
            ],
            "returns": {"type": "vdr", "desc": "Canonical form."},
            "examples": [
                {"input": "R = normalize((4, 6))", "output": "(2, 3)"},
                {"input": "R = normalize((1, -3))", "output": "(-1, 3)"},
            ],
            "related": ["rebase"],
        },
        {
            "name": "rebase",
            "title": "Rebase",
            "syntax": "Result = rebase(Value, NewD)",
            "description": "Change the denominator of a VDR value while preserving its exact numeric value.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "VDR value to rebase."},
                {"name": "NewD", "type": "int", "desc": "New denominator."},
            ],
            "returns": {"type": "vdr", "desc": "Rebased value."},
            "examples": [
                {"input": "R = rebase((1, 2), 6)", "output": "(3, 6)"},
            ],
            "related": ["normalize"],
        },
        {
            "name": "vdr_is_closed",
            "title": "Is Closed (Filter)",
            "syntax": "vdr_is_closed(Value)",
            "description": "Filter: keep the row if the VDR value has remainder equal to zero.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "VDR value to check."},
            ],
            "examples": [
                {"input": "vdr_is_closed((3, 7))", "output": "keeps row (R is 0)"},
            ],
            "related": ["normalize"],
        },
        {
            "name": "vdr_decompose",
            "title": "Decompose",
            "syntax": "vdr_decompose(Value, V, D, R)",
            "description": "Extract the three components of a VDR triple into separate variables.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "Input VDR value."},
                {"name": "V", "type": "number", "desc": "Numerator output."},
                {"name": "D", "type": "number", "desc": "Denominator output."},
                {"name": "R", "type": "number", "desc": "Remainder output."},
            ],
            "examples": [
                {"input": "vdr_decompose((3, 7, 0), V, D, R)", "output": "V=3, D=7, R=0"},
            ],
        },
        {
            "name": "to_float",
            "title": "Export to Float",
            "syntax": "Result = to_float(Value)",
            "description": "Convert a VDR value to a lossy 64-bit float. Use only for display or export.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "VDR value."},
            ],
            "returns": {"type": "number", "desc": "Lossy 64-bit float."},
            "examples": [
                {"input": "F = to_float((1, 3))", "output": "0.3333333333333333"},
            ],
            "related": ["to_decimal"],
        },
        {
            "name": "to_decimal",
            "title": "Export to Decimal String",
            "syntax": "Result = to_decimal(Value, Digits)",
            "description": "Convert a VDR value to a decimal string with the specified number of digits.",
            "args": [
                {"name": "Value", "type": "vdr", "desc": "VDR value."},
                {"name": "Digits", "type": "int", "desc": "Number of decimal digits.", "default": 50},
            ],
            "returns": {"type": "atom", "desc": "Decimal string representation."},
            "related": ["to_float"],
        },
        {
            "name": "vdr_within_tolerance",
            "title": "Within Tolerance (Filter)",
            "syntax": "vdr_within_tolerance(Pred, Meas, Tol)  or  Pred ~= Meas @ Tol",
            "description": "Filter: keep the row if |Predicted - Measured| <= Tolerance. The tolerance represents measurement uncertainty, not arithmetic imprecision.",
            "args": [
                {"name": "Pred", "type": "vdr", "desc": "Predicted value."},
                {"name": "Meas", "type": "vdr", "desc": "Measured value."},
                {"name": "Tol", "type": "vdr", "desc": "Tolerance bound."},
            ],
            "examples": [
                {"input": "Pred ~= Meas @ (1, 1000)", "output": "keeps row if |Pred - Meas| <= 0.001"},
            ],
            "notes": "VDR arithmetic is exact. This filter exists because physical measurements have uncertainty.",
        },
    ],
}
