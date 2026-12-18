# prologify.py

Prolog reasoning as pure data structures for Python 3.8+.

Prologify implements term unification, pattern matching, backtracking search, relation saturation, and constraint evaluation as procedural functions operating on structs and arrays. Data sources mount as JSON files or directories and are accessed through dotted path notation. All arithmetic uses exact integer rationals through VDR (Value, Denominator, Remainder) triples.

Three interfaces are available. The Python API constructs queries from Term, Fact, and Rule objects. The PLF text syntax writes queries, rules, and directives as human-readable text that the parser translates into the same data structures. The web server provides a browser-based interface with data browsing, query editing, charting, experiment management, and function documentation.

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

## Example Program

The file `example.plf` demonstrates the full query and reasoning system against the included Standard Model and PCTRM physics data. Run it with:

```
prologify run example.plf
```

The program executes 10 sections in sequence:

1. **Mount data** — registers the Standard Model particle data and PCTRM gauge structure data as queryable sources.

2. **Enumerate and filter** — lists all 17 particles with their charges, then filters to particles with charge > 1/3 (W, u, c, t) and particles with charge exactly -1/3 (d, s, b).

3. **Multi-field join** — reads charge and mass from the same particle record using a shared variable. Combines a mass filter (> 1 GeV) with a charge filter (> 0) to find the 3 heavy positively-charged particles (W, c, t).

4. **Exact arithmetic** — computes 1/3 + 1/6 = 1/2 and (1/3) x 6 - 1 = 1 with zero floating-point error. Converts the decimal 3.14 to VDR(157, 50) at parse time.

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

The parser supports extended operators through `math_desugar.py`: absolute value `|X|`, factorial `N!`, vector norm `||V||`, range expressions, and aggregation operators `sum` and `prod`.

Greek letter aliases provide bidirectional substitution between Unicode symbols and ASCII names. The alias system loads from `aliases.py` and applies during REPL input processing.

Unit annotations attach display metadata to values. The unit system parses annotations from PLF text and carries them through to formatted output.

Full reference: [docs/plf.md](docs/plf.md)

## REPL

The interactive REPL executes PLF syntax with accumulated session state. Mounts, imports, derived relations, and aliases persist across commands.

```
prologify
```

Directives:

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
| `:quit` | Exit the REPL |

Queries start with `?-`. Headed rules use `:-`. The `explain` command shows how the engine will analyze and execute a goal list, displaying goal ordering, column assignments, and the evaluation plan.

```
?- :help sqrt
?- explain 'sm.particles.X.charge(Q), Q > (1, 3)'
```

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

The `:output` directive is used inside PLF experiment files to store computed values as experiment outputs with provenance tracking.

Full reference: [docs/repl.md](docs/repl.md)

## Experiments

The experiment system manages computational experiments as self-contained directories. Each experiment has an input file with VDR data, a computation module (Python class or PLF file), and a generated output file with provenance tracking.

### Directory structure

```
experiments/
  example_anomaly/
    input.json          % Input data with VDR values, metadata, imports
    experiment.py       % Python computation class (or experiment.plf)
    output.json         % Generated output with provenance chains
```

### Input format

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

Values can be VDR dicts (`{"v": V, "d": D}`), two-element arrays (`[V, D]`), or plain numbers. The import section pulls values from the vdr-math constant dataset or from other experiments' outputs.

### Run the built-in example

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

### Provenance tracking

Every output value carries a provenance chain recording which input values contributed to its computation. The experiment runner wraps input data in a `TrackingDict` that records every access. Output values are stored with their provenance chains in `output.json`, enabling full traceability from result back to source data.

### Dependency DAG

Experiments can depend on other experiments through the `import` section and the `metadata.dependencies` field. The `runall` command computes a topological sort of the dependency graph and runs experiments in the correct order. Stale detection compares input and output timestamps to identify experiments that need re-running.

### Create and run your own experiment

```
prologify experiment create my_experiment
```

This creates `experiments/my_experiment/` with template `input.json` and `experiment.py` files. Edit the input data, write the computation, then run:

```
prologify experiment run my_experiment
```

### PLF experiments

