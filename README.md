# prologify.py

Prolog-as-data constraint and query system for Python 3.8+.

Prologify implements Prolog's core reasoning model — term unification, pattern matching, backtracking search, relation saturation, and constraint evaluation — as pure Python data structures and procedural functions. No Prolog syntax. No parser. No interpreter. Programs are JSON files that encode terms, facts, and rules directly as typed dictionaries. Data sources are mounted as JSON files or directories and accessed through dotted path notation.

All arithmetic defaults to exact integer math through VDR (Value, Denominator, Remainder) triples. Every result shows the exact rational form first, with a lossy float export spaced after in parentheses.

## Install

```
pip install prologify
```

This installs prologify and its dependency `vdr-math` for exact rational arithmetic.

For development from source:

```
git clone <repo>
cd prologify.py
pip install -e .
```

Python 3.8+. VDR arithmetic is always available.

## Quick Start

```python
from prologify import (
    Term, Fact, Rule, RuleSet,
    MountRegistry, JsonDirMount,
    search, search_full, ask, count, query,
    v, atom, num, vdr_term, goal,
    load_rule_set,
)

# Mount data
registry = MountRegistry()
registry.register(JsonDirMount("pctrm", "data/pctrm"))
registry.register(JsonDirMount("sm", "data/sm"))

# Query: all particles with charge 2/3
result = search_full(registry, [
    Fact("sm.particles.X.charge", [vdr_term(2, 3, 0)]),
    Fact("sm.particles.X.mass", [v("Mass")]),
])
for row in result.rows:
    x_col = result.col("X")
    mass_col = result.col("Mass")
    print(row.cols[x_col].atom_str, row.cols[mass_col].to_text())

# Ask: does a channel with gauge index 3 exist?
exists = ask(registry, [
    Fact("pctrm.channels.X.gauge_index", [num(3)]),
])

# Count: how many predictions are confirmed?
n = count(registry, [
    Fact("pctrm.predictions.X.status", [atom("confirmed")]),
])

# Query with sort
sorted_result = query(registry, [
    Fact("pctrm.predictions.X.name", [v("Name")]),
    Fact("pctrm.predictions.X.id", [v("Id")]),
], sort_column="Id", ascending=True)
```

## What This Is

Prolog as a data technology was held back by Prolog language implementations. The language never had good integration into IO, UI, or system functions. It stayed a domain language.

The concepts of Prolog — term matching, constraint propagation, declarative search, fact assertion — remain unmatched for quickly asserting things and verifying constraints. No other system is as good at this class of problem.

Prologify separates the reasoning model from the language. The data structures (Term, Fact, Rule, KnowledgeBase) live as Python classes. The evaluation engine (pattern matching, unification, relation saturation) lives as procedural functions. Data sources mount as JSON files accessed through dotted paths. Programs are JSON files that encode rules directly as typed dictionaries.

The result is Prolog's full power — unification, backtracking, constraint propagation, stratified negation, aggregation, transitive closure — integrated into Python with zero bridging cost.

## Architecture

```
prologify/
  prologify.py              CLI entry point and interactive shell (legacy JSON mode)
  cli.py                    Console script entry point (pip install, PLF mode)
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
      builtins.py             Core builtin entries (eq, add, set, count, etc.)
      aliases.py              Greek letter alias data
  server/
    server.py               HTTP server with JSON API endpoints
    ui.py                   Embedded HTML/CSS/JS for web UI
  programs/
    program_loader.py       JSON program load/save (Term, Fact, Rule serialisation)
    examples/               Example query programs as JSON files and PCTRM gym
  data/
    pctrm/                  PCTRM physics data (constants, gauge, channels, cosmology, tests)
    sm/                     Standard Model data (particles, couplings, CKM, PMNS, color factors)
  tests/
    test_turn1.py           Types, mounts, path resolution, program loader
    test_turn2.py           Analysis, column map, goal classification, ordering, layering
    test_turn3.py           Evaluation engine: all pass types
    test_turn4.py           Saturation, query API, flow pipeline, helpers
    test_turn5.py           Data mounts, PCTRM queries, SM queries
    test_turn6.py           CLI, display, shell parser, integration
    test_plf_tokenizer.py   PLF tokenizer tests
    test_plf_parser.py      PLF parser tests
    test_plf_integration.py PLF end-to-end integration tests
    run_all.py              Full test suite runner
docs/
  plf.md                    PLF syntax reference
  repl.md                   REPL reference
  how_to.md                 Practical usage examples
  prolog_lessons.md         Design lessons for implementing Prolog in any language
```

