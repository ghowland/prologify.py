# prologify.py

Prolog reasoning as pure data structures for Python 3.8+.

Prologify implements term unification, pattern matching, backtracking search, relation saturation, and constraint evaluation as procedural functions operating on structs and arrays. Data sources mount as JSON files or directories and are accessed through dotted path notation. All arithmetic uses exact integer rationals through VDR (Value, Denominator, Remainder) triples. All raw numbers (float, int, string number) are promoted to VDR on contact with the engine.

Three interfaces are available. The Python API constructs queries from Term, Fact, and Rule objects. The PLF text syntax writes queries, rules, and directives as human-readable text that the parser translates into the same data structures. The web server provides a browser-based interface with data browsing, query editing, charting, experiment management, and function documentation.

The web server, the REPL, the PLF runner, and the Python API all go through the same engine. The web server is a long-session REPL. Any mount can be mounted or unmounted at any time. There is no privileged mode.

## Install

```
pip install prologify
```

Installs prologify and its dependency `vdr-math` for exact rational arithmetic.

For development from source:

```
git clone <repo>
cd prologify.py
pip install -e .
```

## Quick Start (PLF)

```
prologify
```

```
?- :mount sm "prologify/data/sm"
Mounted 'sm' -> prologify/data/sm (directory)

?- sm.particles.Name.charge(Q), Q > (1, 3).

Name:atom  Q:vdr
---------  ----------
u          (2, 3)  (0.6667)
c          (2, 3)  (0.6667)
t          (2, 3)  (0.6667)
3 rows
```

## Quick Start (Python API)

```python
from prologify import (
    Fact, MountRegistry, JsonDirMount,
    search_full, ask, count, query,
    v, atom, num, vdr_term,
)

registry = MountRegistry()
registry.register(JsonDirMount("sm", "prologify/data/sm"))

result = search_full(registry, [
    Fact("sm.particles.Name.charge", [vdr_term(2, 3, 0)]),
])
for row in result.rows:
    print(row.cols[result.col("Name")].atom_str)
```

## Quick Start (Dotted Object Access)

```python
from prologify import mount_as_object

sm = mount_as_object("prologify/data/sm")
print(sm.particles.electron.mass)        # VDR value
print(sm.particles.electron.charge)      # VDR value
print(sm.particles._children()[:5])      # list of particle names
```

VDR dicts in the JSON data auto-construct VDR objects. Lists return `_ListProxy` objects that support indexed access and iteration.

## Example Program

The file `example.plf` demonstrates the full query and reasoning system against the included Standard Model and PCTRM physics data. Run it with:

```
prologify run example.plf
```

The program executes 10 sections in sequence:

1. **Mount data** — registers the Standard Model particle data and PCTRM gauge structure data as queryable sources.

2. **Enumerate and filter** — lists all 17 particles with their charges, then filters to particles with charge > 1/3 (W, u, c, t) and particles with charge exactly -1/3 (d, s, b).

3. **Multi-field join** — reads charge and mass from the same particle record using a shared variable. Combines a mass filter (> 1 GeV) with a charge filter (> 0) to find the 3 heavy positively-charged particles (W, c, t).

4. **Exact arithmetic** — computes 1/3 + 1/6 = 1/2 and (1/3) × 6 - 1 = 1 with zero floating-point error. Converts the decimal 3.14 to VDR(157, 50) at parse time.

5. **Transcendental functions** — computes sqrt(2) via 10 Newton iterations and pi via the Machin formula, both as exact VDR rationals.

6. **Constraint verification** — verifies the gauge index sum 1 + 2 + 3 = 6 and the anomaly cancellation identity Qe + 3Qu + 3Qd = 0, both in exact rational arithmetic with no tolerance.

7. **Tolerance checking** — confirms that two values (0.100 and 0.099) are within a tolerance of 0.01 using exact VDR comparison.

8. **Derived relations** — defines a `heavy` relation (particles with mass > 1 GeV, 7 results) and a `charged_fermion` relation (spin-1/2 particles with nonzero charge, 9 results) using headed rules and Datalog saturation.

9. **PCTRM data** — reads the gauge cost distribution across U(1), SU(2), and SU(3) from the PCTRM model data.

10. **Self-join** — compares all pairs of heavy particles to find the 21 ordered pairs where particle A is heavier than particle B, demonstrating variable-scoped cross-product with filtering.

## PLF Syntax

PLF is a text syntax for writing queries, rules, and directives. It is not a programming language. The parser translates PLF text into the same Term, Fact, Rule, and RuleSet data structures the engine executes.

```
% Mount data
:mount sm "prologify/data/sm"
:mount pctrm "prologify/data/pctrm"

% Query with comparison
?- sm.particles.Name.charge(Q), Q > (1, 3).

% Derive a relation
heavy(Name, Mass) :- sm.particles.Name.mass(Mass), Mass > (1, 1).

% Query the derived relation
?- heavy(Name, Mass).

% Assignment with expression
?- A = (1, 3), B = (1, 6), Sum = A + B.

% Function call
?- R = sqrt((2, 1), 10).
```

Comments begin with `%` and extend to the end of the line.

Decimals are converted to exact VDR at parse time. The text `3.14` becomes `VDR(157, 50)`. No floating-point value is ever created.

All operators desugar to named builtin calls: `+` to `add`, `>` to `gt`, `**` to `vdr_pow`, `~=` to `vdr_within_tolerance`.

### Parser Details

The tokenizer (`plf/tokenizer.py`) produces a flat token stream. Token types span constants 0-84 in groups: literals (0-17), operators (30-50), directives (60-74), keywords (80-84). The directive range covers DIR_MOUNT (60) through DIR_EXPERIMENT (74), including DIR_OUTPUT (73).

Unquoted paths in directives are supported. The directive `:mount sm data/sm` tokenizes `data/sm` as three tokens (IDENT, OP_SLASH, IDENT). The parser joins slash-separated ident sequences into a single path string.

The expression parser uses precedence climbing. Precedence levels: `**` at 2, `* / % // . @` at 3, `+ -` at 4, comparisons at 5, `=` at 6. Lower numbers bind tighter.

### Extended Operators

The parser supports extended operators through `math_desugar.py`: absolute value `|X|`, factorial `N!`, vector norm `||V||`, matrix transpose `M'`, range expressions `I in 1..100`, chained comparisons `A < X < B`, conditional expressions, and aggregation operators `sum` and `prod`.

### Aliases

