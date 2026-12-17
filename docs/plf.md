# PLF Syntax Reference

PLF (Prologify Language Format) is a text syntax for prologify queries, rules, and directives. PLF is not a programming language. It is a thin text layer over the existing JSON program model and the Python/VDR runtime. The parser translates PLF text into the same Term, Fact, Rule, and RuleSet data structures the engine executes. No new AST or IR is created.

## File Format

PLF files use the `.plf` extension. A file is a sequence of directives, rules, and queries, executed top to bottom. Directives are processed first (mounts, imports). Headed rules are registered for saturation. Queries execute after saturation and print results.

```
% example.plf

:mount sm "data/sm"
:mount pctrm "data/pctrm"

% Derive a relation
heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).

% Query it
?- heavy(Name, Mass).
```

## Comments

```
% This is a comment. Everything from % to end of line is ignored.
?- sm.particles.X.name(Name).  % Inline comment after a statement.
```

The `%` character is a comment when it appears at the start of a line or after whitespace with no preceding expression. When `%` appears between two values in an expression context, it is the modulo operator.

## Values

### Integers

```
42
-7
0
1000000
```

Integers are stored as Number terms with float representation. In arithmetic with VDR operands, they auto-promote to VDR(n, 1, 0).

### Decimals

```
3.14         % becomes VDR(157, 50)
-1.5         % becomes VDR(-3, 2)
0.001        % becomes VDR(1, 1000)
2.998e8      % becomes VDR(2998, 1) * 10^5
1.5e-3       % becomes VDR(15, 10000)
```

Decimal numbers are converted to exact VDR at parse time through `parse_decimal`. No floating-point value is ever created. The text `3.14` becomes `VDR(314, 100)`, which GCD-reduces to `VDR(157, 50)`. This conversion happens in the tokenizer, before parsing.

### VDR Literals

```
(1, 3)          % VDR(1, 3, 0) — exact 1/3
(13, 264, 0)    % VDR(13, 264, 0) — explicit three-component
(2, 3, (1, 7))  % VDR(2, 3, Remainder) — nested remainder
```

VDR literals use parenthesised comma-separated integers. The first integer is the numerator (V), the second is the denominator (D), and the optional third is the remainder (R, default 0). D must be nonzero.

### Strings and Atoms

```
"confirmed"     % quoted atom — always a string literal
"hello world"   % spaces allowed inside quotes
electron        % bare lowercase — resolved against data first, atom if no match
```

Quoted strings are always atoms. Bare lowercase identifiers are resolved against mounted data before being treated as atoms.

### Variables

```
Name            % variable if no data key matches at this path position
X               % variable if no data key matches
?X              % always a variable — forced by ? prefix
?Name           % always a variable
```

There is no uppercase/lowercase convention for variables. The parser resolves each bare identifier against the mounted data. If the name matches a key in the data at the current path position, it is a literal. If it does not match, it is a variable. The `?` prefix forces variable treatment regardless of data matches.

### Lists

```
[1, 2, 3]
[(1, 3), (2, 7), (1, 2)]
["alpha", "beta", "gamma"]
[]
```

Lists can contain any mix of value types.

## Goals

### Pattern Goals

A dotted predicate resolves a path against mounted data. The parenthesised argument binds the value at the leaf position or filters if already bound.

```
sm.particles.X.charge(Charge)       % enumerate all particles, bind charge
sm.particles.electron.mass(Mass)    % resolve one particle, bind mass
pctrm.predictions.X.status("confirmed")  % enumerate, filter by status
store.items.0.name(Name)            % resolve by integer index
```

A variable segment in the path causes enumeration over all children at that position. A literal segment resolves directly. The analysis phase probes the mount to determine whether an uppercase segment is a variable or a data key.

### Builtin Goals (Named Form)

```
eq(A, B)                % keep row if A equals B
neq(A, B)               % keep row if A does not equal B
lt(A, B)                % keep row if A < B
lte(A, B)               % keep row if A <= B
gt(A, B)                % keep row if A > B
gte(A, B)               % keep row if A >= B
add(A, B, Out)           % bind Out = A + B
sub(A, B, Out)           % bind Out = A - B
mul(A, B, Out)           % bind Out = A * B
div(A, B, Out)           % bind Out = A / B (zero drops row)
mod(A, B, Out)           % bind Out = A mod B
set(Target, Source)      % bind Target to Source value
```

### Builtin Goals (Operator Form)

```
Charge > (1, 3)         % gt(Charge, VDR(1,3,0))
Mass < (1, 1)           % lt(Mass, VDR(1,1,0))
Price >= 100            % gte(Price, 100)
A == B                  % eq(A, B)
A != B                  % neq(A, B)
A <= B                  % lte(A, B)

Sum = A + B             % add(A, B, Sum)
Diff = A - B            % sub(A, B, Diff)
Product = A * B         % mul(A, B, Product)
Ratio = A / B           % div(A, B, Ratio)
Rem = A % B             % mod(A, B, Rem)
```