## Core Concepts

### Terms

A Term is the atomic unit of the system. Each term has a type tag and one active value field.

| Type | Description | Example |
|------|-------------|---------|
| Atom | String literal | `{"type": "atom", "atom": "sword"}` |
| Variable | Bindable name (uppercase first letter) | `{"type": "variable", "variable": "X"}` |
| Number | Numeric value | `{"type": "number", "number": 42}` |
| List | List of terms | `{"type": "list", "items": [...]}` |
| Vdr | Exact rational triple [V, D, R] | `{"type": "vdr", "v": 13, "d": 264, "r": 0}` |
| VdrVec | Vector of VDR elements | `{"type": "vdr_vec", "elements": [...]}` |
| VdrMat | Matrix of VDR elements | `{"type": "vdr_mat", "rows": [[...], ...]}` |

### Facts

A Fact is a predicate with arguments. The predicate is a dotted path that addresses mounted data.

```json
{"predicate": "store.items.X.name", "args": [{"type": "variable", "variable": "Name"}]}
```

This fact says: for each item X in the store mount, bind its name field to the variable Name.

### Rules

A Rule has a head (relation name) and a body (list of goal facts). An unheaded rule (empty head) seals its output as a query result. A headed rule publishes projected rows into a named relation.

```json
{
  "head": "expensive_item",
  "head_fact": {"predicate": "expensive_item", "args": [
    {"type": "variable", "variable": "Name"},
    {"type": "variable", "variable": "Value"}
  ]},
  "body": [
    {"predicate": "store.items.X.name", "args": [{"type": "variable", "variable": "Name"}]},
    {"predicate": "store.items.X.value", "args": [{"type": "variable", "variable": "Value"}]},
    {"predicate": "gte", "args": [{"type": "variable", "variable": "Value"}, {"type": "number", "number": 50}]}
  ]
}
```

### Data Mounts

Data sources are registered by name. The first segment of a dotted path routes to the mount. Remaining segments walk into the data.

| Mount Type | Backing | Use Case |
|------------|---------|----------|
| JsonFileMount | Single JSON file | Small datasets, config |
| JsonDirMount | Directory of JSON files | Structured data collections |
| ClassMount | Python callables | APIs, computed data |
| VdrConstantMount | vdr-math Q335 constants | Transcendental values (pi, e, zeta) |

```python
from prologify import MountRegistry, JsonDirMount

registry = MountRegistry()
registry.register(JsonDirMount("pctrm", "data/pctrm"))
registry.register(JsonDirMount("sm", "data/sm"))
```

Path `pctrm.gauge.cost.SU3` loads `data/pctrm/gauge.json` and walks to `cost.SU3`.

Path `sm.particles.electron.mass` loads `data/sm/particles.json` and walks to `electron.mass`.

A path that fails to resolve returns a `PathNotFound` object with diagnostic fields: requested path, resolved depth, resolved path, and failed segment.

### Pattern Goals

A dotted predicate with uppercase segments is a pattern goal. Uppercase segments are variable positions that enumerate all matching keys. Lowercase segments and integers are literal positions that resolve directly.

| Pattern | Meaning |
|---------|---------|
| `store.items.X.name(Name)` | For each item X, bind its name to Name |
| `store.items.0.name(Name)` | Bind item 0's name to Name (no enumeration) |
| `store.items.X.value(50)` | Filter: keep only items where value equals 50 |
| `pctrm.channels.X.consumes_tangle(Tangle)` | For each channel X, bind consumes_tangle |

### Builtin Operations

| Builtin | Args | Behaviour |
|---------|------|-----------|
| `eq(A, B)` | 2 | Keep row if A equals B |
| `neq(A, B)` | 2 | Keep row if A does not equal B |
| `lt(A, B)` | 2 | Keep row if A < B |
| `lte(A, B)` | 2 | Keep row if A <= B |
| `gt(A, B)` | 2 | Keep row if A > B |
| `gte(A, B)` | 2 | Keep row if A >= B |
| `add(A, B, Out)` | 3 | Bind Out = A + B |
| `sub(A, B, Out)` | 3 | Bind Out = A - B |
| `mul(A, B, Out)` | 3 | Bind Out = A * B |
| `div(A, B, Out)` | 3 | Bind Out = A / B (zero drops row) |
| `mod(A, B, Out)` | 3 | Bind Out = A mod B |
| `set(Target, Source)` | 2 | Bind Target to Source value |
| `count(relation, Out)` | 2+ | Count rows in named relation |
| `sum(relation, Out)` | 2+ | Sum last column of named relation |
| `min(relation, Out)` | 2+ | Min of last column (no rows = drop) |
| `max(relation, Out)` | 2+ | Max of last column (no rows = drop) |