Greek letter aliases provide bidirectional substitution between Unicode symbols and ASCII names. The alias system loads from `aliases.py` and applies during REPL input processing.

### Units

Unit annotations attach display metadata to values. The unit system parses `[unit]` annotations from PLF text and carries them through to formatted output headers.

Full reference: [docs/plf.md](docs/plf.md)

## REPL

The interactive REPL executes PLF syntax with accumulated session state. Mounts, imports, derived relations, and aliases persist across commands. The REPL state (`ReplState`) holds the mount registry, headed rules, saturated relations, imports, aliases, last result, input history, rule count, and saturation flag.

```
prologify
```

### Directives

| Directive | Description |
|-----------|-------------|
| `:mount <name> <path>` | Mount a data source (directory, file, vdr_constants, or class) |
| `:unmount <name>` | Remove a mount |
| `:mounts` | List all mounted sources |
| `:inspect <dotted.path>` | Resolve and print a value |
| `:list <dotted.path>` | List children at a path |
| `:set <path> <value>` | Write a value into a mount |
| `:import <module.fn> as <name>` | Import a Python function as a PLF builtin |
| `:stdlib <source>` | Load a function registration file |
| `:load <filename.plf>` | Load and execute a PLF file |
| `:save <filename.plf>` | Save session rules and mounts to a PLF file |
| `:alias <symbol> <name>` | Register a bidirectional alias |
| `:help [topic]` | Show help for a topic |
| `:help ? <keyword>` | Search help entries |
| `:output <name> <var> <desc>` | Store computed value as experiment output with provenance |
| `:quit` | Exit the REPL |

Queries start with `?-`. Headed rules use `:-`. The `explain` command shows how the engine will analyze and execute a goal list, displaying goal ordering, column assignments, bound variable propagation, and the full evaluation plan from `silog_analysis.py`.

```
?- :help sqrt
?- explain 'sm.particles.X.charge(Q), Q > (1, 3)'
```

### Explain Command

`explain` is a REPL-only interactive command. It is not a PLF directive and cannot be used in `.plf` files. It shows the engine's analysis and execution plan for a goal list or headed rule before running it.

```
prologify
```

```
?- :mount sm "prologify/data/sm"
Mounted 'sm' -> prologify/data/sm (directory)

?- explain sm.particles.Name.charge(Q), Q > (1, 3)

  Rule Analysis:

  Head:   (none -- unheaded query)
  Type:   Query -- returns rows directly

  Goal 1: sm.particles.Name.charge
    Type:     Pattern
    Mount:    sm
    Path:     sm -> particles -> [Name: enumerate 17 keys] -> charge
    Binds:    Name (column 0), Q (column 1)
    Width:    17 (one row per key)

  Goal 2: gt
    Type:     Builtin
    Builtin:  gt (>)
    Uses:     Q (column 1)
    Effect:   Filter -- keeps or drops rows

  Execution Order (after optimisation):
    1. Goal 1 -- Pattern (width 17 (one row per key))
    2. Goal 2 -- Builtin (width 1 (filter or compute))

  Columns at completion: Name, Q

?- explain heavy(Name, Mass) :- sm.particles.Name.mass(Mass), Mass > (1, 1)

  Rule Analysis:

  Head:   heavy(Name, Mass)
  Type:   Headed rule -- publishes to relation 'heavy'
  Layer:  0

  Goal 1: sm.particles.Name.mass
    Type:     Pattern
    Mount:    sm
    Path:     sm -> particles -> [Name: enumerate 17 keys] -> mass
    Binds:    Name (column 0), Mass (column 1)
    Width:    17 (one row per key)

  Goal 2: gt
    Type:     Builtin
    Builtin:  gt (>)
    Uses:     Mass (column 1)
    Effect:   Filter -- keeps or drops rows

  Execution Order (after optimisation):
    1. Goal 1 -- Pattern (width 17 (one row per key))
    2. Goal 2 -- Builtin (width 1 (filter or compute))

  Columns at completion: Name, Mass
  Projection: Name, Mass -> relation 'heavy'
```

The explain command works in the REPL and in the web server's PLF input bar. It does not work in `.plf` files because the parser does not recognise it as a keyword — the REPL and server intercept the `explain` prefix before the input reaches the parser.

### Experiment Directives

Experiment directives are available when an experiment directory is mounted:

| Directive | Description |
|-----------|-------------|
| `:experiment mount <path>` | Mount an experiments directory |
| `:experiment list` | List all experiments with status |
| `:experiment run <name>` | Run one experiment |
| `:experiment runall` | Run all in dependency order |
| `:experiment create <name>` | Create from template |
| `:experiment load <name>` | Load experiment module and register functions |
| `:experiment loadall` | Load all experiment modules |
| `:experiment report <name>` | Display saved output |
| `:experiment stale` | List experiments with stale outputs |
| `:experiment deps <name>` | Show dependency tree |
| `:experiment program <name>` | Run an ordered program |

Full reference: [docs/repl.md](docs/repl.md)

## Core Concepts

### Terms

A Term is the atomic unit. Each term has an integer type tag (`TermType`) and one active value field. All Term instances have the same memory layout.

| Type | Description | JSON | PLF |
|------|-------------|------|-----|
| Atom | String literal | `{"type": "atom", "atom": "sword"}` | `"sword"` |
| Variable | Bindable name | `{"type": "variable", "variable": "X"}` | `X` or `?X` |
| Number | Numeric value | `{"type": "number", "number": 42}` | `42` |
| List | List of terms | `{"type": "list", "items": [...]}` | `[1, 2, 3]` |
| Vdr | Exact rational | `{"type": "vdr", "v": 13, "d": 264, "r": 0}` | `(13, 264)` |
| VdrVec | VDR vector | `{"type": "vdr_vec", "elements": [...]}` | `vec[1, 2, 3]` |
| VdrMat | VDR matrix | `{"type": "vdr_mat", "rows": [...]}` | `mat[[1,2],[3,4]]` |

All raw numbers are promoted to VDR. A raw float, int, or string number becomes a VDR triple. Number terms auto-promote to VDR when used in any arithmetic or comparison operation. The engine function `term_test_equals` performs cross-type Number/VDR promotion for equality checks, so `VDR(2,4)` equals `VDR(1,2)`.

### Data Mounts

Data sources register by name in a `MountRegistry`. The first segment of a dotted path routes to the mount. The remaining segments pass to the mount's `resolve_path` method. Any source that implements `resolve_path(segments)` and `list_children(segments)` participates in the reasoning system.

