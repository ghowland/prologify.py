# Properties Unique to Prologify

## What This Document Covers

Prologify provides five architectural properties that do not exist in any other programming language or system. This document explains each property, shows how to use it through the API and PLF interfaces, and compares it against every relevant language.

## 1. Universal Dotted-Path Data Addressing

### What It Is

A single notation — `mount.collection.record.field` — reads and writes data inside any data source. The first segment routes to the mount. The remaining segments walk into the data. The mount translates the path into whatever its backing store requires. The engine does not know what kind of data source is behind the path.

### How It Works

Every data source implements the `DataMount` interface:

```python
class DataMount:
    def resolve_path(self, segments: list[str]) -> value | PathNotFound
    def list_children(self, segments: list[str]) -> list[str]
    def set_value(self, segments: list[str], value) -> bool  # optional
```

Register the mount with `MountRegistry`. After registration, the mount participates in queries, joins, and saturation.

```python
from prologify import MountRegistry, JsonDirMount

registry = MountRegistry()
registry.register(JsonDirMount("sm", "data/sm"))
registry.register(JsonDirMount("pctrm", "data/pctrm"))
```

The same path notation reads and writes:

```
:inspect sm.particles.electron.mass
% returns (511, 1000)  (0.511)

:set pctrm.constants.beta (1, 137)
% writes VDR(1, 137, 0) into pctrm.constants.beta
```

The mount translates:

| Mount Type | resolve_path Implementation | set_value Implementation |
|---|---|---|
| JsonFileMount | Dict traversal by key | Load, modify dict, save file |
| JsonDirMount | File selection by first segment, then dict traversal | Same, per file |
| ExperimentMount | Walk experiment dirs, parse input/output JSON | Update input.json fields |
| VdrDataMount | Constant lookup by canonical name | Not implemented (read-only) |
| ClassMount | Call getter(segments) | Call setter(segments, value) |

New mount types require the same two or three functions. A SQL mount implements resolve_path as SELECT and list_children as SHOW COLUMNS. A REST mount implements resolve_path as GET and list_children as endpoint listing. A Kubernetes mount implements resolve_path as API field access and list_children as resource listing.

### How To Use It

**Python API — read:**
```python
from prologify import MountRegistry, JsonDirMount
from prologify.engine.path_resolve import resolve_path, list_children

registry = MountRegistry()
registry.register(JsonDirMount("sm", "data/sm"))

value = resolve_path(registry, "sm.particles.electron.mass")
children = list_children(registry, "sm.particles")
```

**Python API — write:**
```python
from prologify.engine.path_resolve import set_value

set_value(registry, "pctrm.constants.beta", {"v": 1, "d": 137, "r": 0})
```

**Python API — dotted object access:**
```python
from prologify import mount_as_object

sm = mount_as_object("data/sm")
sm.particles.electron.mass        # returns VDR object
sm.particles.electron.charge      # returns VDR object
sm.particles._children()          # returns list of particle names
```

**PLF:**
```
:mount sm "data/sm"
:inspect sm.particles.electron.mass
:list sm.particles
:set pctrm.constants.beta (1, 137)
```

**Queries across multiple mounts:**
```
?- sm.particles.X.charge(Q), pctrm.gauge.index.Group(Idx), Q > (1, 3).
```

The engine joins data from sm and pctrm through shared variable names. No adapter code. No field mapping. No type conversion.

### Comparison

