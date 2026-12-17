# Prologify REPL

The prologify REPL is an interactive environment for executing PLF queries, defining rules, mounting data, and exploring mounted data structures.

## Starting the REPL

After `pip install prologify`:

```
prologify
```

From a source checkout:

```
python prologify/cli.py
```

Or explicitly:

```
prologify repl
```

## Session State

The REPL accumulates state across commands within a session:

- **Mounts** persist until unmounted or the session ends.
- **Imports** persist for the session.
- **Headed rules** accumulate. Relations grow through saturation as new rules are added.
- **Last result** is available as `_last` (the most recent QueryResult).
- **History** is saved to `~/.prologify_history` if readline is available.

## Commands

### Queries

```
?- sm.particles.X.name(Name), sm.particles.X.charge(Charge).
```

Execute a sequence of comma-separated goals. Period-terminated. Results display as a formatted table.

### Headed Rules

```
heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).
```

Define a rule that publishes to a named relation. The rule is registered immediately. Saturation runs before the next query executes. Multiple rules with the same head name contribute to the same relation.

### Mount Management

```
:mount sm "data/sm"                  Mount a directory
:mount config "config.json"          Mount a single file
:mount constants vdr_constants       Mount VDR Q335 constants
:mount api class mymodule.api_mount  Mount a Python callable
:unmount sm                          Remove a mount
:mounts                              List all mounts
```

Mounts persist for the session. Any query can reference any mounted data source by its mount name as the first path segment.

### Data Inspection

```
:inspect pctrm.gauge.cost.SU3       Resolve a path and print the value
:list pctrm.gauge.cost               List children at a path
:set pctrm.constants.beta (1, 137)   Write a value
```

The inspect command resolves a dotted path and prints the result. VDR values display as `(V, D, R)  (float)`. The list command shows available child keys. The set command writes a value back through the mount.

### Imports

```
:import vdr.math.number_theory.harmonic as harmonic
```

Import a Python function and make it available as a PLF builtin. After import, `harmonic(100)` is callable in goals.

### File Operations

```
:load setup.plf          Load and execute a PLF file
:save session.plf         Save current mounts and rules to a file
```

Loading a file adds its mounts, imports, and rules to the current session. Saving writes the current session state as a reproducible PLF file.

### Help

```
:help                    Command summary
:help sqrt               Documentation for a specific function
:help math               List functions in the math category
:help operators          List all operators
:help syntax             PLF syntax reference
:help ? matrix           Search all help entries for a keyword
```

The help system loads documentation lazily from built-in Python data files. Each entry includes syntax, arguments, return type, examples, and related entries.

### Explain

```
explain 'sm.particles.X.charge(Q), Q > (1, 3)'
```

Explain how the engine will execute a goal list. Shows goal types, mount paths, column bindings, width estimates, and execution order after optimisation.

### Session Control

```
:quit                    Exit the REPL
:exit                    Exit the REPL
```

## Result Display

Query results display as formatted tables with column headers showing the type tag:

```
?- sm.particles.X.name(Name), sm.particles.X.charge(Charge)

Name:atom    Charge:vdr
---------    ----------
electron     (-1, 1)  (-1.0)
u            (2, 3)  (0.6667)
d            (-1, 3)  (-0.3333)
...
17 rows
```

VDR values display the exact rational form first, with the lossy float in parentheses after.

## Expression Syntax

The REPL supports full PLF expression syntax. Arithmetic expressions with `=` generate the appropriate builtin goals.

```
?- X = 10, Y = 20, Sum = X + Y.

X:num  Y:num  Sum:num
-----  -----  -------
10     20     30
1 rows

?- A = (1, 3), B = (1, 6), C = A + B.

A:vdr            B:vdr            C:vdr
-----------      -----------      ----------
(1, 3)  (0.333)  (1, 6)  (0.167)  (1, 2)  (0.5)
1 rows
```

## Operator Syntax

All PLF operators work in the REPL. See `docs/plf.md` for the full operator reference.