A mount is top-level only. The experiments directory is a mount. Individual experiments within that directory are not separate mounts.

| Mount Type | Backing | Use Case |
|------------|---------|----------|
| JsonFileMount | Single JSON file | Small datasets, config |
| JsonDirMount | Directory of JSON files | Structured data collections |
| ClassMount | Python callables | APIs, computed data, databases |
| VdrConstantMount | vdr-math Q335 constants | Transcendental values (pi, e, zeta) at 100+ digit precision |
| VdrDataMount | vdr-math dataset | ~630 physical and mathematical constants |
| ExperimentMount | Experiment directories | Input/output data with status and provenance |

Path `pctrm.gauge.cost.SU3` loads `data/pctrm/gauge.json` and walks to `cost.SU3`. Path `sm.particles.electron.mass` loads `data/sm/particles.json` and walks to `electron.mass`. A path that fails returns a `PathNotFound` sentinel carrying the requested path, resolved depth, resolved path, failed segment, and a list of paths tried.

#### MountProxy

`MountProxy` wraps a `MountRegistry` for dotted Python attribute access. VDR dicts auto-construct VDR objects. Lists return `_ListProxy` objects.

```python
data = MountProxy(registry, "pctrm")
data.gauge.cost.SU3        # returns VDR object
data.gauge.cost._children() # returns ["U1", "SU2", "SU3"]
data.gauge.cost._value()    # raw value
data.gauge.cost._path_str() # "pctrm.gauge.cost"
data.gauge.cost._set(val)   # write value
```

The `mount_as_object(path, mount_name=None)` function creates a MountProxy wrapping a JSON file or directory.

#### Path Fallback

Mount paths resolve through a 3-step fallback system in `mount/path_fallback.py`:

1. **CWD** — the path is checked relative to the current working directory
2. **CWD/prologify** — the path is checked relative to a `prologify` subdirectory of CWD
3. **Package install** — the path is checked relative to the installed prologify package directory

This allows `prologify run example.plf` to work from any directory. The `PathNotFound` sentinel carries a list of all paths tried for diagnostic output. `resolve_mount_path(user_path)` returns `(resolved_path, None)` on success, `(None, tried_list)` on failure.

### Pattern Goals

A dotted predicate with variable segments enumerates all matching keys. Literal segments resolve directly. The first character of each path segment determines whether it is a variable (A-Z) or a literal (lowercase, digit, or underscore).

| PLF | JSON predicate | Behaviour |
|-----|---------------|-----------|
| `store.items.X.price(P)` | `"store.items.X.price"` | Enumerate items, bind price |
| `store.items.0.price(P)` | `"store.items.0.price"` | Resolve one item |
| `store.items.X.price(50)` | with literal arg | Filter by value |

The analysis phase builds a `PatternPlan` for each pattern goal. The plan records the mount name, the enumeration variable position (`record_segment_index`), the column index for the enumeration variable, tail steps below the record level, the leaf kind, and the available keys at the enumeration position. `PatternTemplate` objects record how to reconstruct grounded paths from query results.

### Builtins

| Operation | PLF operator | Named form |
|-----------|-------------|------------|
| Equality | `A == B` | `eq(A, B)` |
| Inequality | `A != B` | `neq(A, B)` |
| Less than | `A < B` | `lt(A, B)` |
| Greater than | `A > B` | `gt(A, B)` |
| Less or equal | `A <= B` | `lte(A, B)` |
| Greater or equal | `A >= B` | `gte(A, B)` |
| Addition | `Sum = A + B` | `add(A, B, Sum)` |
| Subtraction | `Diff = A - B` | `sub(A, B, Diff)` |
| Multiplication | `P = A * B` | `mul(A, B, P)` |
| Division | `Q = A / B` | `div(A, B, Q)` |
| Modulo | `R = A % B` | `mod(A, B, R)` |
| Exponentiation | `R = X ** 3` | `vdr_pow(X, 3, R)` |
| Assignment | `X = 42` | `set(X, 42)` |
| Approx equal | `A ~= B @ T` | `vdr_within_tolerance(A, B, T)` |

When either operand is VDR, both are promoted to VDR and the operation executes in exact rational arithmetic. The `vdr_builtins.py` module handles promotion and delegates to vdr-math.

### Negation

```
!visited(X)                 % keep row if X is not in visited relation
```

All variables must be bound before the negation goal. Negation is stratified: the engine evaluates negated goals only after all positive goals that bind their variables. The `layer_rules` function in `silog_analysis.py` performs max-propagation layering across all statements and returns False on cycle detection.

### Waterfall Evaluator

The engine evaluates each goal through a five-pass waterfall:

1. **Pattern pass** (`pass_pattern`) — resolve dotted paths against the mount registry, enumerate variable segments using `PatternPlan`, bind leaf values via `unify_leaf_and_emit` (unbound variables bind, bound variables test equality)
2. **Builtin pass** (`pass_builtin`) — evaluate comparison and arithmetic operations, dispatch VDR builtins
3. **Relation pass** (`pass_relation`) — look up rows in saturated relations, or dispatch registered functions via `pass_registered` from `engine_ext.py`
4. **Negation pass** (`pass_negation`) — filter rows where negated goals succeed
5. **Aggregate pass** (`pass_aggregate`) — compute count/sum/min/max over result sets

The runtime context uses `EvalState` (carrying columns, statement, registry, relations, templates, and function registry) and `Staged` (temporary bindings within a goal pass, using fixed-size parallel arrays with mark/rewind for backtracking).

#### Goal Analysis and Ordering

Goal analysis (`silog_analysis.py`) runs once per statement before evaluation. The `ColumnMap` tracks which variables are bound at each point, assigning column indices on first encounter. Each goal becomes an `AnalyzedGoal` carrying its classification (`GoalClass`), predicate, segments, column mappings, builtin operation, relation name, arguments, and execution plan.

The `order_goals` function uses greedy reordering by width to maximise binding propagation. Goals that bind the most variables run first. Goals that require bound inputs (builtins, negations) run after the goals that bind their variables. The result is an `AnalyzedStatement` with ordered goals, head projection mappings, and layer assignment.

### Saturation

Headed rules publish rows into named `Relation` objects. The saturation engine (`silog_saturation.py`) iterates all headed rules until no new rows appear. This implements stratified Datalog with semi-naive evaluation: each `Relation` tracks a `window_lo` index so only new rows from the previous iteration are processed, avoiding redundant re-processing of old rows.