| System | Data Addressing | Read/Write | Multiple Sources |
|---|---|---|---|
| Prologify | `mount.path.to.field` — any source, one notation | Same path reads and writes | Join across any number through shared variables |
| Python | `obj.field`, `dict["key"]` — one type per notation | Different syntax for read vs write | Manual adapter per pair |
| JavaScript | `obj.prop`, `obj["prop"]` — one type per notation | Same syntax | Manual adapter per pair |
| SQL | `table.column` — relational only | SELECT reads, UPDATE writes (different statements) | JOIN with explicit conditions |
| GraphQL | Field selection — API only | Queries read, mutations write (different operations) | Schema stitching required |
| Filesystem | `/path/to/file` — files only | open/read vs open/write | Addresses files, not data inside files |
| URIs | `scheme://authority/path` — resources only | Protocol-specific operations | Addresses resources, not fields within resources |
| XPath | `/path/to/node` — XML only | Read-only in standard XPath | One document at a time |
| Plan 9 | Everything is a file | Read/write through file operations | Addresses synthetic files, not data inside them |
| Terraform | Provider-specific resource addressing | Plan reads, apply writes | No cross-provider queries |
| OPA/Rego | JSON document paths | Read-only by design | Data must be pushed in before evaluation |

No other system provides a single notation that addresses data inside heterogeneous sources with both read and write through a two-function interface.

## 2. Accumulated Column Flow

### What It Is

Each goal in a query adds columns to the row. Any subsequent goal reads any prior column directly by name. No intermediate step declares, receives, or passes through values it does not use.

### How It Works

A query starts with one empty row. The engine evaluates goals in order. Each goal processes every current row and produces zero or more output rows. Output rows carry all columns from the input row plus any new columns the goal established.

```
?- sm.particles.X.charge(Charge),     % binds columns X (0), Charge (1)
   Charge > (1, 3),                    % reads Charge (1), filters
   sm.particles.X.mass(Mass),          % reads X (0), binds Mass (2)
   sm.particles.X.spin(Spin),          % reads X (0), binds Spin (3)
   Ratio = Mass / Charge.              % reads Mass (2), Charge (1), binds Ratio (4)
```

At the final step, the row contains five columns: X, Charge, Mass, Spin, Ratio. Steps 2 and 3 did not mention Mass or Spin. Steps 2, 3, and 4 did not mention Ratio. No step passed any value to any other step. The values exist in the row. The row carries everything.

The ColumnMap assigns each variable name an integer index on first encounter:

```python
# engine/silog_analysis.py
class ColumnMap:
    def assign(self, name, pattern_index) -> int:
        # First assignment wins. Returns existing index if already assigned.
```

A variable read is `row.cols[column_index]`. A variable write is `row.cols[column_index] = value`. No hash lookup. No substitution chain. No scope resolution.

### What It Eliminates

The accumulated column flow eliminates eighteen classes of bugs that are structural to conventional programming:

**Passthrough errors (5.1):** A function at step 50 receives a value from step 2 as its seventh argument and passes it to step 51 as its fourth argument. The programmer transposes two arguments. Eliminated because no passthrough exists. Step 2 binds column X. Step 50 reads column X.

**Forgotten passthrough (5.2):** A new requirement means step 80 needs a value from step 3. The programmer forgets to thread it through steps 40-79. Eliminated because step 80 reads the column directly.

**Shared mutable state corruption (5.3):** Step 45 overwrites a context value that step 100 needs. Eliminated because rows are independent value arrays. Columns are write-once per step.

**Stale reference after refactoring (5.4):** Step 30 is removed. Step 85 still reads a field it populated. Eliminated because the analysis phase identifies every column dependency before execution.

**Variable shadowing (5.5):** An inner scope declares a variable with the same name as an outer scope variable. Eliminated because each variable name maps to exactly one column index. The column map is flat.

**Uninitialised variable access (5.6):** A step reads a variable that no prior step has bound. Eliminated because the analysis phase classifies every goal's input requirements. A goal that reads an unbound column is unplaceable.

**Null propagation (5.7):** A function returns null and the null propagates silently through 15 subsequent calls. Eliminated because a goal that fails produces zero rows. Zero rows terminate the derivation immediately.

**Exception control flow errors (5.8):** An intermediate catch block consumes an exception and continues with a default value. Eliminated because every function in the engine returns errors as values.