Experiments can use PLF files instead of Python classes. A PLF experiment file uses `:output` directives to store computed values:

```
?- A = (1, 3), B = (1, 6), Sum = A + B.
:output sum Sum "Exact fraction sum"
```

### Query experiment results from the REPL

```
prologify
```

```
?- :experiment mount "prologify/experiments"
?- :experiment list
?- :experiment run example_anomaly
?- experiment.example_anomaly.output.total(T).
?- experiment.example_anomaly.output.cancellation_verified(V).
```

Experiment inputs and outputs are accessible through the same dotted path notation used for all other data sources. The experiment mount tracks status (pending, done, stale), resolves cross-experiment imports, and computes provenance chains for every output value.

### CLI commands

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

## Web Server

The web server provides a browser-based interface to the complete prologify system. The server uses Datastar for backend-driven Server-Sent Events (SSE) reactivity, Tailwind CSS for styling, and ECharts for charts. Three CDN script tags at page load. No npm, no build step, no bundler.

```
prologify serve
```

Open `http://localhost:8080` to access:

**Data Browser** — expandable tree view of all mounted data with inline VDR values, search across all mounts, and inline editing. Branch nodes show child counts. Leaf nodes display VDR values with both rational and float representations. The edit form accepts VDR tuples `(V, D)` and plain numbers.

**Query Editor** — PLF text editor and point-and-click query builder. The text mode accepts any PLF query or directive. The builder mode provides dropdowns for mount, collection, variable, field, and filter operator, constructing goals visually. Results display in sortable tables with column headers that toggle sort direction. CSV and JSON export buttons download the current result set.

**Charts** — ECharts visualisation of query results. Bar, line, scatter, and pie chart types. X and Y axis column selectors. Charts render in a container below the result table. The chart configuration panel appears automatically after each query.

**Experiment Manager** — list, create, run, and inspect experiments. The list view shows experiment names with status badges (done, stale, pending) and descriptions. The detail view shows a two-column layout with inputs on the left and outputs on the right, including VDR values, units, sources, notes, and provenance chains. The create form generates a new experiment directory from a template.

**Function Registry** — browse all registered PLF functions grouped by category. Each function shows its signature with argument names and return type. Search filters functions by name. The detail view shows help documentation and a try-it form that constructs and executes a query with the function.

**Help Viewer** — searchable documentation for all syntax, operators, builtins, and functions. Categories expand to show individual entries. Each entry displays syntax, description, arguments, return type, examples, notes, and related topics.

**PLF Input Bar** — always-visible text input at the bottom of the page for direct PLF queries and directives. Ctrl+Enter or Cmd+Enter submits the input. Directives like `:mount` execute through the REPL handler and update the mount list immediately.

### Server architecture

The server uses Python's `http.server` from the standard library. All dynamic content is delivered through SSE events using the Datastar protocol (v1.0.5). The SSE module (`server/sse.py`) formats events as `datastar-patch-elements` for DOM updates, `datastar-patch-signals` for client state updates, and `datastar-execute-script` for JavaScript execution (used by ECharts).

The HTML layout (`server/views/layout.py`) uses Datastar attributes for reactivity: `data-on:click` for click handlers, `data-bind` for two-way signal binding, `data-init` for load-time actions, and `data-signals` for initial client state. All attribute values use the `@get('/path')` and `@post('/path')` action syntax.

Five view modules render HTML fragments: `layout.py` (page shell), `components.py` (tables, flash, breadcrumbs, VDR cells), `data_browser.py` (tree view, edit forms, search), `query.py` (text editor, builder, explain), `charts.py` (ECharts options), and `experiments.py` (list, detail, create form).

Server state (`server/state.py`) holds the REPL state (registry, headed rules, relations, imports) and a query result cache (up to 50 results) for sort, paginate, and export operations.

### Startup PLF file

The server runs a startup PLF file before accepting connections. Resolution order:

1. Explicit path from CLI argument (`prologify serve my_startup.plf`)
2. `./server_start.plf` in the current working directory
3. `server_start.plf` via path fallback (package default)

The default `server_start.plf` mounts the standard model data and experiments directory:

```
% prologify server startup file
:mount sm data/sm
:experiment mount experiments
```

Place a copy in your working directory to customise the initial mount configuration.

### CLI options

```
prologify serve                            # Default: port 8080, CDN enabled
prologify serve --port 9090                # Custom port
prologify serve --host 0.0.0.0             # Bind to all interfaces
prologify serve --no-cdn                   # Self-hosted static files (offline use)
prologify serve --debug                    # Enable HTTP request logging to stderr
prologify serve my_startup.plf             # Use a specific startup PLF file
```

For offline or air-gapped environments, use `--no-cdn` and place the required JavaScript files in `prologify/server/static/`: `datastar.js`, `echarts.min.js`, and `styles.css`. See `server/static/README.md` for download instructions.

Full reference: [docs/server.md](docs/server.md)

## Path Fallback

Mount paths resolve through a 3-step fallback system implemented in `mount/path_fallback.py`:

1. **CWD** — the path is checked relative to the current working directory
2. **CWD/prologify** — the path is checked relative to a `prologify` subdirectory of CWD
3. **Package install** — the path is checked relative to the installed prologify package directory

This allows `prologify run example.plf` to work from any directory. The `:mount sm data/sm` directive finds the data whether running from the project root, from a subdirectory, or from an installed package. The `PathNotFound` sentinel carries a list of all paths tried for diagnostic output.

## Entry Points

```
prologify                                  # PLF REPL (default)
prologify repl                             # PLF REPL (explicit)
prologify run example.plf                  # Execute a PLF file
prologify query "?- sm.particles.X.charge(Q)."  # One-shot PLF query
prologify serve                            # Web server (default port 8080)
prologify experiment list                  # List experiments with status
prologify experiment run <name>            # Run one experiment
prologify experiment runall                # Run all in dependency order
prologify experiment create <name>         # Create from template
prologify experiment report <name>         # Display saved output
prologify experiment program <name>        # Run an ordered program
prologify shell                            # Legacy JSON-style shell
prologify verify                           # Run PCTRM test batteries
```

## What This Is

Prolog as a data technology was held back by its language implementations. The language never had good integration into IO, UI, or system functions. It stayed a domain language.

The concepts of Prolog — term matching, constraint propagation, declarative search, fact assertion — remain unmatched for asserting things and verifying constraints. No other system is as good at this class of problem.

Prologify separates the reasoning model from the language. The data structures (Term, Fact, Rule, KnowledgeBase) live as Python classes. The evaluation engine (pattern matching, unification, relation saturation) lives as procedural functions. Data sources mount through a two-function interface: `resolve(path)` and `list_children(path)`. Programs can be JSON files, PLF text, or Python API calls. The engine does not care which produced the input.

## Core Concepts

### Terms

A Term is the atomic unit. Each term has an integer type tag and one active value field. All Term instances have the same memory layout.

| Type | Description | JSON | PLF |
|------|-------------|------|-----|
| Atom | String literal | `{"type": "atom", "atom": "sword"}` | `"sword"` |
| Variable | Bindable name | `{"type": "variable", "variable": "X"}` | `X` or `?X` |
| Number | Numeric value | `{"type": "number", "number": 42}` | `42` |
| List | List of terms | `{"type": "list", "items": [...]}` | `[1, 2, 3]` |
| Vdr | Exact rational | `{"type": "vdr", "v": 13, "d": 264, "r": 0}` | `(13, 264)` |
| VdrVec | VDR vector | `{"type": "vdr_vec", "elements": [...]}` | `vec[1, 2, 3]` |
| VdrMat | VDR matrix | `{"type": "vdr_mat", "rows": [...]}` | `mat[[1,2],[3,4]]` |

### Data Mounts

Data sources register by name. The first segment of a dotted path routes to the mount. Any source that implements `resolve(path)` and `list_children(path)` participates in the reasoning system.

| Mount Type | Backing | Use Case |
|------------|---------|----------|
| JsonFileMount | Single JSON file | Small datasets, config |
| JsonDirMount | Directory of JSON files | Structured data collections |
| ClassMount | Python callables | APIs, computed data, databases |
| VdrConstantMount | vdr-math Q335 constants | Transcendental values (pi, e, zeta) |
| VdrDataMount | vdr-math dataset | ~630 physical and mathematical constants |
| ExperimentMount | Experiment directories | Input/output data with status and provenance |