```
% PLF transitive closure
reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To).
reachable(From, To) :- reachable(From, Mid), reachable(Mid, To).
?- reachable("a", To).
```

The `publish_head` function projects head arguments into the named relation with deduplication via hash set. `snapshot_counts` and `advance_windows` manage the semi-naive window between iterations. `run_saturation` accepts an optional `existing_relations` list for incremental saturation.

### Flow Chains

A RuleSet with multiple rules executes as a sequential derivation chain via `run_flow` / `run_flow_rule_set` in `silog_query.py`. Each step sees all columns from prior steps. Headed rules publish to relations. Unheaded rules seal into `ResultSet` objects.

`ResultSet` extends `QueryResult` with `PatternTemplate` objects. The `path_of(row, template_index)` method reconstructs grounded dotted paths from template patterns with row values substituted.

`FlowResult` holds a list of `ResultSet` objects, one per unheaded statement. The typed execution pipeline in `silog_flow.py` returns `FlowItemResult` objects with kind (`"none"`, `"query"`, `"gate"`, `"operation"`, `"format"`), name, result, pass_val, number, and formatted lines.

### Registered Functions

Python functions register as PLF builtins through the stdlib system. The `FunctionRegistry` in `plf/importer.py` holds `RegisteredFunction` objects, each carrying the PLF name, Python module and function path, resolved callable (lazy-loaded), input/output argument type specs, and category.

VDR math functions load automatically on startup via `stdlib_loader.py`, which reads the `REGISTRY` list from `plf/stdlib/vdr_math.py`. User functions register through `:import` or `:stdlib`.

```
:import vdr.math.number_theory.harmonic as harmonic
?- R = harmonic(100).
```

The `dispatch_registered` function in `importer.py` converts Term arguments to Python values based on type specs, calls the function, and converts the result back to Term. Filters (functions with no output args) return True/False.

The `pass_registered` function in `engine_ext.py` connects the engine's goal dispatch to the `FunctionRegistry`. When a goal predicate matches a registered function name, the engine collects input arguments, dispatches through the registry, and handles output binding or filtering. The `EvalState` carries an `fn_registry` field that the engine checks during relation pass.

The help system (`plf/help_system.py`) auto-generates help entries from stdlib registration dicts via `auto_generate_from_registration`.

### JSON Program Serialization

The `programs/program_loader.py` module provides JSON serialization for Term, Fact, Rule, and RuleSet objects. `load_rule_set(file_path)` reads a JSON program file. `save_rule_set(file_path, rule_set)` writes one. Each Term serializes as a dict with a `type` field. These are the same data structures the engine executes.

## VDR Arithmetic

All arithmetic defaults to exact integer rationals. Number terms auto-promote to VDR when mixed with VDR operands. All raw numbers entering the engine become VDR.

```
?- A = (1, 3), B = (1, 6), Sum = A + B.
% Sum is (1, 2) — exactly 0.5, no float noise
```

VDR builtins include `sqrt`, `sin`, `cos`, `ln`, `exp`, `arctan`, `pi`, `zeta`, `harmonic`, `totient`, `gcd`, `lcm`, `factorial`, `binom`, `catalan`, plus `det`, `inv`, `solve`, `dot`, `norm_sq`, `trace`, `rank`, `rref` for linear algebra, plus construction, decomposition, `normalize`, `rebase`, `to_float`, `to_decimal`, `abs`, `neg`, `floordiv_reduce`, `transpose`, and `vdr_is_closed` for tolerance checking.

Transcendental constants at Q335 precision (100+ correct digits) are available through the `vdr_constants` mount (~20 constants: pi, e, sqrt2, etc.). The `VdrDataMount` provides access to approximately 630 physical and mathematical constants from the vdr-math dataset.

Display format shows the exact rational first, with the lossy float in parentheses:

```
(13, 264)  (0.04924242424242424)
(1, 2)  (0.5)
```

## Experiments

The experiment system manages computational experiments as self-contained directories. Each experiment has an input file with VDR data, a computation module (Python class or PLF file), and a generated output file with provenance tracking.

### Directory Structure

```
experiments/
  example_anomaly/
    input.json          % Input data with VDR values, metadata, imports
    experiment.py       % Python computation class (or experiment.plf)
    output.json         % Generated output with provenance chains
```

### Input Format

The `input.json` file supports three value formats:

```json
{
  "metadata": {
    "description": "Anomaly cancellation check",
    "dependencies": []
  },
  "data": {
    "charge_e": {"value": {"v": -1, "d": 1}, "unit": "e", "source": "PDG 2024"},
    "pi_approx": {"value": [355, 113]},
    "count": {"value": 42}
  },
  "import": {
    "alpha": {"source": "vdr", "key": "fine_structure_constant"},
    "total_prev": {"experiment": "previous_step", "key": "total"}
  }
}
```

Values can be VDR dicts (`{"v": V, "d": D}`), two-element arrays (`[V, D]`), or plain numbers. The `parse_value_field` function in `experiment_mount.py` handles all three. The import section pulls values from the vdr-math constant dataset or from other experiments' outputs.

### Provenance Tracking

Every output value carries a provenance chain recording which input values contributed to its computation. The experiment runner wraps input data in a `TrackingDict` — a dict subclass that records every `__getitem__` and `get` access. The `accessed_keys()` method returns the set of keys that were read. Output values are stored in `output.json` with their provenance chains.

### Dependency DAG

Experiments can depend on other experiments through the `import` section and the `metadata.dependencies` field. The `run_all` function computes a topological sort of the dependency graph and runs experiments in the correct order. Stale detection uses `compute_input_hash` (SHA-256 of input.json) to compare against the hash stored in output.json.

### PLF Experiments

Experiments can use PLF files instead of Python classes. A PLF experiment file uses `:output` directives to store computed values:

```
?- A = (1, 3), B = (1, 6), Sum = A + B.
:output sum Sum "Exact fraction sum"
```

### ExperimentMount Paths

The ExperimentMount resolves dotted paths into experiment data:

- `experiment.{name}.input.{key}` — input data value (VDR dict)
- `experiment.{name}.input.{key}.unit` — unit string
- `experiment.{name}.input.{key}.source` — source string
- `experiment.{name}.output.{key}` — output result value
- `experiment.{name}.output.{key}.provenance` — provenance list
- `experiment.{name}.metadata.{field}` — metadata fields
- `experiment.{name}.status` — `"pending"`, `"done"`, or `"stale"`
- `experiment.{name}.import.{key}` — import spec

### Run the Built-in Example

