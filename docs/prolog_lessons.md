# Prolog Without Prolog: Implementation Lessons from Prologify

## What This Document Covers

This document records the design decisions and engineering lessons learned from
building prologify.py — a system that implements Prolog's reasoning model as
pure data structures and procedural functions in Python. The same approach
applies to any host language. No Prolog syntax, no Prolog runtime, no WAM
(Warren Abstract Machine), and no parser are involved at any stage.

The goal is to give any developer the knowledge to add Prolog-grade reasoning
to their own codebase in their own language, using only structs, arrays, loops,
and two interface functions on a data source.

---

## 1. Prolog's Power Is Three Algorithms

Prolog's value comes from three algorithms that operate on data, not from its
syntax or its runtime.

1. **Unification**: determine whether two terms can be made identical by
   substituting variables.
2. **Backtracking search**: iterate through all possible substitutions that
   satisfy a sequence of goals.
3. **Fixed-point saturation**: derive new facts from rules until no new facts
   appear.

Each of these is a pure data transformation. Each operates on structs and
arrays. Each can be implemented in any language that has structs, arrays, and
loops. The Edinburgh syntax (`?-`, `:-`, uppercase variables, period
terminators) is a text encoding of these algorithms, not a requirement for
using them.

---

## 2. Terms Are Tagged Structs, Not Parsed Text

A Term is a struct with an integer type tag and a set of value fields. The type
tag selects which field holds the active value.

```
Term {
    term_type: int        // Atom=0, Variable=1, Number=2, List=3, Vdr=4
    atom_str: string      // active when term_type == Atom
    variable_name: string // active when term_type == Variable
    number_value: float   // active when term_type == Number
    list_items: Term[]    // active when term_type == List
    vdr_value: VDR        // active when term_type == Vdr
}
```

### Why structs, not unions

Use same-sized structs, not tagged unions. Every Term instance has the same
memory layout regardless of which type it carries. The inactive fields hold
zero values. This costs a few bytes per struct but provides three benefits.

1. **Contiguous arrays.** An array of Terms is a flat contiguous allocation.
   `terms[i]` is a pointer add by a fixed stride, not a vtable dispatch or a
   pointer chase. In C, this is `base + i * sizeof(Term)`. In Zig, a slice of
   Terms is a flat allocation. In Python, the performance benefit is minimal,
   but the consistency benefit remains — every Term has the same fields.

2. **Direct column indexing.** When Terms sit in fixed-width Row arrays, column
   access is O(1) by offset. Row column 4 is `row_base + 4 * stride`. This
   eliminates hash lookups and dictionary access from the inner evaluation
   loop.

3. **Cache friendliness.** Same-sized structs in contiguous arrays produce
   predictable memory access patterns. The CPU prefetcher can anticipate the
   next access. This matters in C, Zig, Rust, and any language that maps
   structs to memory directly.

### Why not use the host language's type system

The Term struct deliberately avoids using the host language's polymorphism,
inheritance, or algebraic data types for dispatch. The type tag is a plain
integer. Dispatch is a chain of if-else comparisons on that integer. This keeps
the implementation portable across languages and avoids coupling the reasoning
engine to the host language's object model.

---

## 3. Variables Are Column Indices, Not Named Bindings

Traditional Prolog implementations maintain an environment of variable bindings
as a dictionary or a linked chain of frames. Each variable lookup walks the
chain to find the current binding. Each new binding extends the chain. This is
the primary source of overhead in Prolog execution.

Prologify eliminates this entirely. During the analysis phase, before any
execution begins, each unique variable name is assigned an integer column
index by the ColumnMap. From that point forward, every operation works with
column indices into a fixed-width Row array.

```
ColumnMap {
    names: string[]    // names[i] is the variable name for column i
    count: int         // number of assigned columns
}

Row {
    cols: Term[]       // cols[i] is the value for column i
}
```

A variable read is `row.cols[column_index]`. A variable write is
`row.cols[column_index] = value`. No hash map, no environment frame, no scope
chain, no substitution walk.

### The substitution walk problem

In traditional Prolog, unifying `X` with `f(Y)` and then `Y` with `a` requires
walking the binding chain from `X` to `f(Y)` to `f(a)`. Deep chains produce
O(n) lookup cost per variable access, where n is the chain depth. The
ColumnMap approach eliminates this problem because every variable has exactly
one storage location that is updated in place. There is no chain.