When either operand of an arithmetic or comparison builtin is a VDR term, both operands are promoted to VDR and the operation executes in exact rational arithmetic.

### VDR Builtins

| Builtin | Args | Behaviour |
|---------|------|-----------|
| `vdr_construct(V, D, R, Out)` | 4 | Build VDR(V, D, R) |
| `vdr_decompose(In, V, D, R)` | 4 | Extract V, D, R fields |
| `vdr_rebase(In, NewD, Out)` | 3 | Change denominator, preserve value |
| `vdr_normalize(In, Out)` | 2 | Canonical form |
| `vdr_to_float(In, Out)` | 2 | Lossy export to Number |
| `vdr_is_closed(In)` | 1 | Filter: keep row if R is zero |
| `vdr_sqrt(In, Depth, Out)` | 3 | Newton iteration square root |
| `vdr_pow(Base, Exp, Out)` | 3 | Exact integer exponentiation |
| `vdr_sin(In, Depth, Out)` | 3 | Taylor series sine |
| `vdr_cos(In, Depth, Out)` | 3 | Taylor series cosine |
| `vdr_ln(In, Depth, Out)` | 3 | Arctanh series natural log |
| `vdr_exp(In, Depth, Out)` | 3 | Taylor series exponential |
| `vdr_within_tolerance(Pred, Meas, Tol)` | 3 | Filter: keep if \|Pred - Meas\| <= Tol |

### Negation

Prefix a relation name with `!` to negate. `!visited(X)` keeps rows where X is not in the visited relation. Negation requires all arguments to be bound. Negation is stratified: a negated relation must be in a lower layer than the negating rule.

### Relations and Saturation

A headed rule publishes its output rows into a named relation. The saturation engine iterates all headed rules in layered order until no new relation rows appear. This implements stratified Datalog with full term unification.

Transitive closure example:

```json
{
  "rules": [
    {
      "head": "reachable",
      "head_fact": {"predicate": "reachable", "args": [
        {"type": "variable", "variable": "From"},
        {"type": "variable", "variable": "To"}
      ]},
      "body": [
        {"predicate": "graph.edges.X.from", "args": [{"type": "variable", "variable": "From"}]},
        {"predicate": "graph.edges.X.to", "args": [{"type": "variable", "variable": "To"}]}
      ]
    },
    {
      "head": "reachable",
      "head_fact": {"predicate": "reachable", "args": [
        {"type": "variable", "variable": "From"},
        {"type": "variable", "variable": "To"}
      ]},
      "body": [
        {"predicate": "reachable", "args": [
          {"type": "variable", "variable": "From"},
          {"type": "variable", "variable": "Mid"}
        ]},
        {"predicate": "reachable", "args": [
          {"type": "variable", "variable": "Mid"},
          {"type": "variable", "variable": "To"}
        ]}
      ]
    }
  ]
}
```

### Flow Derivation Chains

A RuleSet with multiple rules executes as a sequential derivation chain. Each rule runs in order. Headed rules publish to relations. Unheaded rules seal into result sets. Later rules can reference variables bound by earlier rules.

### Goal Ordering

The analysis phase reorders goals within each rule for efficiency. The ordering algorithm is greedy: at each step it places the cheapest currently-placeable goal. A pattern with an unbound variable at the record position has width equal to the number of enumerable keys. A bound variable has width 1. Builtins that require bound inputs are placed after the patterns that bind those variables.

This ordering affects performance, never meaning.

### Layering

Headed rules are assigned to layers for stratified evaluation. A rule that reads a relation is in the same layer or higher. A rule that negates or aggregates a relation is in a strictly higher layer. Mutual negation cycles are detected and rejected.

## CLI

The CLI works from a source checkout. Run from the `prologify/` directory:

```
python prologify.py mount pctrm data/pctrm          # Mount directory
python prologify.py mount-dir sm data/sm             # Same (explicit dir type)
python prologify.py mounts                           # List mounts
python prologify.py unmount pctrm                    # Remove mount

python prologify.py inspect pctrm.gauge.cost.SU3     # Resolve and print a path
python prologify.py list pctrm.gauge.cost             # List children
python prologify.py set store.items.0.name axe        # Write a value

python prologify.py query programs/examples/gauge_saturation.json     # Execute program
python prologify.py ask programs/examples/gauge_saturation.json       # True/False
python prologify.py count programs/examples/confirmed_predictions.json # Row count
python prologify.py run flow_config.json                               # Execute pipeline

python prologify.py verify                            # Run PCTRM test batteries
python prologify.py shell                             # Interactive REPL
```

When installed via pip, the `prologify` console command is also available:

```
prologify shell
prologify query programs/examples/gauge_saturation.json
```

## Interactive Shell

```
?- pctrm.hierarchy.X.name(Name), pctrm.hierarchy.X.level(Level)

Name:atom    Level:num
---------    ---------
substrate    0
subatomic    1
nuclear      2
atomic       3
molecular    4
macroscopic  5
cosmological 6
7 rows

?- pctrm.predictions.X.name(Name), pctrm.predictions.X.status(Status), eq(Status, "confirmed")

Name:atom              Status:atom
---------------------- -----------
channel_ceiling_6      confirmed
gauge_indices_from_3d  confirmed
proton_stability       confirmed
...
16 rows

?- sm.particles.electron.charge(Q)

Q:vdr
-----------------------
[-1, 1, 0]  (-1.0)
1 rows

?- .mounts
  pctrm
  sm
  vdr_constants

?- .inspect pctrm.cosmology.omega_b
[13, 264, 0]  (0.04924242424242424)

?- .quit
```

## Display Format

VDR values display the exact rational triple first, with the lossy float export in parentheses:

```
[13, 264, 0]  (0.04924242424242424)
[1, 2, 0]  (0.5)
[4, 3, 0]  (1.3333333333333333)
```

Column headers show the type tag:

```
Name:atom    Value:vdr                    Count:num
---------    ----------------------------  ---------
sword        [100, 1, 0]  (100.0)         3
shield       [50, 1, 0]  (50.0)           1
```

## Python API (Package Usage)

After `pip install prologify`, all imports come from the `prologify` package:

```python
from prologify import (
    Term, Fact, Rule, RuleSet, PathNotFound, Row, QueryResult, ResultSet,
    TermType, GoalClass, BuiltinOp, ComparisonType,
    JsonFileMount, JsonDirMount, ClassMount, MountRegistry,
    search, search_full, ask, count, query, run_flow, run_flow_rule_set,
    v, atom, num, vdr_term, goal,
    load_rule_set, save_rule_set,
)

# Mount data
registry = MountRegistry()
registry.register(JsonDirMount("pctrm", "data/pctrm"))
registry.register(JsonDirMount("sm", "data/sm"))

# Query: all particles with charge 2/3
result = search_full(registry, [
    Fact("sm.particles.X.charge", [vdr_term(2, 3, 0)]),
    Fact("sm.particles.X.mass", [v("Mass")]),
])
for row in result.rows:
    x_col = result.col("X")
    mass_col = result.col("Mass")
    print(row.cols[x_col].atom_str, row.cols[mass_col].to_text())

# Ask: does a channel with gauge index 3 exist?
exists = ask(registry, [
    Fact("pctrm.channels.X.gauge_index", [num(3)]),
])

# Count: how many predictions are confirmed?
n = count(registry, [
    Fact("pctrm.predictions.X.status", [atom("confirmed")]),
])

# Query with sort
sorted_result = query(registry, [
    Fact("pctrm.predictions.X.name", [v("Name")]),
    Fact("pctrm.predictions.X.id", [v("Id")]),
], sort_column="Id", ascending=True)
```

## VDR Integration

All arithmetic operates in exact rational arithmetic by default. Number terms auto-promote to VDR when mixed with VDR terms.

```python
from prologify import Fact, MountRegistry, search_full, v, vdr_term

# VDR(1,3) + VDR(1,6) = VDR(1,2) exactly
result = search_full(registry, [
    Fact("set", [v("A"), vdr_term(1, 3, 0)]),
    Fact("set", [v("B"), vdr_term(1, 6, 0)]),
    Fact("add", [v("A"), v("B"), v("Sum")]),
])
# Sum is VDR(1, 2) — exact, no float noise
```