```
prologify experiment run example_anomaly --dir prologify/experiments
```

Output:

```
  Anomaly Cancellation Check
  Qe       = [-1, 1, 0]
  3*Qu     = [2, 1, 0]
  3*Qd     = [-1, 1, 0]
  Total    = [0, 1, 0]
  Verified = PASS
```

### CLI Commands

```
prologify experiment list                              # List experiments with status
prologify experiment run <name>                        # Run one experiment
prologify experiment runall                            # Run all in dependency order
prologify experiment create <name>                     # Create from template
prologify experiment report <name>                     # Display saved output
prologify experiment program <name>                    # Run an ordered program
```

Use `--dir <path>` to specify the experiments directory (default: `experiments`).

Full reference: [docs/experiments.md](docs/experiments.md)

### Run-Once Mode

Run-once mode executes an experiment file directly without a directory structure. Any experiment type works: `.json`, `.plf`, or `.py`. Input data is optional. Output goes to stdout unless `--output` specifies a path.

```
prologify experiment run-once <experiment.json|.plf|.py> [input.json] [--output results.json]
```

#### JSON experiment (LLM-friendly)

The JSON format encodes the same Term/Fact/Rule data structures the engine uses. An LLM can produce this file without understanding PLF syntax. The `directives` list mounts data sources. The `outputs` list declares which result variables to extract.

```json
{
  "name": "charge_sum",
  "directives": [
    {"type": "mount", "args": ["sm", "data/sm"]}
  ],
  "rules": [
    {
      "head": "",
      "head_fact": {"predicate": "", "args": []},
      "body": [
        {"predicate": "sm.particles.electron.charge", "args": [{"type": "variable", "variable": "Qe"}]},
        {"predicate": "sm.particles.u.charge", "args": [{"type": "variable", "variable": "Qu"}]},
        {"predicate": "sm.particles.u.color_multiplicity", "args": [{"type": "variable", "variable": "Nc"}]},
        {"predicate": "mul", "args": [{"type": "variable", "variable": "Qu"}, {"type": "variable", "variable": "Nc"}, {"type": "variable", "variable": "QuNc"}]},
        {"predicate": "add", "args": [{"type": "variable", "variable": "Qe"}, {"type": "variable", "variable": "QuNc"}, {"type": "variable", "variable": "Total"}]}
      ]
    }
  ],
  "outputs": [
    {"name": "qe", "variable": "Qe", "description": "Electron charge"},
    {"name": "qu_nc", "variable": "QuNc", "description": "Up quark charge times color multiplicity"},
    {"name": "total", "variable": "Total", "description": "Qe + Nc*Qu partial sum"}
  ]
}
```

Run it:

```
$ prologify experiment run-once experiment.json
  experiment
  qe           = VDR: [-1, 1, 0]  (-1.0)
  qu_nc        = VDR: [2, 1, 0]  (2.0)
  total        = VDR: [1, 1, 0]  (1.0)
```

Save results to a file:

```
$ prologify experiment run-once experiment.json --output results.json
$ cat results.json
{
  "duration_ms": 28,
  "results": {
    "qe": {"v": -1, "d": 1, "r": 0, "float": -1.0},
    "qu_nc": {"v": 2, "d": 1, "r": 0, "float": 2.0},
    "total": {"v": 1, "d": 1, "r": 0, "float": 1.0}
  }
}
```

#### PLF experiment

Any `.plf` file runs directly. It has full access to mounts, directives, headed rules, and queries:

```
$ prologify experiment run-once examples/my_query.plf
Mounted 'sm' -> prologify/data/sm (directory)
Rule: heavy(Name, Mass)
Name:atom  Mass:vdr
---------  ------------------------------
H          [125100, 1000, 0]  (125.1)
...
7 rows
```

#### Python experiment

A `.py` file must contain a class with a `compute(data)` method. The method receives a dict of input values (VDR objects) and returns a dict of results:

```python
class GaugeSum:
    def compute(self, data):
        total = data["n1"] + data["n2"] + data["n3"]
        return {"total": total, "verified": "PASS" if total == 6 else "FAIL"}
```

```
$ prologify experiment run-once my_calc.py my_input.json --output out.json
  my_calc
  total        = [6, 1, 0]
  verified     = PASS
```

#### JSON experiment format reference

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | Experiment name |
| `rules` | list | yes | List of Rule objects (same format as `program_loader.py`) |
| `outputs` | list | no | Output variable extraction specs |
| `directives` | list | no | Mount and import directives to execute before rules |

Each output spec: `{"name": "key_name", "variable": "ColumnVar", "description": "text"}`.

Each directive: `{"type": "mount", "args": ["name", "path"]}`. Supported types: `mount`, `vdr_constants`, `vdr_data`.

Run-once is a full Prologify system. The experiment can mount anything a normal PLF or JSON program can. The only missing feature compared to the REPL is `explain`, which is REPL-only.

## Web Server

The web server provides a browser-based interface to the complete prologify system. The server uses Datastar v1.0.5 for backend-driven SSE reactivity, Tailwind CSS for styling, and ECharts for charts. Three CDN script tags at page load. No npm, no build step, no bundler.

```
prologify serve
```

Open `http://localhost:8080` to access:

**Data Browser** — expandable tree view of all mounted data with inline VDR values, search across all mounts, and inline editing. Branch nodes show child counts. Leaf nodes display VDR values with both rational and float representations. The edit form accepts VDR tuples `(V, D)` and plain numbers.

**Mount Sidebar** — discovered data directories appear as toggle buttons (on/off). The server scans the `data/` directory via `state.discover_available_mounts()` and returns `(name, path, is_active)` tuples. Active mounts show a green indicator and can be toggled off. Inactive mounts show a gray indicator and can be toggled on. Custom mounts (added via the manual form or PLF directives) appear in a separate section with unmount buttons. The manual mount form stays at the bottom. The `/api/toggle-mount` and `/api/discover-mounts` endpoints handle these operations.

**Query Editor** — PLF text editor and point-and-click query builder. The text mode accepts any PLF query or directive. The builder mode provides dropdowns for mount, collection, variable, field, and filter operator, constructing goals visually. Results display in sortable tables with column headers that toggle sort direction. CSV and JSON export buttons download the current result set.

**Charts** — ECharts visualization of query results. Bar, line, scatter, and pie chart types. X and Y axis column selectors. The Y axis defaults to the second column. Charts render in a container below the result table. The chart configuration panel appears automatically after each query. See the Charts Pattern section below for implementation details.