The named forms and operator forms are interchangeable. The parser translates operators into the named form before execution.

### Assignment

```
X = 42                  % set(X, 42)
X = (1, 3)              % set(X, VDR(1,3,0))
R = sqrt(X, 10)         % sqrt(X, 10, R) — function call with output binding
Sum = A + B * C         % mul(B, C, _t1), add(A, _t1, Sum)
```

Assignment with `=` binds the left variable to the right value. When the right side is an expression, the parser generates temporary variables for intermediate computations. When the right side is a function call, the left variable is appended as the output argument.

### Negation

```
!visited(X)             % keep row if X is not in the visited relation
!formulary.plans.Plan.approved.Med
```

Prefix `!` on any goal. All variables in the negated goal must be bound. Negation is stratified: a negated relation must be fully computed before the negating rule executes.

### Aggregates

```
count(relation_name, N)
sum(relation_name, Total)
min(relation_name, Lo)
max(relation_name, Hi)
```

Aggregates operate on named relations. The first argument is the relation name as an atom. The last argument is the output variable. Middle arguments filter which rows participate.

### Registered Functions

Functions imported through `:import` or loaded through `:stdlib` are callable as goals.

```
R = sqrt(X, 10)
R = harmonic(100)
S = sin(Angle, 16)
```

The function call syntax `R = fn(args)` translates to `fn(args, R)` where R is appended as the output argument.

## Rules

### Queries (Unheaded Rules)

```
?- goal1, goal2, goal3.
```

A query executes a comma-separated list of goals and displays the result. Period-terminated.

### Headed Rules (Derivation)

```
reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To).
reachable(From, To) :- reachable(From, Mid), reachable(Mid, To).
```

A headed rule publishes its output rows into a named relation. The head names the relation and specifies which columns are projected. Multiple rules with the same head name contribute to the same relation. The saturation engine iterates all headed rules until no new rows appear.

### Mixed Files

A `.plf` file can contain directives, headed rules, and queries in any order. Execution proceeds top to bottom: directives are processed first, headed rules are registered, saturation runs, then queries execute.

```
:mount graph "data/graph"

reachable(From, To) :- graph.edges.X.from(From), graph.edges.X.to(To).
reachable(From, To) :- reachable(From, Mid), reachable(Mid, To).

?- reachable("a", To).
```

## Operators

### Arithmetic Operators

| Operator | Syntax | Maps To | Precedence |
|---|---|---|---|
| Exponentiation | `A ** B` | `vdr_pow(A, B, Out)` | 2 (tightest) |
| Multiplication | `A * B` | `mul(A, B, Out)` | 3 |
| Division | `A / B` | `div(A, B, Out)` | 3 |
| Modulo | `A % B` | `mod(A, B, Out)` | 3 |
| Floor Division | `A // B` | `floordiv(A, B, Out)` | 3 |
| Dot Product | `A . B` | `dot(A, B, Out)` | 3 |
| Matrix Multiply | `A @ B` | `matmul(A, B, Out)` | 3 |
| Addition | `A + B` | `add(A, B, Out)` | 4 |
| Subtraction | `A - B` | `sub(A, B, Out)` | 4 |

### Comparison Operators

| Operator | Syntax | Maps To |
|---|---|---|
| Equal | `A == B` | `eq(A, B)` |
| Not Equal | `A != B` | `neq(A, B)` |
| Less Than | `A < B` | `lt(A, B)` |
| Less or Equal | `A <= B` | `lte(A, B)` |
| Greater Than | `A > B` | `gt(A, B)` |
| Greater or Equal | `A >= B` | `gte(A, B)` |
| Approx Equal | `A ~= B @ T` | `vdr_within_tolerance(A, B, T)` |

### Extended Operators

| Operator | Syntax | Description |
|---|---|---|
| Absolute Value | `\|X\|` | `abs(X, Out)` |
| Factorial | `N!` | `factorial(N, Out)` — postfix |
| Vector Norm | `\|\|V\|\|` | `sqrt(norm_sq(V))` |
| Transpose | `M'` | `transpose(M, Out)` — postfix |

### Chained Comparisons

```
0 < X < 1               % gt(X, 0), lt(X, 1)
A <= B <= C              % lte(A, B), lte(B, C)
(1, 3) <= Charge <= (2, 3)
```

Chained comparisons desugar to multiple pairwise comparisons joined by implicit conjunction.

### Set Operations

```
X in [1, 2, 3, 5, 7]       % membership test: disjunction of eq checks
X not_in [4, 6, 8]          % exclusion: conjunction of neq checks
I in 1..100                 % range: enumerate I from 1 to 100 inclusive
I in 0..2..20               % range with step: 0, 2, 4, ..., 20
```

### Summation and Product