### Variable detection is not case-based

Edinburgh Prolog uses uppercase first letters to identify variables. This is a
parsing convention of the text syntax. It has no bearing on the reasoning
model. The implementation can use any method to distinguish variables from
literals: an explicit type tag, a prefix character, a separate namespace, or
a flag field on the struct. The type tag integer on the Term struct serves
this purpose directly.

Upper/lower case rules are parsing artifacts of the Prolog language. They do
not help facilitate the reasoning actions. Data is data, code is code. How the
implementation identifies which is which does not matter and can be hidden
behind the data access layer.

---

## 4. Facts and Rules Are Arrays, Not Clauses

A Fact is a predicate string and an array of Term arguments. A Rule is a head
string, a head Fact, and a body array of Facts. A RuleSet is a name and an
array of Rules.

```
Fact {
    predicate: string
    args: Term[]
}

Rule {
    head: string        // empty string for unheaded (query) rules
    head_fact: Fact      // the head as a Fact, for headed (derivation) rules
    body: Fact[]         // the goals to satisfy
}

RuleSet {
    name: string
    rules: Rule[]
}
```

These are flat data containers with no methods. The entire knowledge base is a
list of RuleSets. This representation has immediate practical consequences.

### Programs are data, not text

Because programs are arrays of structs, they can be serialized to any format
that supports nested structures. Prologify uses JSON. The same structures
could be serialized to MessagePack, Protocol Buffers, CBOR, BSON, or any
database row format. Programs can be stored in databases, generated by other
programs, transmitted over networks, and version-controlled as structured data.

The language boundary disappears because the program is data. A Zig program can
generate a RuleSet, serialize it to JSON, and a Python program can load and
execute it. The reasoning engine does not care which language produced the
input.

### No parser required

The elimination of parsing is not a minor convenience. It removes an entire
class of bugs (parse errors, ambiguous grammars, operator precedence issues)
and an entire layer of code (tokenizer, parser, AST builder, AST-to-internal
converter). The JSON loader for prologify.py is 130 lines. A Prolog parser
that handles the same expressiveness would be several thousand lines.

---

## 5. Pattern Matching Is Path Resolution Against Data Mounts

Traditional Prolog matches goals against asserted facts in a global fact
database. Prologify replaces this with path resolution against mounted data
sources.

### The mount interface

Any data source that implements two functions participates in the reasoning
system:

```
resolve(path: string) -> value | PathNotFound
list_children(path: string) -> string[]
```

`resolve` takes a dotted path and returns the value at that location, or a
PathNotFound sentinel if the path does not exist. `list_children` takes a
dotted path and returns the keys available at that position.

### How pattern goals work

A pattern goal like `pctrm.gauge.index.SU3(N)` resolves the dotted path
`pctrm.gauge.index.SU3` against the mount registry. If the path resolves to a
value, that value is bound to the variable `N` at its column index.

A pattern goal with a variable segment like `pctrm.gauge.index.X(N)` calls
`list_children("pctrm.gauge.index")` to get the available keys (`U1`, `SU2`,
`SU3`), then resolves each key path in turn. Each resolution that succeeds
produces a new row with both the key bound to the `X` column and the value
bound to the `N` column.

### Data source independence

The mount system is an adapter pattern. JSON files, directories of JSON files,
SQL tables, REST APIs, class instances, and in-memory dictionaries can all
serve as mounts. Adding a new data source requires implementing two functions.
No changes to the engine, the analysis, or the evaluation loop are needed.

Prologify includes four mount types as reference implementations:

- **JsonFileMount**: a single JSON file loaded into memory.
- **JsonDirMount**: a directory of JSON files, each loaded on first access
  and cached.
- **ClassMount**: a Python class with callable methods.
- **VdrConstantMount**: a mount that exposes mathematical constants as VDR
  values.

### The dotted path notation

The dotted path notation (`pctrm.gauge.index.SU3`) is one valid data access
method. The key requirement is that any access method must support the two
mount interface operations: resolve a specific location, and list children at a
location for enumeration.

SQL column names, REST endpoint segments, filesystem paths, and dictionary key
chains all satisfy this requirement. The specific notation does not matter.
The dotted path notation has practical advantages: it is readable, it maps
naturally to nested JSON structures, and it supports bidirectional editing.

