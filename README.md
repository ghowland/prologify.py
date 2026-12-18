# prologify

Prolog reasoning as pure data structures for Python 3.8+.

Prologify implements term unification, pattern matching, backtracking search, relation saturation, and constraint evaluation as procedural functions operating on structs and arrays. Data sources mount as JSON files or directories and are accessed through dotted path notation. All arithmetic uses exact integer rationals through VDR (Value, Denominator, Remainder) triples.

Two interfaces are available. The Python API constructs queries from Term, Fact, and Rule objects. The PLF text syntax writes queries, rules, and directives as human-readable text that the parser translates into the same data structures.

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

4. **Exact arithmetic** — computes 1/3 + 1/6 = 1/2 and (1/3) × 6 - 1 = 1 with zero floating-point error. Converts the decimal 3.14 to VDR(157, 50) at parse time.

5. **Transcendental functions** — computes sqrt(2) via 10 Newton iterations and pi via the Machin formula, both as exact VDR rationals.

6. **Constraint verification** — verifies the gauge index sum 1 + 2 + 3 = 6 and the anomaly cancellation identity Qe + 3Qu + 3Qd = 0, both in exact rational arithmetic with no tolerance.

7. **Tolerance checking** — confirms that two values (0.100 and 0.099) are within a tolerance of 0.01 using exact VDR comparison.

8. **Derived relations** — defines a `heavy` relation (particles with mass > 1 GeV, 7 results) and a `charged_fermion` relation (spin-1/2 particles with nonzero charge, 9 results) using headed rules and Datalog saturation.

9. **PCTRM data** — reads the gauge cost distribution across U(1), SU(2), and SU(3) from the PCTRM model data.

10. **Self-join** — compares all pairs of heavy particles to find the 21 ordered pairs where particle A is heavier than particle B, demonstrating variable-scoped cross-product with filtering.

## Experiments

The experiment system manages computational physics experiments as self-contained directories. Each experiment has an input file with VDR data, a computation module (Python or PLF), and a generated output file with provenance tracking.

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

The example verifies SM anomaly cancellation: Qe + 3Qu + 3Qd = 0 in exact VDR arithmetic.

### Create and run your own experiment

```
prologify experiment create my_experiment
```

This creates `experiments/my_experiment/` with template `input.json` and `experiment.py` files. Edit the input data, write the computation, then run:

```
prologify experiment run my_experiment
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

The web server provides a browser-based interface to the complete prologify system.

```
prologify serve
```

Open `http://localhost:8080` to access:

- **Data Browser** — expandable tree view of all mounted data with inline VDR values, search, and inline editing.
- **Query Editor** — PLF text editor and point-and-click query builder with sortable result tables, CSV/JSON export, and ECharts visualisation (bar, line, scatter, pie).
- **Experiment Manager** — list, create, run, and inspect experiments with input/output detail views, provenance display, and status tracking (done, stale, pending).
- **Function Registry** — browse all registered PLF functions by category with documentation and try-it forms for direct execution.
- **Help Viewer** — searchable documentation for all syntax, operators, builtins, and functions with cross-references.
- **PLF Input Bar** — always-visible text input at the bottom of the page for direct PLF queries and directives.

The UI uses Datastar for backend-driven SSE reactivity, Tailwind CSS for styling, and ECharts for charts. Three CDN script tags at page load. No npm, no build step, no bundler. Use `--no-cdn` with self-hosted static files for offline or air-gapped environments.

```
prologify serve --port 9090              # Custom port
prologify serve --host 0.0.0.0           # All interfaces
prologify serve --no-cdn                 # Self-hosted static files
```

Full reference: [docs/server.md](docs/server.md)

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

Decimals are converted to exact VDR at parse time. The text `3.14` becomes `VDR(157, 50)`. No floating-point value is ever created.

All operators desugar to named builtin calls: `+` to `add`, `>` to `gt`, `**` to `vdr_pow`, `~=` to `vdr_within_tolerance`.

Full reference: [docs/plf.md](docs/plf.md)

## REPL

The interactive REPL executes PLF syntax with accumulated session state. Mounts, imports, and derived relations persist across commands.

```
prologify
```

Commands: `:mount`, `:unmount`, `:mounts`, `:inspect`, `:list`, `:set`, `:import`, `:load`, `:save`, `:help`, `:quit`. Queries start with `?-`. Headed rules use `:-`. The `explain` command shows how the engine will execute a goal list.

```
?- :help sqrt
?- explain 'sm.particles.X.charge(Q), Q > (1, 3)'
```

Full reference: [docs/repl.md](docs/repl.md)

## Entry Points