```
?- sm.particles.X.charge(Q), Q > (1, 3), sm.particles.X.name(Name).
?- Pred ~= Meas @ (1, 1000).
?- R = (2, 1) ** 10.
```

## Workflow Example

A typical interactive session:

```
prologify REPL (PLF syntax)
Type :help for commands, :quit to exit.

?- :mount sm "data/sm"
Mounted 'sm' -> data/sm (directory)

?- :mount pctrm "data/pctrm"
Mounted 'pctrm' -> data/pctrm (directory)

?- :list sm.particles
  electron
  muon
  tau
  ...

?- :inspect sm.particles.electron.mass
(5109989461, 10000000000000)  (0.000510998946...)

?- sm.particles.X.name(Name), sm.particles.X.charge(Q), Q > (1, 3).

Name:atom  Q:vdr
---------  ----------
u          (2, 3)  (0.6667)
c          (2, 3)  (0.6667)
t          (2, 3)  (0.6667)
3 rows

?- heavy(Name, Mass) :- sm.particles.X.name(Name), sm.particles.X.mass(Mass), Mass > (1, 1).
Rule: heavy(Name, Mass)

?- heavy(Name, Mass).

Name:atom  Mass:vdr
---------  --------
...

?- explain 'sm.particles.X.charge(Q), Q > (1, 3)'

  Statement Analysis (2 goals):

  Goal 1: sm.particles.X.charge
    Type:     Pattern (enumerate)
    Mount:    sm
    Path:     sm -> particles -> [X: enumerate 17 keys] -> charge
    Binds:    X (column 0), Q (column 1)
    Width:    17 (one row per key)

  Goal 2: Q > (1, 3)
    Type:     Builtin comparison (gt)
    Uses:     Q (column 1)
    Effect:   Filter -- keeps or drops rows

?- :help sqrt

  sqrt -- Square Root (Newton Iteration)
  Category: math.transcendental

  Syntax:
    Result = sqrt(Value, Depth)

  Arguments:
    Value        : vdr       Value to take square root of.
    Depth        : int       Newton iteration count. (default: 10)

  Returns:
    vdr       Exact rational approximation of sqrt(Value)

  Examples:
    R = sqrt((2, 1), 10)  ->  (6369051672525773, 4503599627370496)  (1.414...)

?- :save session.plf
Saved to session.plf

?- :quit
```

## Running PLF Files

Execute a PLF file from the command line:

```
prologify run example.plf
```

Or load it from within the REPL:

```
:load example.plf
```

## One-Shot Queries

Execute a single query from the command line:

```
prologify query "?- sm.particles.X.name(Name)."
```

## Web Server

Start the web server for browser-based access:

```
prologify serve
prologify serve --port 9090
```

The web UI provides a query editor, result table, mount management panel, and a path browser for exploring mounted data.

## Keyboard Shortcuts

- **Ctrl+D**: Exit the REPL (same as `:quit`)
- **Up/Down arrows**: Navigate command history (requires readline)
- **Ctrl+C**: Cancel current input line

## Built-in Stdlib

The REPL automatically loads the VDR math stdlib on startup. All VDR transcendental functions, number theory functions, combinatorial functions, and linear algebra operations are available without explicit import. These include: `sqrt`, `sin`, `cos`, `ln`, `exp`, `arctan`, `pi`, `zeta`, `harmonic`, `factorial`, `binom`, `catalan`, `totient`, `gcd`, `lcm`, `det`, `inv`, `solve`, `dot`, `norm_sq`, `trace`, `rank`, `rref`, `normalize`, `rebase`, `to_float`, `to_decimal`, `abs`, `neg`, and `transpose`.

## Error Handling

Parse errors display with line and column numbers:

```
Parse error: L1:15: expected ) after arguments
```

Runtime errors display the goal that failed:

```
PLF: sqrt: argument 0 (value) is unbound
```

Path resolution failures display diagnostic information:

```
Path not found: 'sm.particles.nonexistent.mass'
  Resolved to: 'sm.particles' (depth 2)
  Failed at segment: 'nonexistent'
```