Bidirectional editing means the same path notation serves as both a query
address and a write-back target. A path that reads `pctrm.gauge.index.SU3`
can also be used to set `pctrm.gauge.index.SU3` to a new value. This enables
query-and-edit workflows where a single notation serves both directions,
which eliminates the common problem of having separate read and write
representations for the same data location.

### Open-world semantics

Traditional Prolog has a closed-world assumption: anything not provable from
the asserted facts is considered false. The mount system inverts this. Data
sources are external and independently authoritative. A PathNotFound result
does not mean the fact is false. It means the data source does not contain
that path at this time.

This distinction is carried through the system as a PathNotFound sentinel
with diagnostic information (which mount was queried, what path was
requested, what children were available). Programs can distinguish between
"this value is zero" and "this path does not exist in the data."

The mount registry is expandable with both data and code. New mounts can be
added at runtime. Mounts can wrap remote data sources, databases, or any
service that supports key-value lookup with child enumeration.

---

## 6. Goal Evaluation Is a Waterfall, Not a Resolution Engine

Traditional Prolog uses SLD resolution: each goal triggers a search through
all matching clauses, with unification and backtracking on failure. Prologify
replaces this with a waterfall of evaluation passes.

### The waterfall

Each goal falls through a sequence of passes in order:

1. **Pattern pass**: resolve dotted paths against mounted data. If the goal
   predicate contains dots, attempt path resolution. Variable segments trigger
   enumeration.
2. **Builtin pass**: arithmetic and comparison operators. Predicates like
   `add`, `mul`, `eq`, `lt` are handled by reading argument values from the
   current row, performing the operation, and either binding the result to an
   output column or filtering the row.
3. **Relation pass**: look up derived relations from saturation. If a headed
   rule has derived rows for a relation name matching the goal predicate,
   join against those rows.
4. **Negation pass**: negation-as-failure. If the goal is marked as negated,
   it succeeds when the positive form produces zero results.
5. **Aggregate pass**: aggregation operations (count, sum, min, max) across
   row groups.

Each pass either handles the goal and returns rows, or declines and lets the
next pass try. This is a chain of if-else blocks, not a unification algorithm.

### Early termination

If any goal in the sequence produces zero output rows, the entire statement
evaluation can terminate immediately. No downstream goals need to be
evaluated. This is a natural consequence of the waterfall structure and
provides significant performance improvement when domain knowledge allows
early filtering.

The order of goals matters. Goals that filter aggressively (equality checks,
existence tests) should come before goals that enumerate broadly (variable
path segments that list all children). Goal analysis during the planning
phase can reorder goals to maximize early termination opportunities.

---

## 7. Backtracking Is Nested Iteration Over Row Arrays

The eval_statement function implements backtracking as nested iteration. No
continuations, coroutines, stack unwinding, choice points, or trail structures
are involved.

### The algorithm

```
function eval_statement(goals, start_rows):
    current_rows = start_rows  // typically [one empty row]
    for each goal in goals:
        next_rows = []
        for each row in current_rows:
            produced = evaluate_goal(goal, row)
            append produced to next_rows
        current_rows = next_rows
        if current_rows is empty:
            break  // early termination
    return current_rows
```

For each goal, every current row is passed through the goal evaluator. The
evaluator returns zero or more extended rows. Zero means that input row does
not satisfy the goal — the branch dies. One means the goal produced exactly
one result for that input. More than one means the goal enumerated multiple
possibilities (multiple children at a path position, multiple matching
relation rows).

The "backtracking" that Prolog provides through its cut-and-choice mechanism
is simply the natural behaviour of this iteration. Rows that fail a goal do
not propagate forward. Rows that succeed propagate with their new bindings.
Multiple successes produce multiple rows that propagate independently.

### Why this is simpler than traditional backtracking

Traditional Prolog backtracking maintains a stack of choice points. When a
goal fails, the engine pops the most recent choice point and tries the next
alternative. This requires managing a trail of variable bindings that must be
undone on backtrack.

The row-iteration approach has none of this machinery. Each row is independent.
Each row carries its own complete set of bindings in its column array. There
is no shared mutable state between rows. There is nothing to undo because
nothing is mutated — new rows are created, and failed rows are discarded.

This independence also makes the approach naturally parallelisable. Each row
can be evaluated against the next goal independently of every other row.

---

## 8. Saturation Replaces Forward Chaining

Headed rules (rules with a non-empty head string) derive new relations.
Saturation runs all headed rules repeatedly until no new rows appear.