Transcendental constants are available through the `vdr_constants` mount:

```python
from prologify.mount.vdr_constants_mount import VdrConstantMount

registry.register(VdrConstantMount())

pi = registry.resolve("vdr_constants.pi")       # Q335 precision
zeta3 = registry.resolve("vdr_constants.zeta3") # Apery's constant
```

## Included Data

### PCTRM (Planck Cell-Tick Remainder Model)

Sub-Standard-Model physics data from the PCTRM specification (HOWL-PHYS-66-2026). Stored as JSON files in `data/pctrm/`.

| File | Contents |
|------|----------|
| `constants.json` | beta, channel ceiling, sub-quantum floor, tree-level coupling constants |
| `gauge.json` | Channel costs, gauge indices, saturation |
| `channels.json` | 9 channel types with properties |
| `hierarchy.json` | 7 hierarchy levels |
| `cosmology.json` | Density parameters, H0 ratio, N_eff |
| `alphabet.json` | Integer alphabet (primary, secondary, structural) |
| `dk_fractions.json` | D/K separation fractions across domains |
| `predictions.json` | 17 predictions with status and values |
| `falsification.json` | 16 falsification criteria |
| `problems.json` | 19 open problems with dependencies |
| `papers.json` | Paper dependency graph |
| `derivation_phases.json` | 9 derivation priority phases |
| `tests/*.json` | 5 VDR test batteries (146 tests total) |

### Standard Model

Particle physics reference data from CODATA 2022 and PDG 2024. Stored as JSON files in `data/sm/`.

| File | Contents |
|------|----------|
| `particles.json` | 17 particles: mass, charge, isospin, color multiplicity, spin, width |
| `couplings.json` | alpha_em, alpha_s, sin2_theta_W, G_F, VEV |
| `ckm.json` | CKM matrix: Wolfenstein parameters and all 9 elements |
| `pmns.json` | PMNS mixing angles and mass-squared differences |
| `beta_coefficients.json` | One-loop SM beta function coefficients |
| `color_factors.json` | QCD Casimir operators: C_F, C_A, T_F |

All values are stored as VDR dictionaries (`{"v": int, "d": int, "r": int}`) for exact rational representation.

## Example Programs

### Gauge Saturation Verification

Verifies that the SM gauge group SU(3) x SU(2) x U(1) saturates the channel ceiling: 3 + 2 + 1 = 6.

```
python prologify.py query programs/examples/gauge_saturation.json
```

Produces 1 row if saturation holds. Produces 0 rows if it does not.

### Anomaly Cancellation

Verifies that the sum of electric charges times color multiplicity across one generation equals exactly zero: Q_e + 3*Q_u + 3*Q_d = -1 + 3*(2/3) + 3*(-1/3) = 0.

```
python prologify.py query programs/examples/anomaly_cancellation.json
```

With VDR arithmetic, the result is exactly `[0, 1, 0]` — zero with no rounding error.

### Confirmed Predictions

Lists all PCTRM predictions with status "confirmed".

```
python prologify.py query programs/examples/confirmed_predictions.json
```

### Immediate Falsifiers

Lists all falsification criteria with severity "immediate".

```
python prologify.py query programs/examples/immediate_falsifiers.json
```

## Tests

From the repo root:

```
python prologify/tests/run_all.py
```

| Suite | Coverage |
|-------|----------|
| Turn 1 | Types, mounts, path resolution, program loader, JSON round-trips |
| Turn 2 | Analysis, column map, goal classification, ordering, layering |
| Turn 3 | Pattern enumeration, builtin arithmetic, relations, negation, aggregates |
| Turn 4 | Saturation (transitive closure), query API, flow pipeline, sort, format |
| Turn 5 | PCTRM mount queries, SM mount queries, VDR constant mount |
| Turn 6 | CLI display, shell parser, config, integration (end-to-end programs) |

## PCTRM Constraint Gymnasium

A comprehensive test harness that exercises the full system against PCTRM physics data:

```
python prologify/programs/examples/pctrm_gym.py
```

Runs 71 tests across 8 sections: data mount verification, direct queries, program file execution, gauge structure constraints, cosmological parameter constraints, anomaly cancellation, enumeration patterns, and test battery verification. 100% pass rate.