```
prologify                                  # PLF REPL (default)
prologify run example.plf                  # Execute a PLF file
prologify query "?- sm.particles.X.charge(Q)."  # One-shot PLF query
prologify serve                            # Web server (default port 8080)
prologify serve --port 9090                # Custom port
prologify shell                            # Legacy JSON-style shell
prologify verify                           # Run PCTRM test batteries
```

## Web Server

```
prologify serve
```

Serves a browser-based interface at `http://localhost:8080` with a query editor, result table, mount management panel, and path browser. All endpoints return JSON for programmatic access. No external JavaScript dependencies.

## What This Is

Prolog as a data technology was held back by its language implementations. The language never had good integration into IO, UI, or system functions. It stayed a domain language.

The concepts of Prolog — term matching, constraint propagation, declarative search, fact assertion — remain unmatched for asserting things and verifying constraints. No other system is as good at this class of problem.

Prologify separates the reasoning model from the language. The data structures (Term, Fact, Rule, KnowledgeBase) live as Python classes. The evaluation engine (pattern matching, unification, relation saturation) lives as procedural functions. Data sources mount through a two-function interface: `resolve(path)` and `list_children(path)`. Programs can be JSON files, PLF text, or Python API calls. The engine does not care which produced the input.

## Architecture

```
prologify/
  prologify.py              Legacy CLI entry point and JSON-style shell
  cli.py                    Console script entry point (PLF mode)
  display.py                Query result formatting
  __init__.py               Package exports
  core/
    types.py                Term, Fact, Rule, RuleSet, KnowledgeBase, Row, QueryResult, PathNotFound
    enums.py                TermType, GoalClass, BuiltinOp, ComparisonType, PrologOperation, LeafKind
  mount/
    data_mount.py           DataMount base class
    json_file_mount.py      JsonFileMount — single JSON file data source
    json_dir_mount.py       JsonDirMount — directory of JSON files as one mount
    class_mount.py          ClassMount — callable-backed data source
    mount_registry.py       MountRegistry — routes dotted paths to mounts
    mount_proxy.py          MountProxy — dotted Python object access to mounted data
    vdr_constants_mount.py  VdrConstantMount — Q335 transcendental constants
  engine/
    path_resolve.py         Path splitting, variable detection, mount routing
    silog_analysis.py       ColumnMap, AnalyzedGoal, AnalyzedStatement, goal ordering, layering
    silog_engine.py         Waterfall evaluator: pattern, builtin, relation, negation, aggregate passes
    silog_saturation.py     Fixed-point iteration for headed rules (stratified Datalog)
    silog_query.py          Public API: search, ask, count, query, run_flow
    silog_flow.py           Typed execution pipeline (FlowItemResult, execute_flow)
    silog_helpers.py        Term builders, substitution, sort, format, extraction
    vdr_builtins.py         VDR arithmetic and comparison dispatch
  plf/
    tokens.py               Token type constants and Token class
    tokenizer.py            Tokenize PLF text into token stream
    parser.py               Parse token stream into Term/Fact/Rule/RuleSet
    operators.py            Operator-to-builtin translation table with precedence
    math_desugar.py         Desugar extended operators (|X|, N!, ||V||, sum, prod, ranges)
    repl.py                 PLF REPL with session state, history, readline
    runner.py               Load and execute .plf files
    importer.py             Python function import and builtin registration
    engine_ext.py           Engine extension for registered function dispatch
    aliases.py              Greek letter alias loading and bidirectional substitution
    units.py                Unit annotation parsing and display metadata
    explain.py              Explain command: query analysis and formatted output
    help_system.py          Help command dispatch, lazy loading, search, formatting
    stdlib/
      vdr_math.py           VDR function registrations (sqrt, sin, det, etc.)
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
  server/
    server.py               HTTP server with JSON API endpoints
    ui.py                   Embedded HTML/CSS/JS for web UI
  programs/
    program_loader.py       JSON program load/save
    examples/               Example JSON programs and PCTRM gym
  data/
    pctrm/                  PCTRM physics data
    sm/                     Standard Model data
  tests/                    Test suites (turns 1-6 + PLF tests)
```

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

Path `pctrm.gauge.cost.SU3` loads `data/pctrm/gauge.json` and walks to `cost.SU3`. Path `sm.particles.electron.mass` loads `data/sm/particles.json` and walks to `electron.mass`. A path that fails returns a `PathNotFound` sentinel with diagnostic fields.

### Pattern Goals

A dotted predicate with variable segments enumerates all matching keys. Literal segments resolve directly.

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
| Addition | `Sum = A + B` | `add(A, B, Sum)` |
| Subtraction | `Diff = A - B` | `sub(A, B, Diff)` |
| Multiplication | `P = A * B` | `mul(A, B, P)` |
| Division | `Q = A / B` | `div(A, B, Q)` |
| Exponentiation | `R = X ** 3` | `vdr_pow(X, 3, R)` |
| Assignment | `X = 42` | `set(X, 42)` |
| Approx equal | `A ~= B @ T` | `vdr_within_tolerance(A, B, T)` |