### The algorithm

```
function run_saturation(state, headed_rules):
    loop:
        before_counts = snapshot_row_counts(state.relations)
        for each rule in headed_rules:
            produced_rows = eval_statement(rule)
            publish_rows_to_relation(rule.head, produced_rows)
        after_counts = snapshot_row_counts(state.relations)
        if before_counts == after_counts:
            break  // fixed point reached
```

This is stratified Datalog. The fixed-point check is a comparison of row
counts before and after each pass. When counts stop changing, all derivable
facts have been derived.

### What saturation eliminates

Traditional Prolog uses `assert` and `retract` to add and remove facts from
the global database at runtime. This creates mutable global state that makes
programs difficult to reason about, test, and debug. The order of assertions
affects the results. Retracting a fact that other derived facts depend on
creates consistency problems.

Saturation eliminates all of this. Derived relations are append-only during
saturation. The fixed-point property guarantees that the final set of derived
facts is deterministic — it does not depend on the order in which rules are
evaluated or the order in which facts are derived.

### Pre-stratification

If the rules have no negation or aggregation across strata, no dependency
analysis is needed at runtime. The rules can be pre-stratified during the
analysis phase and executed in stratum order. For the common case of flat
derivation rules (no recursion through negation), a single pass through all
rules followed by the fixed-point check is sufficient.

---

## 9. The Flow Pipeline Replaces Meta-Interpreters

Traditional Prolog uses meta-interpreters to control execution order, manage
state across queries, and implement procedural workflows. Prologify replaces
this with a linear flow pipeline.

### Sequential derivation chains

The `run_flow` function executes rules in order within a RuleSet. Each rule
can reference columns established by earlier rules. Headed rules publish to
relations that later rules can query. Unheaded rules seal their results into
ResultSets.

```
function run_flow(rule_set):
    columns = new ColumnMap()   // shared across all rules
    relations = []              // derived relations accumulate
    results = []                // sealed ResultSets accumulate

    for each rule in rule_set.rules:
        statement = analyze(rule, columns)
        rows = eval_statement(statement)

        if rule.head is not empty:
            publish_to_relation(rule.head, rows)
        else:
            seal_result(columns, rows) -> results
```

### Accumulated columns

The key departure from Prolog's recursive goal structure is that each step in
the pipeline sees every column from every prior step. The ColumnMap grows
monotonically as new variables appear. A rule at position 5 in the pipeline
can read values established by rules at positions 1 through 4 without passing
arguments or chaining predicates.

This makes the execution trace readable as a sequential log. Each step takes
the full accumulated context as input and produces extended rows as output.
There is no recursive proof tree to traverse. The developer can read the
execution from top to bottom and understand what each step receives and
produces.

### Typed execution pipelines

The `execute_flow` function adds typed orchestration on top of the linear
pipeline: query steps, verification steps, conditional branching, and named
result extraction. These are defined as JSON configuration, not as code.
This allows non-programmers to define multi-step verification and analysis
workflows that execute within the reasoning engine.

---

## 10. Builtins Are Named Functions, Not Special Forms

The predicates `add`, `mul`, `sub`, `div`, `eq`, `neq`, `lt`, `gt`, `lte`,
`gte` are handled in the builtin pass by name dispatch.

### The dispatch pattern

```
function eval_builtin(goal, row):
    name = goal.predicate
    if name == "add":
        a = read_arg(goal, row, 0)
        b = read_arg(goal, row, 1)
        result = a + b
        return bind_arg(goal, row, 2, result)
    if name == "mul":
        ...
    return DECLINE  // not a builtin, let the next pass handle it
```

Adding a new builtin means adding one branch to this function. No operator
overloading, no special syntax, no grammar changes.

### Start with names, add operators later

Languages that support operator overloading can layer it on top of the named
dispatch system. The correct sequence is:

1. Implement all builtins as named function dispatch.
2. Test every builtin thoroughly through the named interface.
3. Add operator overloading as a composition layer for language-level
   expressiveness.

Starting with operator overloading before the named dispatch is correct leads
to bugs that are difficult to diagnose because the operator behaviour and the
reasoning behaviour are entangled.

### VDR arithmetic

Prologify extends the builtin system with VDR (Value, Denominator, Remainder)
exact rational arithmetic. VDR builtins follow the same named dispatch pattern
but promote operands to VDR triples before computing. This demonstrates that
domain-specific arithmetic systems can be integrated into the builtin layer
without modifying the reasoning engine.