```
Result = sum(I, 1, 100, I ** 2)     % sum of i^2 from 1 to 100
Result = prod(I, 1, 10, I)          % product of i from 1 to 10 (10!)
```

The first argument is the index variable. The second and third are bounds. The fourth is the expression evaluated per step.

## Directives

### :mount

```
:mount sm "data/sm"                  % mount directory (auto-detected)
:mount config "config.json"          % mount single file (auto-detected)
:mount constants vdr_constants       % mount VDR Q335 constants
:mount api class mymodule.api_mount  % mount Python callable
```

Register a data source by name. The first segment of any dotted path in a query routes to the mount with that name.

### :unmount

```
:unmount sm
```

Remove a mount from the registry.

### :mounts

```
:mounts
```

List all currently registered mounts.

### :import

```
:import vdr.math.number_theory.harmonic as harmonic
:import mymodule.my_function as my_fn
```

Make a Python function available as a PLF builtin. The function is called with VDR-promoted arguments. The return value is bound to the output variable.

### :stdlib

```
:stdlib extensions/physics_helpers.json
```

Load a function registration file. All functions in the file become available as PLF builtins. User-supplied extension files are JSON. Built-in stdlib files are Python modules loaded automatically.

### :inspect

```
:inspect pctrm.gauge.cost.SU3
```

Resolve a dotted path and print the value.

### :list

```
:list pctrm.gauge.cost
```

List children at a dotted path.

### :set

```
:set pctrm.constants.beta (1, 137)
:set store.items.0.price 50
```

Write a value to a mounted data source.

### :load

```
:load setup.plf
```

Load and execute a PLF file within the current session. Mounts, imports, and rules from the file are added to the session state.

### :save

```
:save output.plf
```

Save the current session's mount directives and headed rules to a PLF file.

### :alias

```
:alias α alpha
:alias Δ Delta
```

Define a bidirectional alias. The REPL accepts either form in input.

### :help

```
:help                   % show command summary
:help sqrt              % show documentation for sqrt
:help math              % show math function categories
:help ? matrix          % search all help entries for "matrix"
```

### :quit

```
:quit
:exit
```

Exit the REPL.

## Variable Resolution Order

For each bare identifier (no `?` prefix, no quotes):

1. Check if it appears as a path segment in any currently mounted data source (the analysis phase calls `list_children` on the parent path).
2. If it matches a mounted key, treat it as a literal atom.
3. If it matches a registered builtin or imported function name, treat it as a function name.
4. Otherwise, treat it as a variable and assign a column index.

The `?` prefix forces variable treatment regardless of data matches. Quoted strings are always atoms.

## Disambiguation Summary

| Input | Resolution | Rationale |
|---|---|---|
| `electron` in `sm.particles.electron.mass(M)` | Literal | matches key in `sm.particles` |
| `X` in `sm.particles.X.mass(M)` | Variable | no key `X` in `sm.particles` |
| `?X` in `sm.particles.?X.mass(M)` | Variable | forced by `?` prefix |
| `U1` in `pctrm.gauge.index.U1` | Literal | matches key in `pctrm.gauge.index` |
| `Name` in result position | Variable | not in any mount path |
| `harmonic` after `:import ... as harmonic` | Function | matches registered import |
| `42` | Integer literal | numeric |
| `3.14` | VDR(157, 50) via parse_decimal | immediate VDR conversion |
| `(2, 3)` | VDR(2, 3, 0) | VDR tuple syntax |
| `"confirmed"` | Atom string | quoted is always atom |

## Float Handling

PLF does not have floating-point numbers. Any numeric token containing `.` or `e`/`E` is immediately converted to a VDR through `parse_decimal` at tokenize time. The text `3.14` becomes `VDR(314, 100)` which GCD-reduces to `VDR(157, 50)`. The text `1.5e-3` becomes `VDR(15, 10000)` which GCD-reduces to `VDR(3, 2000)`. No float value exists anywhere in the system at any point.

## Registered Functions

### Registration Format

Each importable function is registered with these fields:

- `plf_name`: the name used in PLF goals
- `module`: Python module path
- `function`: Python function name within the module
- `args_in`: list of input argument specs (name, type, optional default)
- `args_out`: list of output argument specs (name, type)
- `category`: help system category
- `method`: (optional) True if the function is called as `arg0.method(arg1, ...)`
- `filter`: (optional) True if the function has no output args (row kept/dropped)

### Method vs Function

The `method` flag controls dispatch. When True, the first input argument is treated as `self` and the function is called as `arg0.function_name(arg1, ...)`. When False, the function is called as `module.function_name(arg0, arg1, ...)`. This handles VDR methods (`normalize`, `rebase`) and matrix/vector methods (`det`, `inv`, `dot`) without special-casing.

### User Extensions

Create a JSON registration file with the same format and load it:

```
:stdlib extensions/my_functions.json
```

The file format is identical to the built-in registration files. Any Python function that follows the registration format is callable from PLF goals.