Path `pctrm.gauge.cost.SU3` loads `data/pctrm/gauge.json` and walks to `cost.SU3`. Path `sm.particles.electron.mass` loads `data/sm/particles.json` and walks to `electron.mass`. A path that fails returns a `PathNotFound` sentinel with the failed segment and a list of paths tried.

### Pattern Goals

A dotted predicate with variable segments enumerates all matching keys. Literal segments resolve directly. The first character of each path segment determines whether it is a variable (A-Z) or a literal (lowercase, digit, or underscore).

| PLF | JSON predicate | Behaviour |
|-----|---------------|-----------|
| `store.items.X.price(P)` | `"store.items.X.price"` | Enumerate items, bind price |
| `store.items.0.price(P)` | `"store.items.0.price"` | Resolve one item |
| `store.items.X.price(50)` | with literal arg | Filter by value |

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

When either operand is VDR, both are promoted to VDR and the operation executes in exact rational arithmetic.

### Negation

```
!visited(X)                 % keep row if X is not in visited relation
```

All variables must be bound before the negation goal. Negation is stratified: the engine evaluates negated goals only after all positive goals that bind their variables.

### Saturation

Headed rules publish rows into named relations. The saturation engine iterates all headed rules until no new rows appear. This implements stratified Datalog.

```
% PLF transitive closure
reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To).
reachable(From, To) :- reachable(From, Mid), reachable(Mid, To).
?- reachable("a", To).
```

### Flow Chains

A RuleSet with multiple rules executes as a sequential derivation chain. Each step sees all columns from prior steps. Headed rules publish to relations. Unheaded rules seal into result sets.

### Registered Functions

Python functions register as PLF builtins through the stdlib system. VDR math functions load automatically on startup via `stdlib_loader.py`. User functions register through `:import` or `:stdlib`.

```
:import vdr.math.number_theory.harmonic as harmonic
?- R = harmonic(100).
```

The stdlib registration specifies the PLF name, Python module and function, input/output argument types, and optional defaults. VDR is the first registered extension, not a privileged one. Any Python library registers through the same mechanism.

The `engine_ext.py` module provides the `pass_registered` function that connects the engine's registered function dispatch to the importer's `FunctionRegistry`. The `EvalState` carries an `fn_registry` field that the engine checks when a goal name matches a registered function.

### Waterfall Evaluator

The engine evaluates each goal through a five-pass waterfall:

1. **Pattern pass** — resolve dotted paths against the mount registry, enumerate variable segments, bind leaf values
2. **Builtin pass** — evaluate comparison and arithmetic operations
3. **Relation pass** — look up rows in saturated relations (or dispatch registered functions)
4. **Negation pass** — filter rows where negated goals succeed
5. **Aggregate pass** — compute aggregations over result sets

Goal analysis (`silog_analysis.py`) orders goals to maximise binding propagation. The `ColumnMap` tracks which variables are bound at each point. The `AnalyzedGoal` and `AnalyzedStatement` structures carry the execution plan.

## VDR Arithmetic

All arithmetic defaults to exact integer rationals. Number terms auto-promote to VDR when mixed with VDR operands.

```
?- A = (1, 3), B = (1, 6), Sum = A + B.
% Sum is (1, 2) — exactly 0.5, no float noise
```

VDR builtins include `sqrt`, `sin`, `cos`, `ln`, `exp`, `arctan`, `pi`, `zeta`, plus construction, decomposition, rebase, normalize, and tolerance checking. Transcendental constants at Q335 precision (100+ correct digits) are available through the `vdr_constants` mount. The VdrDataMount provides access to approximately 630 physical and mathematical constants from the vdr-math dataset.

Display format shows the exact rational first, with the lossy float in parentheses:

```
(13, 264)  (0.04924242424242424)
(1, 2)  (0.5)
```

## Included Data

### PCTRM (Planck Cell-Tick Remainder Model)