---

## 11. Goal Analysis Separates Planning from Execution

Before any goal is evaluated, the analysis phase classifies each goal and
builds a plan struct that records exactly what the evaluator needs to do.

### What analysis produces

For each goal, analysis produces an AnalyzedGoal containing:

- **goal_class**: which waterfall pass handles this goal (Pattern, Builtin,
  Relation, Negation, Aggregate).
- **predicate**: the goal's predicate string.
- **pattern plan**: for pattern goals, the path segments, the position of
  variable and literal segments, and which columns they map to.
- **authored_index**: the original position of the goal in the rule body,
  preserved for diagnostics.

### Why analysis matters

Analysis converts variable names to column indices, identifies which path
segments are variables versus literals, determines whether uppercase path
segments are actual data keys or variable names (by probing the mount), and
orders goals for optimal evaluation.

The critical insight is that analysis must probe the data mount to distinguish
variables from literal keys. The path `pctrm.gauge.index.U1` contains `U1`,
which starts with an uppercase letter. A naive implementation would treat `U1`
as a variable name. The correct behaviour is to call `list_children` on the
mount at that path position. If `U1` is an actual child key, it is a literal.
If it is not, it is a variable. This probe happens once during analysis, not
during every evaluation pass.

### Goal ordering

Analysis can reorder goals within a rule body to maximise early termination.
Goals that filter aggressively should execute before goals that enumerate
broadly. The analysis phase has the information needed to make this decision:
it knows which goals are filters (equality checks with bound variables) and
which are enumerators (pattern goals with variable path segments).

---

## 12. Programs as JSON Enable Cross-Language Interoperability

Because programs are JSON structures, not text syntax, they can be produced and
consumed by any language with a JSON library.

### The program format

```json
{
  "name": "gauge_saturation",
  "rules": [{
    "head": "",
    "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "pctrm.gauge.index.U1",
       "args": [{"type": "variable", "variable": "N1"}]},
      {"predicate": "pctrm.gauge.index.SU2",
       "args": [{"type": "variable", "variable": "N2"}]},
      {"predicate": "pctrm.gauge.index.SU3",
       "args": [{"type": "variable", "variable": "N3"}]},
      {"predicate": "add",
       "args": [{"type": "variable", "variable": "N1"},
                {"type": "variable", "variable": "N2"},
                {"type": "variable", "variable": "Sum12"}]},
      {"predicate": "add",
       "args": [{"type": "variable", "variable": "Sum12"},
                {"type": "variable", "variable": "N3"},
                {"type": "variable", "variable": "Total"}]},
      {"predicate": "pctrm.constants.channel_ceiling",
       "args": [{"type": "variable", "variable": "Ceiling"}]},
      {"predicate": "eq",
       "args": [{"type": "variable", "variable": "Total"},
                {"type": "variable", "variable": "Ceiling"}]}
    ]
  }]
}
```

This program resolves three gauge indices, adds them, and verifies the sum
equals the channel ceiling. It is executable by any implementation that
supports the prologify data structures, regardless of what language that
implementation is written in.

### Cross-language workflow

A Zig game engine generates constraint rules as JSON during compilation. A
Python analysis tool loads and executes those rules against physics data. A
JavaScript dashboard loads the same rules and displays the results in a
browser. The rules are identical across all three. The data structures are
identical. Only the host language differs.

---

## 13. Error Handling Through Return Values, Not Exceptions

Every function in prologify returns errors as values. No exceptions are thrown.
No try/catch blocks appear in the codebase.

### The pattern

Functions that can fail return a tuple of `(result, error)` or use sentinel
values like `PathNotFound` and `None`. The caller checks the return value
immediately after the call.

This pattern has three advantages for a reasoning engine:

1. **Explicit error paths.** Every place a function can fail is visible in the
   code. There are no hidden control flow jumps.
2. **No unwinding.** Exception unwinding interacts badly with the row iteration
   loop. A thrown exception could skip the remaining goals for all rows, not
   just the failing row. Return-value errors affect only the current row.
3. **Portability.** Not all languages have exceptions. C does not. Many
   embedded environments do not. Return-value error handling works everywhere.

---

## 14. The Implementation Recipe

For any language, the implementation requires these components in this order.

### Data structures (implement first)