**Experiment Manager** — list, create, run, and inspect experiments. The list view shows experiment names with status badges (done, stale, pending) and descriptions. The detail view shows a two-column layout with inputs on the left and outputs on the right, including VDR values, units, sources, notes, and provenance chains. The create form generates a new experiment directory from a template.

**Function Registry** — browse all registered PLF functions grouped by category. Each function shows its signature with argument names and return type. Search filters functions by name. The detail view shows help documentation and a try-it form that constructs and executes a query with the function.

**Help Viewer** — searchable documentation for all syntax, operators, builtins, and functions. Categories expand to show individual entries. Each entry displays syntax, description, arguments, return type, examples, notes, and related topics.

**PLF Input Bar** — always-visible text input at the bottom of the page for direct PLF queries and directives. Ctrl+Enter or Cmd+Enter submits the input. Directives like `:mount` execute through the REPL handler and update the mount list immediately.

### Server Architecture

The server uses Python's `http.server` from the standard library. All dynamic content is delivered through SSE events using the Datastar v1.0.5 protocol.

#### SSE Module

The `server/sse.py` module provides four functions:

| Function | Purpose |
|----------|---------|
| `patch_elements(html, merge_mode="outer")` | Patch HTML into the DOM. Default mode is `outer` (replaces element by ID match) |
| `patch_signals(signals_dict)` | Update reactive signal values on the client |
| `execute_script(js_code)` | Execute JavaScript via self-removing script tag appended to body |
| `remove_elements(css_selector)` | Remove an element by CSS selector |

Datastar v1.0.5 supports exactly two SSE event types: `datastar-patch-elements` and `datastar-patch-signals`. There is no `datastar-execute-script` event in v1.0.5. That event existed in older versions and was removed.

Script execution uses `patch-elements` with `mode append` and `selector body`, injecting a `<script data-effect="el.remove()">` tag. The `data-effect="el.remove()"` attribute causes Datastar to remove the script element after it executes. Without this attribute, duplicate script tags accumulate in the DOM. Any `</script>` in the JavaScript code is escaped to `<\/script>`.

Element removal uses `patch-elements` with `mode remove` and a CSS selector. The selector is a CSS selector string (include the `#` for IDs).

The default merge mode is `outer`, not `morph`. The `morph` mode is not valid in Datastar v1.0.5.

#### Datastar Attributes

The HTML layout uses Datastar v1.0.5 attributes for reactivity:

| Attribute | Purpose |
|-----------|---------|
| `data-signals:name="value"` | Declare a reactive signal (key form) |
| `data-bind="signalName"` | Two-way binding between input and signal (quoted value form) |
| `data-on:event="expression"` | Attach event listener, e.g. `data-on:click="@post('/api/mount')"` |
| `data-show="expression"` | Show/hide element based on signal value |
| `data-text="expression"` | Set element text content from signal |
| `data-class:classname="expression"` | Toggle CSS class based on signal |
| `data-init="expression"` | Run expression on element initialization |
| `data-indicator:name` | Signal that is true during fetch |

Signal values are JavaScript expressions. Strings need inner quotes. Numbers and booleans do not.

#### Signal Delivery

`@get` sends all current signal values as a JSON-encoded `datastar` query parameter in the URL. `@post` sends them as a JSON body. The server unpacks these in `_parse_params`:

```python
if "datastar" in params:
    signals = json.loads(params["datastar"])
    params.update(signals)
```

This flattens all signal values into the params dict so endpoint handlers read them with `params.get("signalName")`.

#### Charts Pattern

The chart system uses ECharts with server-driven configuration:

1. The query result table includes a chart config panel with select elements bound to signals via `data-bind="chartType"`, `data-bind="chartX"`, `data-bind="chartY"`. The Y select defaults to the second column via a `selected` attribute on the option element.

2. The Draw button fires `@get('/api/chart?query_id=N')`. Datastar automatically includes all current signal values in the request.

3. The server reads the signal values from the unpacked `datastar` query parameter, builds an ECharts option dict, and responds with two SSE events: `patch_elements` to refresh the chart config panel, and `execute_script` to run the ECharts initialization code.

4. The chart config panel does NOT use `data-signals` declarations. If `data-signals:chartType="'bar'"` were on the chart config div, every Draw click would re-patch that div and reset the signal to `bar`, overwriting the user's selection. Signal declarations on frequently-patched elements cause reset loops.

5. The script creates a fresh ECharts instance on the `chart-container` div each time.

#### Signal Reset Rule

Signals are re-declared every time their element is patched into the DOM. A `data-signals:foo="'bar'"` attribute on a server-rendered element resets `foo` to `'bar'` each time the server sends that element. Do not declare signals on elements that are frequently re-patched if the signal value should persist across patches.

#### View Modules

Six view modules render HTML fragments:

| Module | Renders |
|--------|---------|
| `layout.py` | Full HTML page shell with Datastar v1.0.5, Tailwind, ECharts, five-panel layout, initial signal declarations on body tag |
| `components.py` | Result tables, flash messages, pagination, VDR cells, breadcrumbs, error display |
| `data_browser.py` | Tree view, inline edit forms, search, mount list with toggle buttons |
| `query.py` | Query text mode, builder mode, explain output |
| `charts.py` | ECharts option builders (bar, line, scatter, pie), chart config panel, chart script |
| `experiments.py` | Experiment list, detail, create form |

#### Server State

`ServerState` in `server/state.py` holds the REPL state (registry, headed_rules, relations, imports, saturated flag) and a query result cache (up to 50 results) for sort, paginate, and export operations.

`init_server_state(startup_plf=None)` creates a `ServerState` with stdlib loaded. If `startup_plf` is provided, `_run_startup_plf` executes it into the state, transferring headed_rules, relations, saturated flag, and imports from the PLF execution into the server state.

`discover_available_mounts()` scans the `data/` directory and returns `(name, path, is_active)` tuples for the mount toggle UI.

### Startup PLF File

The server runs a startup PLF file before accepting connections. Resolution order:

1. Explicit path from `--startup` CLI argument: `prologify serve --startup my_startup.plf`
2. `./server_start.plf` in the current working directory
3. `server_start.plf` via path fallback (package default)

When no `--startup` argument is given, `cli.py` calls `resolve_mount_path("server_start.plf")` to find the file.

The default `server_start.plf`:

```
:mount sm data/sm
:experiment mount experiments
```

Place a copy in your working directory to customise the initial mount configuration.