Sub-Standard-Model physics data from HOWL-PHYS-66-2026. 12 JSON data files plus 5 test batteries (146 tests). Covers gauge structure, cosmological parameters, channel types, hierarchy levels, predictions, falsification criteria, open problems, and derivation phases.

### Standard Model

Particle physics reference data from CODATA 2022 and PDG 2024. 6 JSON files covering 17 particles, coupling constants, CKM and PMNS mixing matrices, beta coefficients, and QCD color factors. All values stored as VDR dictionaries for exact rational representation.

## Example Programs

### JSON Programs

```
prologify shell
?- query programs/examples/gauge_saturation.json        # 1+2+3=6 verification
?- query programs/examples/anomaly_cancellation.json     # Qe+3Qu+3Qd=0 exact
?- query programs/examples/confirmed_predictions.json    # 16 confirmed predictions
?- query programs/examples/hierarchy_levels.json         # 7 hierarchy levels
```

### PLF Programs

```
prologify run example.plf
```

```
% example.plf
:mount sm "prologify/data/sm"
:mount pctrm "prologify/data/pctrm"

% Verify gauge saturation
?- pctrm.gauge.index.U1(N1), pctrm.gauge.index.SU2(N2), pctrm.gauge.index.SU3(N3),
   S12 = N1 + N2, Total = S12 + N3, Total == (6, 1).

% Anomaly cancellation with exact VDR
?- sm.particles.electron.charge(Qe),
   sm.particles.u.charge(Qu), sm.particles.u.color_multiplicity(Ncu),
   sm.particles.d.charge(Qd), sm.particles.d.color_multiplicity(Ncd),
   QuNc = Qu * Ncu, QdNc = Qd * Ncd,
   S1 = Qe + QuNc, Total = S1 + QdNc, Total == (0, 1).
```

## Tests