## Design Principles

**Classes are fat structs.** Each class is a data container with helper methods. No inheritance hierarchy beyond mount subclassing. No decorators. Methods are helper-level only. Processing that ties everything together lives in procedural modules.

**Python builtins are preferred.** Lists, dicts, sets, and ints are the most tested software. Custom classes exist only for domain types that builtins cannot represent.

**Programs are JSON, not text.** No Prolog syntax to parse. The JSON structure directly encodes terms, facts, and rules as typed dictionaries. If the type field does not match a known TermType, the load fails with the bad value named. Strict format because this system constructs logical systems, not expressive language.

**VDR first, float second.** Every result shows the exact integer rational form first. The lossy float export appears in parentheses after, for readability. The exact form is truth. The float is a convenience.

**Every function returns errors, never uses catch.** Error conditions return sentinel values (None, PathNotFound, empty lists). No exception-based control flow in the engine.

**Total amnesia.** Every execution is a cold start. All rows, relations, and results are built fresh. Nothing persists between queries. The data mounts are the persistent state.

## Origin

Prologify is a port of the Silog engine from a Zig game engine codebase. The original system implements the same architecture — Term, Fact, Rule, KnowledgeBase as plain structs; a waterfall evaluator with pattern, builtin, relation, negation, and aggregate passes; fixed-point saturation for headed rules; and typed execution pipelines — directly integrated with a game engine's entity system, resource system, spatial queries, and navigation. The Zig implementation reads live registered struct data through a runtime type registry, with zero marshalling cost.

Prologify replaces the type registry with JSON file mounts. The evaluation semantics are identical. The same programs that run in the Zig engine run in prologify with the data mounted as JSON.

## PLF Syntax

Prologify includes PLF (Prologify Language Format), a text syntax for writing queries, rules, and directives without constructing JSON by hand. PLF is not a programming language. It is a thin text layer over the JSON program model. The parser translates PLF text into the same data structures the engine executes.

```
% Query: particles with charge > 1/3
?- sm.particles.X.charge(Q), Q > (1, 3), sm.particles.X.name(Name).

% Derive a relation
heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).

% Assignment with expression
?- A = (1, 3), B = (1, 6), Sum = A + B.
```

Decimals are converted to exact VDR at parse time (`3.14` becomes `VDR(157, 50)`). All PLF operators (`+`, `-`, `*`, `/`, `**`, `==`, `!=`, `<`, `>`, `<=`, `>=`, `~=`) desugar to named builtin calls.

Full reference: [docs/plf.md](docs/plf.md)

## REPL

The interactive REPL executes PLF syntax with session state. Mounts, imports, and derived relations accumulate across commands.

```
prologify
```

```
?- :mount sm "data/sm"
Mounted 'sm' -> data/sm (directory)

?- sm.particles.X.name(Name), sm.particles.X.charge(Q), Q > (1, 3).

Name:atom  Q:vdr
---------  ----------
u          (2, 3)  (0.6667)
c          (2, 3)  (0.6667)
t          (2, 3)  (0.6667)
3 rows

?- :help sqrt
?- explain 'sm.particles.X.charge(Q), Q > (1, 3)'
```

Features: data mount management, Python function import, headed rule definition with saturation, query history with readline, help system with search, explain system for query analysis, file load/save, and one-shot query execution from the command line.

Full reference: [docs/repl.md](docs/repl.md)

## Web Server

Start a browser-based interface for prologify:

```
prologify serve
prologify serve --port 9090
```

Provides a query editor with PLF syntax, result table display, mount management panel, and a path browser for exploring mounted data. No external JavaScript dependencies. All endpoints return JSON for programmatic access.

## Documentation

| Document | Contents |
|----------|----------|
| [README.md](README.md) | Overview, install, quick start, architecture, core concepts |
| [docs/plf.md](docs/plf.md) | PLF syntax reference: values, goals, rules, operators, directives, variable resolution |
| [docs/repl.md](docs/repl.md) | REPL reference: commands, session state, workflows, keyboard shortcuts |
| [docs/how_to.md](docs/how_to.md) | Practical examples: queries, joins, filters, derivation, saturation, aggregation |
| [docs/prolog_lessons.md](docs/prolog_lessons.md) | Design lessons: implementing Prolog reasoning in any language |

## License

MIT