**Order-dependent side effects (5.9):** Reordering steps changes the result because of implicit state dependencies. Eliminated because data mounts are read-only during query execution. Goal ordering affects performance, never meaning.

**Join condition errors (5.10):** A SQL query joins on the wrong column. Eliminated because prologified queries join on variable identity. Two goals that share variable X join on X.

**Float equality failures (5.11):** Two mathematically equal values differ at the fifteenth decimal place. Eliminated when using VDR arithmetic. Equality is structural after normalisation.

**Tolerance threshold tuning (5.12):** A tolerance parameter works for one dataset but fails for another. Eliminated when using VDR arithmetic. No tolerances exist in the arithmetic.

**Accumulation drift in loops (5.13):** Floating-point error grows with iteration count. Eliminated when using VDR arithmetic. Addition is exact.

**Non-reproducible cross-platform results (5.14):** Different hardware produces different results. Eliminated when using VDR arithmetic. Integer arithmetic is bit-identical on every platform.

**Implicit type coercion errors (5.15):** A number is implicitly coerced from integer to float, losing precision. Eliminated when using VDR arithmetic. Promotion from integer to VDR is explicit and exact.

**Derivation chain opacity (5.16):** A result is wrong and the programmer cannot inspect intermediate values. Eliminated because every row at every step contains every column from every prior step. The final result row is a complete record of the entire derivation.

**Concurrency bugs from shared mutable state (5.17):** Two threads race on a shared context object. Eliminated because rows are independent value arrays. No shared mutable state between evaluation branches.

**Schema migration breakage (5.18):** A data source changes its schema and queries fail silently. Eliminated because PathNotFound carries the failed segment name. The failure is immediate, located, and diagnostic.

### How To Use It

**Python API:**
```python
from prologify import (
    Fact, MountRegistry, JsonDirMount,
    search_full, v, vdr_term,
)

registry = MountRegistry()
registry.register(JsonDirMount("sm", "data/sm"))

result = search_full(registry, [
    Fact("sm.particles.X.charge", [v("Charge")]),
    Fact("gt", [v("Charge"), vdr_term(1, 3, 0)]),
    Fact("sm.particles.X.mass", [v("Mass")]),
])

# result.columns contains X (0), Charge (1), Mass (2)
# Every row contains all three values
for row in result.rows:
    print(result.text_at(row, "X"), result.vdr_at(row, "Charge"))
```

**PLF:**
```
?- sm.particles.X.charge(Charge),
   Charge > (1, 3),
   sm.particles.X.mass(Mass),
   sm.particles.X.name(Name).
```

The result table contains all four columns. Inspect any column at any row. The derivation is in the row.

**Explain command — see the column assignments:**
```
explain 'sm.particles.X.charge(Charge), Charge > (1, 3), sm.particles.X.mass(Mass)'
```

Shows goal types, column bindings, width estimates, and execution order.

### Comparison

| System | Value Visibility Across Steps | Threading Mechanism | Adding a New Value |
|---|---|---|---|
| Prologify | Every prior column visible at every subsequent step | None — columns accumulate in the row | Add one goal. No existing goal changes |
| Prolog | Variables thread through argument positions | Explicit in every intermediate predicate | Thread through every intermediate predicate |
| SQL | Each CTE is a separate namespace | Explicit JOIN or column reference | Modify CTE chain |
| Datalog | Variables bind within one rule body | Each rule is independent | Publish to intermediate relation, re-query |
| Python/Java/Go | Function arguments and local scope | Pass through signatures or shared context | Change intermediate function signatures |
| Haskell/Scala | Monadic bindings or compositions | Type signatures reflect every carried value | Change intermediate type signatures |
| Unix pipes | Each stage sees only stdin from prior stage | None — prior output consumed | Cannot access prior stage output |
| Spreadsheets | Any cell can reference any other cell | Cell address (A1, B2) | Add cell reference — closest analogue |

No other system provides automatic column accumulation across a sequential pipeline of goals where intermediate steps do not declare, receive, or pass through values they do not use.