### Debug Logging

The `--debug` flag enables HTTP request logging to stderr. Without it, the server processes requests silently. The `log_message` method on the HTTP handler is gated by the `_debug` global flag.

### CLI Options

```
prologify serve                                # Default: port 8080, CDN enabled
prologify serve --port 9090                    # Custom port
prologify serve --host 0.0.0.0                 # Bind to all interfaces
prologify serve --no-cdn                       # Self-hosted static files (offline use)
prologify serve --debug                        # Enable HTTP request logging to stderr
prologify serve --startup my_startup.plf       # Use a specific startup PLF file
```

For offline or air-gapped environments, use `--no-cdn` and place the required JavaScript files in `prologify/server/static/`: `datastar.js`, `echarts.min.js`, and `styles.css`. See `server/static/README.md` for download instructions.

Full reference: [docs/server.md](docs/server.md)

Datastar integration reference: [docs/datastar_guide.md](docs/datastar_guide.md)

## Included Data

### PCTRM (Planck Cell-Tick Remainder Model)

Sub-Standard-Model physics data from HOWL-PHYS-66-2026. 12 JSON data files plus 5 test batteries. Covers gauge structure, cosmological parameters, channel types, hierarchy levels, predictions, falsification criteria, open problems, and derivation phases.

### Standard Model

Particle physics reference data from CODATA 2022 and PDG 2024. 6 JSON files covering 17 particles, coupling constants, CKM and PMNS mixing matrices, beta coefficients, and QCD color factors. All values stored as VDR dictionaries for exact rational representation.

## Entry Points

```
prologify                                      # PLF REPL (default)
prologify repl                                 # PLF REPL (explicit)
prologify run example.plf                      # Execute a PLF file
prologify query "?- sm.particles.X.charge(Q)." # One-shot PLF query
prologify serve                                # Web server (default port 8080)
prologify experiment list                      # List experiments with status
prologify experiment run <name>                # Run one experiment
prologify experiment runall                    # Run all in dependency order
prologify experiment create <name>             # Create from template
prologify experiment report <name>             # Display saved output
prologify experiment program <name>            # Run an ordered program
prologify shell                                # Legacy JSON-style shell
prologify verify                               # Run PCTRM test batteries
```

### Legacy CLI

`prologify.py` provides a JSON-based shell with mount/unmount/inspect/list/set/query/ask/count/run/verify/shell commands. It uses `prologify_config.json` for persistent mount configuration. The legacy CLI predates the PLF system and operates on JSON-encoded Term/Fact/Rule objects directly.

## Tests

```
python prologify/tests/run_all.py
```

| Suite | Tests | Coverage |
|-------|-------|----------|
| Turns 1-6 | 50 | Types, mounts, analysis, engine, saturation, query API, flow, CLI, display |
| PLF tokenizer | 11 | All token types, VDR literals, decimal conversion, operators, comments |
| PLF parser | 10 | Rules, queries, expressions, operator desugaring, directives |
| PLF integration | 8 | End-to-end: parse PLF, execute against mounted data, verify results |
| Experiments | 14 | Experiment mount, runner, provenance tracking, PLF experiments, dependency DAG |
| Server | 17 | SSE formatting, state management, all API endpoints, export, navigation |
| PCTRM gym | 71 | Data mounts, gauge constraints, cosmology, anomaly cancellation, batteries |

## Architecture

```
prologify/
  cli.py                    Console script entry point (PLF mode)
  prologify.py              Legacy CLI entry point and JSON-style shell
  display.py                Query result formatting (format_term, format_query_result, format_value)
  __init__.py               Package exports (version 0.4.0)
  core/
    types.py                Term, Fact, Rule, RuleSet, Row, QueryResult, ResultSet, PatternTemplate, PathNotFound
    enums.py                TermType, GoalClass, BuiltinOp, ComparisonType, PrologOperation, LeafKind
  mount/
    data_mount.py           DataMount base class (resolve_path, list_children, set_value)
    json_file_mount.py      JsonFileMount — single JSON file data source
    json_dir_mount.py       JsonDirMount — directory of JSON files as one mount
    class_mount.py          ClassMount — callable-backed data source
    mount_registry.py       MountRegistry — routes dotted paths to mounts
    mount_proxy.py          MountProxy, _ListProxy — dotted Python object access to mounted data
    vdr_constants_mount.py  VdrConstantMount — Q335 transcendental constants
    vdr_data_mount.py       VdrDataMount — wraps vdr-math dataset (~630 constants)
    experiment_mount.py     ExperimentMount — experiment directories with status/provenance
    path_fallback.py        3-step path resolution: CWD, CWD/prologify, package install
  engine/
    path_resolve.py         Path splitting, variable detection (first char A-Z), mount routing
    silog_analysis.py       ColumnMap, PatternPlan, AnalyzedGoal, AnalyzedStatement, goal ordering, layering
    silog_engine.py         Waterfall evaluator: EvalState, Staged, Relation, five goal passes
    silog_saturation.py     Fixed-point iteration with semi-naive evaluation (window_lo)
    silog_query.py          Public API: search, search_full, ask, count, query, run_flow, run_flow_rule_set
    silog_flow.py           Typed execution pipeline: FlowItemResult, execute_flow
    silog_helpers.py        Term builders (v, atom, num, vdr_term, goal), substitution, sort, format, extraction
    vdr_builtins.py         VDR arithmetic, comparison, cross-type promotion
  plf/
    tokens.py               Token type constants (74 types, range 0-84) and Token class
    tokenizer.py            Tokenize PLF text (% comments, directives, decimal-to-VDR, slash-path joining)
    parser.py               Parse token stream into Term/Fact/Rule/RuleSet (precedence climbing)
    operators.py            Operator-to-builtin translation table with precedence levels
    math_desugar.py         Desugar extended operators (|X|, N!, ||V||, sum, prod, ranges, conditionals)
    repl.py                 PLF REPL: ReplState, session state, history, readline, all directive handlers
    runner.py               Load and execute .plf files (run_plf_file, run_plf_string)
    importer.py             RegisteredFunction, FunctionRegistry, dispatch_registered
    engine_ext.py           Engine extension: pass_registered for function dispatch
    aliases.py              Greek letter alias loading and bidirectional substitution
    units.py                Unit annotation parsing and display metadata
    explain.py              Explain command: query analysis and formatted output
    help_system.py          Help dispatch, lazy loading, search, formatting, auto_generate_from_registration
    stdlib_loader.py        Loads stdlib from Python modules (load_builtin_stdlib) or JSON files (load_user_stdlib)
    stdlib/
      vdr_math.py           REGISTRY list: 30+ VDR function registration dicts
    help_data/
      index.py              Top-level category listing
      math_transcendental.py  sqrt, sin, cos, ln, exp, arctan, pi, zeta
      math_number_theory.py   harmonic, totient, gcd, lcm, factorial
      math_combinatorics.py   binom, catalan
      math_linalg.py          det, inv, solve, rank, dot, trace, rref
      vdr_core.py             VDR construction, normalize, rebase, decompose, tolerance
      syntax.py               PLF syntax entries
      operators.py            Operator entries
      mounts.py               Mount type entries
      builtins.py             Core builtin entries
      aliases.py              Greek letter alias data
  experiment/
    __init__.py             Package init
    runner.py               TrackingDict, RunResult, run_experiment, run_all, run_program, provenance, DAG
  experiments/
    __init__.py             Package init
    example_anomaly/
      input.json            SM anomaly cancellation inputs
      experiment.py         AnomalyCancellation computation class
  server/
    __init__.py             Package init
    server.py               Compatibility shim (imports from app.py)
    app.py                  HTTP server, PrologifyHandler (~40 routes), _parse_params, debug gating
    sse.py                  patch_elements, patch_signals, execute_script, remove_elements
    state.py                ServerState, init_server_state, discover_available_mounts, _run_startup_plf
    views/
      __init__.py           Package init
      layout.py             Full HTML page: Datastar v1.0.5, Tailwind, ECharts, signal declarations
      components.py         Result tables, flash messages, pagination, VDR cells, breadcrumbs
      data_browser.py       Tree view, inline edit, search, mount list with toggle buttons
      query.py              Query text mode, builder mode, explain output
      charts.py             ECharts option builders (bar, line, scatter, pie), chart config, chart script
      experiments.py        Experiment list, detail, create form
    static/
      .gitkeep              Placeholder for offline static files
      README.md             Download instructions for datastar.js, echarts.min.js, styles.css
  programs/
    program_loader.py       JSON serialization: load_term, save_term, load_rule_set, save_rule_set
    examples/               Example JSON programs and PCTRM gym
  data/
    pctrm/                  PCTRM physics data (12 JSON files)
    sm/                     Standard Model data (6 JSON files)
  tests/
    run_all.py              Test runner for all suites
    test_plf_tokenizer.py   PLF tokenizer tests
    test_plf_parser.py      PLF parser tests
    test_plf_integration.py PLF end-to-end tests
    test_experiments.py     Experiment system tests
    test_server.py          Web server endpoint tests

example.plf                 10-section demonstration gym
server_start.plf            Default server startup configuration (:mount sm data/sm, :experiment mount experiments)
pyproject.toml              Package metadata, dependencies, entry points
```