```
python prologify/tests/run_all.py                 # All test suites (110 tests)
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
  display.py                Query result formatting
  __init__.py               Package exports (ExperimentMount, VdrDataMount included)
  core/
    types.py                Term, Fact, Rule, RuleSet, KnowledgeBase, Row, QueryResult, PathNotFound
    enums.py                TermType, GoalClass, BuiltinOp, ComparisonType, PrologOperation, LeafKind
  mount/
    data_mount.py           DataMount base class (resolve, list_children, set_value)
    json_file_mount.py      JsonFileMount — single JSON file data source
    json_dir_mount.py       JsonDirMount — directory of JSON files as one mount
    class_mount.py          ClassMount — callable-backed data source
    mount_registry.py       MountRegistry — routes dotted paths to mounts
    mount_proxy.py          MountProxy — dotted Python object access to mounted data
    vdr_constants_mount.py  VdrConstantMount — Q335 transcendental constants
    vdr_data_mount.py       VdrDataMount — wraps vdr-math dataset (~630 constants)
    experiment_mount.py     ExperimentMount — experiment directories with status/provenance
    path_fallback.py        3-step path resolution: CWD, CWD/prologify, package install
  engine/
    path_resolve.py         Path splitting, variable detection (first char A-Z), mount routing
    silog_analysis.py       ColumnMap, AnalyzedGoal, AnalyzedStatement, goal ordering, layering
    silog_engine.py         Waterfall evaluator: pattern, builtin, relation, negation, aggregate
    silog_saturation.py     Fixed-point iteration for headed rules (stratified Datalog)
    silog_query.py          Public API: search, ask, count, query, run_flow
    silog_flow.py           Typed execution pipeline (FlowItemResult, execute_flow)
    silog_helpers.py        Term builders, substitution, sort, format, extraction
    vdr_builtins.py         VDR arithmetic and comparison dispatch
  plf/
    tokens.py               Token type constants (73 types) and Token class
    tokenizer.py            Tokenize PLF text into token stream (% comments, directives)
    parser.py               Parse token stream into Term/Fact/Rule/RuleSet (precedence climbing)
    operators.py            Operator-to-builtin translation table with precedence levels
    math_desugar.py         Desugar extended operators (|X|, N!, ||V||, sum, prod, ranges)
    repl.py                 PLF REPL with session state, history, readline, all directive handlers
    runner.py               Load and execute .plf files as standalone scripts
    importer.py             Python function import, FunctionRegistry, builtin registration
    engine_ext.py           Engine extension: pass_registered for function dispatch
    aliases.py              Greek letter alias loading and bidirectional substitution
    units.py                Unit annotation parsing and display metadata
    explain.py              Explain command: query analysis and formatted output
    help_system.py          Help dispatch, lazy loading, search, formatting, auto-generation
    stdlib_loader.py        Loads stdlib from Python modules or JSON registration files
    stdlib/
      vdr_math.py           VDR function registrations (sqrt, sin, cos, det, inv, etc.)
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
    runner.py               Experiment runner: TrackingDict, run/run_all, provenance, dependency DAG
  experiments/
    __init__.py             Package init
    example_anomaly/
      input.json            SM anomaly cancellation inputs
      experiment.py         AnomalyCancellation computation class
  server/
    __init__.py             Package init
    server.py               Compatibility shim (imports from app.py)
    app.py                  HTTP server with SSE endpoints (~40 routes), startup PLF runner
    sse.py                  SSE event formatters: patch_elements, patch_signals, execute_script
    state.py                ServerState: REPL state, query result cache (50 entries)
    views/
      __init__.py           Package init
      layout.py             Full HTML page: Datastar v1.0.5, Tailwind, ECharts, five-panel layout
      components.py         Shared renderers: result table, flash, pagination, VDR cells, breadcrumb
      data_browser.py       Tree view, inline edit, search, mount list
      query.py              Query text mode, builder mode, explain output
      charts.py             ECharts option builders (bar, line, scatter, pie), chart script
      experiments.py        Experiment list, detail, create form, run progress
    static/
      .gitkeep              Placeholder for offline static files
      README.md             Download instructions for datastar.js, echarts.min.js, styles.css
  programs/
    program_loader.py       JSON program load/save
    examples/               Example JSON programs and PCTRM gym (71 tests)
  data/
    pctrm/                  PCTRM physics data (12 JSON files)
    sm/                     Standard Model data (6 JSON files)
  tests/
    run_all.py              Test runner for all 10 suites
    test_plf_tokenizer.py   PLF tokenizer tests
    test_plf_parser.py      PLF parser tests
    test_plf_integration.py PLF end-to-end tests
    test_experiments.py     Experiment system tests
    test_server.py          Web server endpoint tests

example.plf                 10-section demonstration gym
server_start.plf            Default server startup configuration
pyproject.toml              Package metadata, dependencies, entry points
```

## Design Principles

**Classes are fat structs.** Data containers with helper methods. No inheritance beyond mount subclassing. No decorators. Processing lives in procedural modules.

**Programs are data.** JSON encodes terms, facts, and rules as typed dictionaries. PLF is a text layer that produces the same data structures. Both are valid inputs.

**VDR first, float second.** The exact integer rational form is truth. The float is a lossy convenience shown in parentheses.

**Every function returns errors.** Sentinel values (None, PathNotFound, empty lists). No exception-based control flow in the engine.

**Total amnesia.** Every execution is a cold start. All rows, relations, and results are built fresh. The data mounts are the persistent state.

**Registered functions are not privileged.** VDR math registers through the same stdlib mechanism as any external Python function. The engine dispatches all registered functions the same way.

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
| [docs/api.md](docs/api.md) | Python API reference |
| [docs/datastar_guide.md](docs/datastar_guide.md) | Datastar SSE protocol and attribute reference for the web UI |

## Origin

Prologify is a port of the Silog engine from a Zig game engine codebase. The original system implements the same architecture — Term, Fact, Rule, KnowledgeBase as plain structs; a waterfall evaluator with pattern, builtin, relation, negation, and aggregate passes; fixed-point saturation for headed rules; and typed execution pipelines — directly integrated with a game engine's entity system, resource system, spatial queries, and navigation. The Zig implementation reads live registered struct data through a runtime type registry, with zero marshalling cost.

Prologify replaces the type registry with JSON file mounts. The evaluation semantics are identical.

## License

MIT
