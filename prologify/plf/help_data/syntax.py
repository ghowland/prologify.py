DATA = {
    "category": "syntax",
    "title": "PLF Syntax",
    "description": "Reference for the Prologify Language Format (.plf) text syntax.",
    "entries": [
        {
            "name": "query",
            "title": "Query (Unheaded Rule)",
            "syntax": "?- goal1, goal2, goal3.",
            "description": "Execute a sequence of goals and display the result. Goals are comma-separated and period-terminated.",
            "examples": [
                {"input": "?- sm.particles.X.name(Name), sm.particles.X.charge(Charge).", "output": "Table of all particles with name and charge"},
            ],
        },
        {
            "name": "rule",
            "title": "Headed Rule",
            "syntax": "head(Args) :- goal1, goal2.",
            "description": "Derive a named relation. The head names the relation and specifies projection columns. The body goals produce the rows.",
            "examples": [
                {"input": "heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).", "output": "Derives relation 'heavy'"},
            ],
        },
        {
            "name": "pattern",
            "title": "Pattern Goal",
            "syntax": "mount.path.Var.field(BindVar)",
            "description": "Resolve a dotted path against mounted data. Uppercase segments that do not match a data key are variables and enumerate all matching keys.",
            "examples": [
                {"input": "sm.particles.X.mass(Mass)", "output": "For each particle X, bind its mass to Mass"},
                {"input": "sm.particles.electron.mass(Mass)", "output": "Bind the electron's mass (no enumeration)"},
                {"input": "sm.particles.X.charge((2, 3))", "output": "Keep only particles with charge 2/3"},
            ],
        },
        {
            "name": "variable",
            "title": "Variables",
            "syntax": "Name  or  ?Name",
            "description": "A variable is a name that does not match any key in the current data path position. The ?-prefix forces a name to be treated as a variable.",
            "examples": [
                {"input": "X", "output": "Variable if X is not a data key at this position"},
                {"input": "?X", "output": "Always a variable"},
                {"input": "U1 in pctrm.gauge.index.U1", "output": "Literal — U1 is a data key"},
            ],
        },
        {
            "name": "vdr_literal",
            "title": "VDR Literal",
            "syntax": "(V, D)  or  (V, D, R)",
            "description": "Construct a VDR triple. R defaults to 0 if omitted. D must be nonzero.",
            "examples": [
                {"input": "(1, 3)", "output": "VDR(1, 3, 0) = exact 1/3"},
                {"input": "(2, 3, (1, 7))", "output": "VDR with nested remainder"},
            ],
        },
        {
            "name": "decimal",
            "title": "Decimal Input",
            "syntax": "3.14  or  -1.5  or  2.998e8",
            "description": "Decimal numbers are converted to exact VDR at parse time. The text 3.14 becomes VDR(314, 100). No floating-point value is ever created.",
            "examples": [
                {"input": "3.14", "output": "(314, 100)  (3.14)"},
                {"input": "0.001", "output": "(1, 1000)  (0.001)"},
            ],
        },
        {
            "name": "negation",
            "title": "Negation",
            "syntax": "!goal",
            "description": "Negation-as-failure. Keep the row if the goal produces zero results. All variables must be bound. Negation is stratified.",
            "examples": [
                {"input": "!visited(X)", "output": "Keep row if X is not in 'visited' relation"},
            ],
        },
        {
            "name": "mount_directive",
            "title": "Mount Directive",
            "syntax": ":mount name path",
            "description": "Register a data source. Auto-detects file vs directory. Special types: vdr_constants, class.",
            "examples": [
                {"input": ':mount sm "data/sm"', "output": "Mount directory as 'sm'"},
                {"input": ':mount config "config.json"', "output": "Mount single file"},
                {"input": ":mount constants vdr_constants", "output": "Mount Q335 constants"},
            ],
        },
        {
            "name": "import_directive",
            "title": "Import Directive",
            "syntax": ":import module.function as plf_name",
            "description": "Make a Python function available as a PLF builtin.",
            "examples": [
                {"input": ":import vdr.math.number_theory.harmonic as harmonic", "output": "harmonic(10) now available"},
            ],
        },
        {
            "name": "comment",
            "title": "Comment",
            "syntax": "% text to end of line",
            "description": "Single-line comment. Everything from % to end of line is ignored.",
        },
        {
            "name": "list_literal",
            "title": "List",
            "syntax": "[a, b, c]",
            "description": "A list of terms. Can contain integers, VDR literals, strings, variables, and nested lists.",
        },
    ],
}