## 3. Non-Privileged Extension

### What It Is

Every operation available in prologify — built-in arithmetic, VDR transcendentals, experiment-registered computations, user-imported functions — registers in the same dispatch table, desugars through the same operator table, integrates with the same help system, and handles errors the same way. The engine and parser have no special cases for any built-in.

### How It Works

**Function registration:**
All functions register through the same `FunctionRegistry` using the same `RegisteredFunction` descriptor:

```python
# plf/importer.py
class RegisteredFunction:
    plf_name: str           # the name typed in PLF
    module_name: str        # Python module path
    function_name: str      # Python function name
    callable_fn: callable   # resolved callable (lazy)
    args_in: list[dict]     # input argument specs
    args_out: list[dict]    # output argument specs
    is_filter: bool         # True if no output args
    category: str           # help system category
```

Built-in VDR math functions register through the same mechanism as user-imported functions. The REGISTRY list in `plf/stdlib/vdr_math.py` contains registration dicts identical in format to any user-supplied registration file.

**Operator registration:**
All operators desugar to named function calls through the same data-driven operator table:

```python
# plf/operators.py
class OpInfo:
    token_type: int
    symbol: str
    builtin_name: str
    precedence: int
    arity: int
    kind: str  # "infix", "prefix", "postfix"
```

Adding a new operator is adding a row to the table. No parser modification is required.

**Dispatch:**
The engine evaluates builtin goals by looking up the predicate name in the dispatch table. The dispatch path is identical for built-in and imported functions:

1. Read input arguments from the row at column indices.
2. Promote types as needed.
3. Call the registered function.
4. Bind output or filter the row.

The function `pass_registered` in `plf/engine_ext.py` handles all registered function dispatch. The function `dispatch_registered` in `plf/importer.py` converts Terms to Python values and back.

### How To Use It

**Register a function in PLF:**
```
:import vdr.math.number_theory.harmonic as harmonic
?- R = harmonic(100).
```

**Register a function in Python:**
```python
from prologify.plf.importer import FunctionRegistry

fn_registry = FunctionRegistry()
fn_registry.register_from_dict({
    "plf_name": "my_function",
    "module": "mymodule",
    "function": "compute",
    "args_in": [{"name": "x", "type": "vdr"}],
    "args_out": [{"name": "result", "type": "vdr"}],
    "category": "domain",
})
```

**Register from a JSON file:**
```
:stdlib extensions/my_functions.json
```

**Register from an experiment:**
```python
class MyExperiment:
    def register(self):
        return {
            "my_fn": {
                "function": self._compute,
                "args_in": [{"name": "x", "type": "vdr"}],
                "args_out": [{"name": "result", "type": "vdr"}],
            }
        }
```

After registration, the function is callable with the same syntax, same error handling, and same help system integration as any built-in.

**Help auto-generates from registrations:**
```
:help my_function
```

Returns a help entry with argument names, types, and category — auto-generated from the registration dict by `auto_generate_from_registration` in `plf/help_system.py`.

### Comparison

| System | Built-in Operations | User Operations | Same Dispatch? |
|---|---|---|---|
| Prologify | Register in dispatch table | Register in same dispatch table | Yes — identical |
| SWI-Prolog | C implementations in WAM | Prolog clauses interpreted | No — different dispatch paths |
| Python | C implementations (len, print) | Bytecode functions | No — different dispatch |
| SQL | Engine-internal (SUM, COUNT) | CREATE FUNCTION with engine-specific syntax | No — different execution model |
| Java | Language primitives + stdlib | User classes and methods | No — primitives are special |
| Forth | Dictionary words | User-defined dictionary words | Close — same dictionary, but compile-time words differ |
| Smalltalk | Message sends | Message sends | Close — same dispatch, but assignment/return are special |
| OPA/Rego | Go implementations | No user extension mechanism | N/A |