## Design Principles

**Classes are fat structs.** Data containers with helper methods. No inheritance beyond mount subclassing. No decorators. Processing lives in procedural modules.

**Programs are data.** JSON encodes terms, facts, and rules as typed dictionaries. PLF is a text layer that produces the same data structures. Both are valid inputs.

**VDR first, float second.** The exact integer rational form is truth. The float is a lossy convenience shown in parentheses. All raw numbers are promoted to VDR on entry.

**Every function returns errors.** Sentinel values (None, PathNotFound, empty lists). No exception-based control flow in the engine.

**Total amnesia.** Every execution is a cold start. All rows, relations, and results are built fresh. The data mounts are the persistent state.

**Registered functions are not privileged.** VDR math registers through the same stdlib mechanism as any external Python function. The engine dispatches all registered functions the same way.

**Mounts are top-level only.** Each mount registers once by name in the registry. Sub-paths within a mount are resolved by the mount itself. The experiments directory is one mount. Individual experiments are not separate mounts.

**One engine for all interfaces.** The REPL, the PLF runner, the web server, and the Python API all use the same engine. The web server is a long-session REPL. Any mount can be mounted or unmounted at any time. There is no difference between a REPL session, a Python program, a web server, or a PLF run.

**No build tools.** The web server uses three CDN script tags and Python's built-in HTTP server. No npm, no webpack, no bundler, no transpiler. The entire server is standard library Python.

## Documentation

| Document | Contents |
|----------|----------|
| [docs/plf.md](docs/plf.md) | PLF syntax: values, goals, rules, operators, directives, variable resolution |
| [docs/repl.md](docs/repl.md) | REPL: commands, session state, workflows, explain, help system |
| [docs/how_to.md](docs/how_to.md) | Practical examples: queries, joins, filters, derivation, saturation, aggregation |
| [docs/prolog_lessons.md](docs/prolog_lessons.md) | Design lessons: implementing Prolog reasoning in any language |
| [docs/experiments.md](docs/experiments.md) | Experiment system: directory structure, input format, runner, provenance, DAG |
| [docs/server.md](docs/server.md) | Web server: endpoints, SSE protocol, views, startup, CLI options |
| [docs/api.md](docs/api.md) | Python API reference: all modules, classes, and functions |
| [docs/datastar_guide.md](docs/datastar_guide.md) | Datastar v1.0.5 SSE protocol, attribute reference, signal lifecycle, chart pattern, common mistakes |

## What This Is

Prolog as a data technology was held back by its language implementations. The language never had good integration into IO, UI, or system functions. It stayed a domain language.

The concepts of Prolog — term matching, constraint propagation, declarative search, fact assertion — remain unmatched for asserting things and verifying constraints. No other system is as good at this class of problem.

Prologify separates the reasoning model from the language. The data structures (Term, Fact, Rule, RuleSet) live as Python classes. The evaluation engine (pattern matching, unification, relation saturation) lives as procedural functions. Data sources mount through a two-function interface: `resolve_path(segments)` and `list_children(segments)`. Programs can be JSON files, PLF text, or Python API calls. The engine does not care which produced the input.

## Origin

Prologify is a port of the Silog engine from a Zig game engine ccodebase. The original system implements the same architecture — Term, Fact, Rule, KnowledgeBase as plain structs; a waterfall evaluator with pattern, builtin, relation, negation, and aggregate passes; fixed-point saturation for headed rules; and typed execution pipelines — directly integrated with a game engine's entity system, resource system, spatial queries, and navigation. The Zig implementation reads live registered struct data through a runtime type registry, with zero marshalling cost.

Prologify replaces the type registry with JSON file mounts. The evaluation semantics are identical.

## License

MIT