When either operand is VDR, both are promoted to VDR and the operation executes in exact rational arithmetic.

### Negation

```
!visited(X)                 % keep row if X is not in visited relation
```

All variables must be bound. Negation is stratified.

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

Python functions register as PLF builtins through the stdlib system. VDR math functions load automatically on startup. User functions register through `:import` or `:stdlib`.

```
:import vdr.math.number_theory.harmonic as harmonic
?- R = harmonic(100).
```

The stdlib registration specifies the PLF name, Python module and function, input/output argument types, and optional defaults. VDR is the first registered extension, not a privileged one. Any Python library registers through the same mechanism.

## VDR Arithmetic

All arithmetic defaults to exact integer rationals. Number terms auto-promote to VDR when mixed with VDR operands.

```
?- A = (1, 3), B = (1, 6), Sum = A + B.
% Sum is (1, 2) — exactly 0.5, no float noise
```

VDR builtins include `sqrt`, `sin`, `cos`, `ln`, `exp`, `arctan`, `pi`, `zeta`, plus construction, decomposition, rebase, normalize, and tolerance checking. Transcendental constants at Q335 precision (100+ correct digits) are available through the `vdr_constants` mount.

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
   add(N1, N2, S12), add(S12, N3, Total), eq(Total, (6, 1)).

% Anomaly cancellation with exact VDR
?- sm.particles.electron.charge(Qe),
   sm.particles.u.charge(Qu), sm.particles.u.color_multiplicity(Nc),
   mul(Qu, Nc, QuNc),
   sm.particles.d.charge(Qd), sm.particles.d.color_multiplicity(Ncd),
   mul(Qd, Ncd, QdNc),
   add(Qe, QuNc, S1), add(S1, QdNc, Total),
   eq(Total, (0, 1)).
```

## Tests

```
python prologify/tests/run_all.py                 # Core engine tests (turns 1-6)
python prologify/tests/test_plf_tokenizer.py       # PLF tokenizer tests
python prologify/tests/test_plf_parser.py          # PLF parser tests
python prologify/tests/test_plf_integration.py     # PLF end-to-end tests
python prologify/programs/examples/pctrm_gym.py    # 71 PCTRM constraint tests
```

| Suite | Coverage |
|-------|----------|
| Turns 1-6 | Types, mounts, analysis, engine, saturation, query API, flow, CLI, display |
| PLF tokenizer | All token types, VDR literals, decimal conversion, operators, comments |
| PLF parser | Rules, queries, expressions, operator desugaring, directives |
| PLF integration | End-to-end: parse PLF, execute against mounted data, verify results |
| PCTRM gym | 71 tests: data mounts, gauge constraints, cosmology, anomaly cancellation, batteries |

## Design Principles

**Classes are fat structs.** Data containers with helper methods. No inheritance beyond mount subclassing. No decorators. Processing lives in procedural modules.

**Programs are data.** JSON encodes terms, facts, and rules as typed dictionaries. PLF is a text layer that produces the same data structures. Both are valid inputs.

**VDR first, float second.** The exact integer rational form is truth. The float is a lossy convenience shown in parentheses.

**Every function returns errors.** Sentinel values (None, PathNotFound, empty lists). No exception-based control flow in the engine.

**Total amnesia.** Every execution is a cold start. All rows, relations, and results are built fresh. The data mounts are the persistent state.

**Registered functions are not privileged.** VDR math registers through the same stdlib mechanism as any external Python function. The engine dispatches all registered functions the same way.

## Documentation

| Document | Contents |
|----------|----------|
| [docs/plf.md](docs/plf.md) | PLF syntax: values, goals, rules, operators, directives, variable resolution |
| [docs/repl.md](docs/repl.md) | REPL: commands, session state, workflows, explain, help system |
| [docs/how_to.md](docs/how_to.md) | Practical examples: queries, joins, filters, derivation, saturation, aggregation |
| [docs/prolog_lessons.md](docs/prolog_lessons.md) | Design lessons: implementing Prolog reasoning in any language |

## Origin

Prologify is a port of the Silog engine from a Zig game engine codebase. The original system implements the same architecture — Term, Fact, Rule, KnowledgeBase as plain structs; a waterfall evaluator with pattern, builtin, relation, negation, and aggregate passes; fixed-point saturation for headed rules; and typed execution pipelines — directly integrated with a game engine's entity system, resource system, spatial queries, and navigation. The Zig implementation reads live registered struct data through a runtime type registry, with zero marshalling cost.

Prologify replaces the type registry with JSON file mounts. The evaluation semantics are identical.

## License

MIT