1. **Term**: a same-sized struct with an integer type tag and value fields for
   each type (Atom, Variable, Number, List, Vdr). All instances have the same
   memory layout.
2. **Fact**: a predicate string and a Term array.
3. **Rule**: a head string, a head Fact, and a body Fact array.
4. **RuleSet**: a name string and a Rule array.
5. **Row**: a fixed-width Term array indexed by column number.
6. **ColumnMap**: a string array of variable names and an integer count. Index
   in the array is the column index.

### Infrastructure (implement second)

7. **Mount interface**: two functions — `resolve(path)` returns a value or
   PathNotFound, `list_children(path)` returns a string array. Implement at
   least one concrete mount (JSON file is the simplest).
8. **Mount registry**: routes dotted path prefixes to the correct mount.
   Strips the mount name prefix before forwarding.
9. **Program loader**: reads JSON (or any structured format) and constructs
   Term, Fact, Rule, and RuleSet instances.

### Analysis (implement third)

10. **Goal classification**: determine which waterfall pass handles each goal
    based on its predicate.
11. **Pattern plan building**: parse dotted path segments, identify variable
    and literal segments by probing the mount, assign column indices.
12. **Statement analysis**: process a Rule body into an ordered sequence of
    AnalyzedGoals with column assignments.

### Execution (implement fourth)

13. **Builtin evaluator**: named dispatch for arithmetic and comparison
    operations.
14. **Pattern evaluator**: path resolution and enumeration against mounts.
15. **eval_statement**: the outer loop that iterates goals over rows.
16. **Saturation**: fixed-point loop over headed rules.
17. **Flow pipeline**: sequential execution of rules within a RuleSet with
    accumulated columns.

### Testing (implement throughout)

18. **Mount tests**: verify resolve and list_children for each mount type.
19. **Analysis tests**: verify column assignment, goal classification, and
    pattern plan building.
20. **Builtin tests**: verify each arithmetic and comparison operation.
21. **Integration tests**: load JSON programs, execute them, verify row counts
    and column values.
22. **Constraint tests**: domain-specific tests that verify the reasoning
    engine produces correct results against real data.

---

## 15. What This Approach Does Not Cover

This approach implements the constructive, forward-reasoning subset of Prolog.
It does not implement:

- **Cut (`!`)**: the cut operator controls Prolog's search strategy by
  preventing backtracking past the cut point. The row-iteration approach does
  not need cut because there is no backtracking stack to cut. Filtering is
  achieved by goals that produce zero rows for unwanted inputs.

- **Assert/retract**: dynamic modification of the fact database at runtime.
  Saturation provides the same capability (deriving new facts) without
  the mutable global state.

- **Difference lists**: a Prolog technique for efficient list construction
  using unification. The row-based approach builds result lists directly
  through array appending.

- **DCG (Definite Clause Grammars)**: Prolog's grammar notation for parsing.
  This approach does not parse text, so DCGs are not applicable.

- **Constraint Logic Programming (CLP)**: solver-based constraint systems
  like CLP(FD) and CLP(R). The builtin evaluator handles arithmetic
  constraints through direct computation, not through propagation and
  domain narrowing.

These omissions are deliberate. Each omitted feature addresses a problem that
either does not arise in the data-driven approach (cut, difference lists) or
is better solved by domain-specific code (CLP, DCG).

---

## 16. Summary

Prolog's reasoning model — pattern matching, backtracking search, and
fixed-point derivation — is not tied to the Prolog language. The model
operates on three data transformations over structs and arrays. Any language
that has structs, arrays, and loops can implement these transformations.

The key design decisions that make this practical:

- Same-sized tagged structs for Terms, enabling contiguous arrays and O(1)
  column access.
- Column indices for variables, eliminating hash lookups and substitution
  walks from the inner loop.
- A mount interface with two functions, enabling any data source to
  participate in reasoning.
- A waterfall of evaluation passes, keeping each pass simple and independent.
- Row iteration for backtracking, eliminating choice points, trails, and
  stack unwinding.
- Fixed-point saturation for derivation, eliminating mutable global state.
- A linear flow pipeline with accumulated columns, making execution traces
  readable.
- JSON programs for cross-language interoperability.
- Return-value error handling for portability and explicit control flow.

The result is a reasoning engine that fits naturally into any host language's
idioms, integrates with any data source, and produces deterministic,
testable results.