Prologify achieves full non-privilege including operator desugaring, help system integration, and error handling. Forth and Smalltalk achieve close but not complete non-privilege.

## 4. Per-Execution Ephemeral Database

### What It Is

Each query execution creates a temporary database that contains exactly what the derivation has established. The database starts empty, gains columns as goals execute, and is discarded when the query completes. Every column from every step is retained. The database is purpose-built for the derivation. No persistence. No cleanup. No leaked state between queries.

### How It Works

The eval_statement function in `engine/silog_engine.py` starts with a single empty row. For each goal, it passes every current row through the goal evaluator, which returns zero or more extended rows:

```python
def eval_statement(state, start_rows=None):
    current = start_rows or [Row(cols=[Term.init_variable("_")] * state.columns.count())]
    for goal in state.statement.goals:
        next_rows = []
        for row in current:
            produced = evaluate_goal(state, goal, row)
            next_rows.extend(produced)
        current = next_rows
        if not current:
            break
    return current
```

Each row is a fixed-width Term array. Each column corresponds to one variable. The row is the database. At any point during execution, the row contains every binding from every prior step, addressable by column index.

When the query finishes, the row set is the QueryResult. When the next query starts, the row set is empty. No state leaks between queries.

### How To Use It

**Python API — inspect the ephemeral database:**
```python
result = search_full(registry, goals)

# The result IS the ephemeral database, frozen at completion
for row in result.rows:
    # Every column from every goal is here
    x = result.text_at(row, "X")
    charge = result.vdr_at(row, "Charge")
    mass = result.vdr_at(row, "Mass")
    ratio = result.vdr_at(row, "Ratio")
```

**PLF — the result table is the ephemeral database:**
```
?- sm.particles.X.charge(Q), Q > (1, 3), sm.particles.X.mass(M), Ratio = M / Q.

Name:atom  Q:vdr           M:vdr                Ratio:vdr
---------  ----------      --------             ---------
u          (2, 3)          (216, 100000)         ...
c          (2, 3)          (1275, 1000)          ...
t          (2, 3)          (17321, 100)          ...
W          (1, 1)          (80379, 1000)         ...
4 rows
```

Every column is in the table. The derivation is complete and inspectable. The next query starts clean.

### Comparison

| System | Execution State | Inspectable? | Persists? |
|---|---|---|---|
| Prologify | Row set — flat, indexed, all columns retained | Yes — final result is complete record | No — discarded on completion |
| Prolog | Substitution chain in WAM | Partially — requires trace/debug mode | No |
| SQL | Transaction on persistent database | Partially — intermediate results not retained | Yes — operates on persistent database |
| Python | Stack frames + heap objects | Requires debugger | Stack frames destroyed on return |
| Spreadsheets | Cell grid — all cells visible | Yes — all values visible | Yes — persists as spreadsheet state |
| Make/build | Files on disk | Yes — files are inspectable | Yes — files persist |
| Unix pipes | Byte streams between stages | No — prior stage output consumed | No |

The closest analogue is a spreadsheet, where all cells are visible at all times. The difference is that spreadsheets persist their state, while prologify's ephemeral database exists for exactly one query and is discarded without trace.

## 5. Programs as Structured Data

### What It Is

Prologify programs are JSON — typed dictionaries encoding terms, facts, and rules. JSON is the native interchange format of every system. Programs are storable in databases, transmittable over HTTP, generatable by LLMs, and evaluable by the engine without text parsing. PLF text is an alternative serialization that produces the same data structures.

### How It Works

The engine consumes Term, Fact, Rule, and RuleSet objects. These objects can be constructed three ways:

**JSON:**
```json
{
  "name": "charge_query",
  "rules": [{
    "head": "",
    "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "sm.particles.X.charge",
       "args": [{"type": "variable", "variable": "Charge"}]},
      {"predicate": "gt",
       "args": [{"type": "variable", "variable": "Charge"},
                {"type": "vdr", "v": 1, "d": 3, "r": 0}]}
    ]
  }]
}
```

**PLF text:**
```
?- sm.particles.X.charge(Charge), Charge > (1, 3).
```

**Python API:**
```python
from prologify import Fact, v, vdr_term

goals = [
    Fact("sm.particles.X.charge", [v("Charge")]),
    Fact("gt", [v("Charge"), vdr_term(1, 3, 0)]),
]
```

All three produce the same data structures. The engine cannot distinguish which produced its input. The JSON program loader (`programs/program_loader.py`) and the PLF parser (`plf/parser.py`) both output Term, Fact, Rule, and RuleSet objects. The Python API constructs them directly.

### Why This Matters for LLM Generation

JSON is the native structured output format of every LLM. An LLM translating natural language to a prologified query produces a JSON structure with fact predicates, variable bindings, and comparison builtins. The LLM does not need to generate syntactically valid Prolog, SQL, or any other query language with complex parsing rules.

| Error Type | SQL Generation | Prolog Generation | Prologify JSON Generation |
|---|---|---|---|
| Syntax error | Schema names, quoting, dialect-specific syntax | Operator precedence, quoting rules, cut semantics | None — JSON has no ambiguity |
| Import error | Table names, column names | Module paths | Canonical names from fixed vocabulary |
| Type error | Implicit coercions | is/2 vs unification | Automatic VDR promotion |
| Logic error | Subqueries, GROUP BY | Variable scoping | Linear goal chain, inspectable with explain |

### How To Use It

**Load from JSON:**
```python
from prologify.programs.program_loader import load_rule_set

rule_set = load_rule_set("query.json")
```

**Save to JSON:**
```python
from prologify.programs.program_loader import save_rule_set

save_rule_set("query.json", rule_set)
```

**Parse from PLF:**
```python
from prologify.plf.parser import parse_to_rule_set

rule_set, directives, errors = parse_to_rule_set('?- sm.particles.X.charge(Q).')
```

**Execute from any source:**
```python
from prologify import search_full

# All three produce the same result
result = search_full(registry, goals_from_json)
result = search_full(registry, goals_from_plf)
result = search_full(registry, goals_from_python_api)
```

### Comparison

| System | Program Representation | Storable? | LLM-Generatable? | No Parsing Required? |
|---|---|---|---|---|
| Prologify | JSON (typed dictionaries) | Yes — in databases, files, HTTP | Yes — JSON is native LLM output | Yes — load_term constructs directly |
| Lisp/Scheme | S-expressions | Yes — as text | Partially — parenthesis matching errors | No — requires reader |
| SQL | Text strings | Yes — as text | Partially — syntax errors common | No — requires parser |
| Prolog | Edinburgh syntax text | Yes — as text | Poorly — complex syntax | No — requires parser |
| Python | Source text | Yes — as text | Partially — indentation and syntax errors | No — requires compiler |
| GraphQL | Query text | Yes — as text | Partially — schema awareness required | No — requires parser |

Prologify is the only system where the program representation is structured data (JSON) rather than text, eliminating syntax errors in generation entirely.

## The Combination

Each property reinforces the others:

- **Universal addressing** enables data sources to participate in queries. **Accumulated columns** enable those queries to join across sources without threading values. **Non-privileged extension** enables domain-specific operations on the joined data. **The ephemeral database** ensures each query is independent and inspectable. **Programs as data** enable LLMs to generate the queries.

- Remove universal addressing and you lose heterogeneous data composition. Remove accumulated columns and you reintroduce passthrough bugs. Remove non-privileged extension and you create a two-tier system. Remove the ephemeral database and you leak state between queries. Remove programs as data and you lose LLM generation.

No other language or system combines these five properties. Each property individually is either unique to prologify (universal addressing, accumulated columns, ephemeral database) or achieved partially by one or two other systems (non-privileged extension by Forth and Smalltalk; programs as data by Lisp). The combination exists nowhere else.
