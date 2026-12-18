# Prologify API Reference

Complete reference for all modules, classes, and functions in the prologify package.

## Core Type System

### `core/enums.py`

Integer constant classes. No decorators, no inheritance.

#### TermType

Tags the active field on a Term.

| Constant | Value | Active Field |
|----------|-------|-------------|
| `Atom` | 0 | `atom_str` |
| `Variable` | 1 | `variable_name` |
| `Number` | 2 | `number_value` |
| `List` | 3 | `list_items` |
| `Vdr` | 4 | `vdr_value` |
| `VdrVec` | 5 | `vdr_vec_value` |
| `VdrMat` | 6 | `vdr_mat_value` |

#### GoalClass

Classifies an analyzed goal for engine dispatch.

| Constant | Value | Meaning |
|----------|-------|---------|
| `Pattern` | 0 | Dotted path resolved against mounted data |
| `BuiltinFunction` | 1 | Arithmetic, comparison, or VDR operation |
| `Relation` | 2 | Join against accumulated relation rows |
| `Negation` | 3 | Keep rows where no match exists |
| `Aggregate` | 4 | count/sum/min/max over a relation |
| `ZeroRows` | 5 | Invalid goal, produces no rows |

#### BuiltinOp

Enumerates all built-in operations. Values 0-5 are comparisons, 6-10 are arithmetic, 11 is set, 12-15 are aggregates, 16-43 are VDR operations.

#### ComparisonType

Tags comparison kind: `eq`, `neq`, `gt`, `gte`, `lt`, `lte`.

#### PrologOperation

Flow pipeline operation types: `NoneOp`, `SilogQuery`, `SilogCount`, `SilogAsk`, `TestBool`.

#### LeafKind

Tags the Python type of a resolved mount value: `int_val`, `float_val`, `str_val`, `bool_val`, `list_val`, `dict_val`, `vdr_val`.

---

### `core/types.py`

Data container classes. No inheritance hierarchy.

#### Term

A single value in a fact, rule, or query. One field is active based on `term_type`.

**Factory methods:**

| Method | Returns | Description |
|--------|---------|-------------|
| `Term.init_atom(s)` | Term | Atom with string value |
| `Term.init_variable(name)` | Term | Unbound variable |
| `Term.init_number(n)` | Term | 64-bit float number |
| `Term.init_list(items)` | Term | List of Term items |
| `Term.init_vdr(v, d, r=0)` | Term | VDR triple from integers |
| `Term.init_vdr_from_obj(vdr_obj)` | Term | VDR from existing VDR object |
| `Term.init_vdr_vec(vec_obj)` | Term | VDR vector |
| `Term.init_vdr_mat(mat_obj)` | Term | VDR matrix |

**Instance methods:**

| Method | Returns | Description |
|--------|---------|-------------|
| `is_unbound()` | bool | True if this Term is a Variable (the unbound sentinel) |
| `to_vdr()` | VDR or None | Promote Number to VDR. Returns existing VDR. Returns None for non-numeric types |
| `equals(other)` | bool | Value equality. VDR(2,4) equals VDR(1,2) |
| `to_text()` | str | Human-readable string with type prefix |
| `to_float()` | float or None | Lossy float export for Number and VDR terms |

#### Fact

A predicate string with a list of Term arguments. Represents one goal in a rule body.

| Field | Type | Description |
|-------|------|-------------|
| `predicate` | str | Goal name, may be dotted for patterns |
| `args` | list[Term] | Argument terms |

#### Rule

A head-body pair. Unheaded rules have empty `head`.

| Field | Type | Description |
|-------|------|-------------|
| `head` | str | Relation name, empty for queries |
| `head_fact` | Fact | Head arguments for projection |
| `body` | list[Fact] | Goal list |

#### RuleSet

Named collection of Rule objects.

| Field | Type | Description |
|-------|------|-------------|
| `name` | str | Set name |
| `rules` | list[Rule] | Rules in execution order |

#### PathNotFound

Sentinel for failed path resolution. Carries diagnostic information.

| Field | Type | Description |
|-------|------|-------------|
| `requested_path` | str | Full path that was requested |
| `resolved_depth` | int | How many segments resolved before failure |
| `resolved_path` | str | Path that resolved successfully |
| `failed_segment` | str | Segment where resolution failed |

**Method:** `to_text()` returns a formatted diagnostic string.

#### Row

One row of column bindings in a query result.

| Field | Type | Description |
|-------|------|-------------|
| `cols` | list[Term] | Column values, indexed by column number |

#### PatternTemplate

Template for reconstructing grounded paths from query results.

| Field | Type | Description |
|-------|------|-------------|
| `segments` | list[str] | Path segments |
| `hole_columns` | list[int] | Column index for each variable segment, -1 for literals |
| `leaf_column` | int | Column index for the leaf value |

#### QueryResult

Engine output: columns and rows.

| Method | Returns | Description |
|--------|---------|-------------|
| `col(name)` | int or None | Column index by name |
| `row_count()` | int | Number of rows |
| `number_at(row, col_name)` | float or None | Float value at position |
| `text_at(row, col_name)` | str or None | String value at position |
| `vdr_at(row, col_name)` | VDR or None | VDR object at position |

#### ResultSet

Sealed output of one unheaded statement in a flow. Extends QueryResult with pattern templates.

| Method | Returns | Description |
|--------|---------|-------------|
| `col(name)` | int or None | Column index by name |
| `get(row, col_name)` | Term or None | Term at position |
| `path_of(row, template_index)` | str or None | Reconstruct grounded path from template with row values substituted |

---

## Mount System

### `mount/data_mount.py`

#### DataMount

Base class for all data sources. All methods return PathNotFound or empty by default.

| Method | Returns | Description |
|--------|---------|-------------|
| `resolve_path(segments)` | value or PathNotFound | Resolve a list of path segments to a value |
| `list_children(segments)` | list[str] | List child keys at the path |
| `set_value(segments, value)` | bool | Write a value at the path |

---

### `mount/mount_registry.py`

#### MountRegistry

Central routing table. Routes dotted paths to the correct mount.

| Method | Returns | Description |
|--------|---------|-------------|
| `register(mount)` | None | Register a DataMount by its `mount_name` |
| `unregister(mount_name)` | bool | Remove a mount. Returns True if it existed |
| `resolve(dotted_path)` | value or PathNotFound | Split on dots, route first segment to mount, pass rest |
| `list_children(dotted_path)` | list[str] | List children. Empty path returns mount names |
| `set_value(dotted_path, value)` | bool | Write a value through the mount |

---

### `mount/json_file_mount.py`

#### JsonFileMount

DataMount backed by a single JSON file. Loads entire file into memory.

| Method | Returns | Description |
|--------|---------|-------------|
| `__init__(mount_name, file_path)` | | Constructor |
| `load()` | bool | Read JSON file into `self.data` |
| `save()` | bool | Write `self.data` back to file |
| `resolve_path(segments)` | value or PathNotFound | Walk dicts by key, lists by integer index |
| `list_children(segments)` | list[str] | Sorted dict keys or list index strings |
| `set_value(segments, value)` | bool | Set leaf value in the in-memory data |

---

### `mount/json_dir_mount.py`

#### JsonDirMount

DataMount backed by a directory of JSON files. First segment selects the file (without `.json` extension). Files are cached after first load.

| Method | Returns | Description |
|--------|---------|-------------|
| `__init__(mount_name, dir_path)` | | Constructor. Resolves dir_path via path fallback |
| `resolve_path(segments)` | value or PathNotFound | First segment selects file, rest walk into data |
| `list_children(segments)` | list[str] | Empty segments lists file keys. Otherwise walks data |
| `set_value(segments, value)` | bool | Set value in cached data |
| `clear_cache()` | None | Force reload on next access |
| `save_all()` | None | Write all cached files to disk |

---

### `mount/class_mount.py`

#### ClassMount

DataMount backed by callable functions.

| Method | Returns | Description |
|--------|---------|-------------|
| `__init__(mount_name, getter, setter, lister)` | | Constructor with callable args |
| `resolve_path(segments)` | value or PathNotFound | Calls `getter(segments)` |
| `list_children(segments)` | list[str] | Calls `lister(segments)` |
| `set_value(segments, value)` | bool | Calls `setter(segments, value)` |

---

### `mount/experiment_mount.py`

#### ExperimentMount

DataMount for the experiment system. Each experiment is a subdirectory with `input.json`, `experiment.py`/`.plf`, and `output.json`.

Path patterns:
- `experiment.{name}.input.{key}` — input data value (VDR dict)
- `experiment.{name}.input.{key}.unit` — unit string
- `experiment.{name}.input.{key}.source` — source string
- `experiment.{name}.output.{key}` — output result value
- `experiment.{name}.output.{key}.provenance` — provenance list
- `experiment.{name}.metadata.{field}` — metadata fields
- `experiment.{name}.status` — `"pending"`, `"done"`, or `"stale"`
- `experiment.{name}.import.{key}` — import spec

| Method | Returns | Description |
|--------|---------|-------------|
| `__init__(mount_name, root_dirs)` | | Constructor with list of root directories |
| `resolve_path(segments)` | value or PathNotFound | Resolve experiment data |
| `list_children(segments)` | list[str] | List experiments or fields |
| `set_value(segments, value)` | bool | Write to input.json only |
| `invalidate(exp_name)` | None | Clear cached data for an experiment |
| `create_experiment(exp_name)` | str or None | Create directory with template files. Returns path |
| `_list_experiments()` | list[str] | All experiment directory names |
| `_find_experiment_dir(name)` | str or None | Find directory across root dirs |
| `_load_input(name)` | dict or None | Load and cache input.json |
| `_load_output(name)` | dict or None | Load and cache output.json |
| `_experiment_status(name)` | str | `"pending"`, `"done"`, or `"stale"` |

#### parse_value_field(raw)

Module-level function. Converts a value field from input.json to a VDR dict `{v, d, r}`. Accepts VDR dicts, raw ints, raw floats, and decimal strings.

#### compute_input_hash(input_path)

SHA-256 hash of an input.json file for staleness detection.

---

### `mount/vdr_data_mount.py`

#### VdrDataMount

DataMount wrapping the vdr-math built-in dataset (~630 physical constants).

Path patterns:
- `vdr_data.{module}.{canonical}` — VDR value dict
- `vdr_data.{canonical}` — searches all modules
- `vdr_data.{module}.{canonical}.unit` — unit string
- `vdr_data.{module}.{canonical}.source` — source string
- `vdr_data.{module}.{canonical}.digits` — precision digits

| Method | Returns | Description |
|--------|---------|-------------|
| `__init__(mount_name)` | | Constructor, default name `"vdr_data"` |
| `resolve_path(segments)` | value or PathNotFound | Lazy-loads dataset on first call |
| `list_children(segments)` | list[str] | Module names or canonical names |

---

### `mount/vdr_constants_mount.py`

#### VdrConstantMount

ClassMount exposing Q335 transcendental constants (pi, e, sqrt2, etc.) as VDR objects.

Provides ~20 constants at 100-digit precision. Lazy-loads from `vdr.math.transcendental`.

---

### `mount/mount_proxy.py`

#### MountProxy

Python object wrapping a MountRegistry for dotted attribute access.

```python
data = MountProxy(registry, "pctrm")
data.gauge.cost.SU3        # returns VDR object
data.gauge.cost._children() # returns ["U1", "SU2", "SU3"]
```

VDR dicts auto-construct VDR objects. Lists return `_ListProxy` objects.

| Method | Returns | Description |
|--------|---------|-------------|
| `_children()` | list[str] | Child keys at current path |
| `_value()` | value | Raw value at current path |
| `_path_str()` | str | Full dotted path string |
| `_set(value)` | bool | Write value at current path |

#### mount_as_object(path, mount_name=None)

Module-level function. Creates a MountProxy wrapping a JSON file or directory.

```python
sm = mount_as_object("data/sm")
sm.particles.electron.charge  # returns VDR(-1, 1)
```

---

### `mount/path_fallback.py`

#### resolve_mount_path(user_path)

Three-step path resolution: CWD, CWD/prologify, package install directory. Returns `(resolved_path, None)` on success, `(None, tried_list)` on failure.

#### resolve_mount_path_or_error(user_path)

Same as above but prints error to stderr on failure. Returns path string or None.

---

## PLF Language Frontend

### `plf/tokens.py`

#### TT

Token type integer constants. Groups: literals (0-17), operators (30-50), directives (60-74), keywords (80-84).

#### Token

| Field | Type | Description |
|-------|------|-------------|
| `tt` | int | Token type constant |
| `text` | str | Raw source text |
| `line` | int | Source line number |
| `col` | int | Source column number |
| `int_value` | int | Parsed integer (for INTEGER and FLOAT tokens) |
| `float_value` | float | Parsed denominator (for FLOAT tokens) |
| `string_value` | str | Parsed string content (for STRING tokens) |

#### tt_name(tt)

Returns display name for a token type integer.

---

### `plf/tokenizer.py`

#### tokenize(source)

Tokenizes PLF source text. Returns `(tokens, errors)` where tokens is a list of Token and errors is a list of strings.

Handles: comments (`%`), strings (`"..."`), integers, floats (converted to VDR at tokenize time), identifiers, dotted paths, directives (`:mount`, etc.), all operators, VDR tuples, variable markers (`?X`).

#### parse_decimal_to_vdr(text)

Converts a decimal string to `(v_int, d_int)` integers. Handles sign, fractional part, scientific notation. GCD-reduces the result. `"3.14"` becomes `(157, 50)`.

#### Tokenizer

Internal class. `__init__(source)` takes source text. `tokenize()` returns token list. Distinguishes `%` as comment (line start) vs modulo (after value token).

---

### `plf/parser.py`

#### parse_text(source)

Tokenize and parse PLF source text. Returns `ParseResult`.

#### parse(tokens)

Parse a token list into a `ParseResult`.

#### parse_to_rule_set(source, name="")

Parse PLF source into a RuleSet. Returns `(RuleSet, directives, errors)`.

#### ParseResult

| Field | Type | Description |
|-------|------|-------------|
| `directives` | list[tuple] | `(directive_type, args_list)` tuples |
| `rules` | list[Rule] | Headed rules |
| `queries` | list[Rule] | Unheaded rules from `?-` lines |
| `errors` | list[ParseError] | Parse errors with location |

#### Parser

Internal class. Key methods:

| Method | Description |
|--------|-------------|
| `parse()` | Parse entire token stream |
| `_parse_directive()` | Parse `:mount`, `:import`, etc. Joins slash-separated path segments |
| `_parse_query()` | Parse `?- goals.` |
| `_parse_rule_or_query()` | Parse headed rule or bare goal list |
| `_parse_goal_list()` | Parse comma-separated goals |
| `_parse_goal()` | Classify one goal: pattern, builtin, relation, assignment, comparison |
| `_parse_pattern_goal()` | Parse `mount.path.X.field(Arg)` |
| `_parse_ident_goal()` | Parse `name(args)` or `Name = expr` |
| `_parse_assignment(name)` | Desugar `Name = expr` into builtin goals |
| `_parse_expression(min_prec)` | Precedence climbing for arithmetic |
| `_parse_atom()` | Parse single value: integer, float, string, VDR literal, list, variable |
| `_parse_vdr_literal()` | Parse `(V, D)` or `(V, D, R)` |
| `_parse_arg_list()` | Parse comma-separated Term arguments |

---

### `plf/operators.py`

#### OpInfo

One operator entry with token_type, symbol, builtin_name, precedence, arity, and kind.

#### Functions

| Function | Returns | Description |
|----------|---------|-------------|
| `get_op(token_type)` | OpInfo or None | Look up operator by token type |
| `is_binary_op(token_type)` | bool | True for binary operators |
| `is_comparison_op(token_type)` | bool | True for comparison operators |
| `precedence_of(token_type)` | int | Precedence number, -1 if not an operator |
| `builtin_name_of(token_type)` | str or None | Builtin function name for operator |

Precedence table (lower binds tighter):

| Precedence | Operators |
|-----------|-----------|
| 2 | `**` |
| 3 | `*`, `/`, `%`, `//`, `.`, `@` |
| 4 | `+`, `-` |
| 5 | `==`, `!=`, `<`, `<=`, `>`, `>=`, `~=` |
| 6 | `=` |

---

### `plf/math_desugar.py`

Desugaring functions for extended syntax. Each returns `(facts_list, result_term)` or similar.

| Function | Desugars | Into |
|----------|----------|------|
| `desugar_abs(inner, out)` | `\|X\|` | `abs(X, Out)` |
| `desugar_factorial(n, out)` | `N!` | `factorial(N, Out)` |
| `desugar_norm(vec, out)` | `\|\|V\|\|` | `norm_sq(V, T), sqrt(T, 10, Out)` |
| `desugar_transpose(mat, out)` | `M'` | `transpose(M, Out)` |
| `desugar_pow_rational(base, num, den, out)` | `X ** (N, D)` | Power then root |
| `desugar_chained_comparison(terms, ops)` | `A < X < B` | Pairwise comparison goals |
| `desugar_in(var, elements)` | `X in [a, b, c]` | Headed rules + relation query |
| `desugar_not_in(var, elements)` | `X not_in [a, b]` | Conjunction of neq goals |
| `desugar_range(var, start, end, step)` | `I in 1..100` | Enumerated relation |
| `desugar_summation(...)` | `sum(I, start, end, expr)` | Headed rules + sum aggregate |
| `desugar_product(...)` | `prod(I, start, end, expr)` | Chain of mul goals |
| `desugar_conditional(...)` | `if/else` | Two rule bodies |
| `desugar_approx_eq(a, b, tol)` | `A ~= B @ T` | `vdr_within_tolerance(A, B, T)` |
| `desugar_floordiv(a, b, out)` | `A // B` | `div(A, B, T), floordiv_reduce(T, Out)` |

---

### `plf/aliases.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `build_alias_map(extra)` | dict | Bidirectional map: Greek symbol ↔ ASCII name |
| `apply_aliases(text, map)` | str | Replace alias keys in text |
| `supports_unicode()` | bool | Check terminal encoding |
| `display_form(name, map)` | str | Unicode form if supported |

---

### `plf/units.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `parse_unit_annotation(text)` | (str, UnitAnnotation or None) | Extract `[unit]` from text |
| `format_with_units(text, ann)` | str | Append unit to value string |
| `format_header_with_unit(header, ann)` | str | Append unit to column header |

---

## Engine

### `engine/path_resolve.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `split_path(dotted_path)` | list[str] | Split on dots |
| `is_variable_segment(segment)` | bool | True if first character is uppercase A-Z |
| `resolve_path(registry, dotted_path)` | value or PathNotFound | Route through registry |
| `resolve_path_segments(registry, segments)` | value or PathNotFound | Join and route |
| `list_children(registry, dotted_path)` | list[str] | List children through registry |
| `set_value(registry, dotted_path, value)` | bool | Write through registry |

---

### `engine/silog_analysis.py`

Analysis phase. Runs once per statement before evaluation.

#### ColumnMap

Maps variable names to column indices. First assignment wins.

| Method | Returns | Description |
|--------|---------|-------------|
| `assign(name, pattern_index)` | int | Assign or return existing column index |
| `index_of(name)` | int or None | Find column by name |
| `count()` | int | Number of assigned columns |

#### PatternPlan

Resolved plan for a pattern goal.

| Field | Type | Description |
|-------|------|-------------|
| `mount_name` | str | Mount to resolve against |
| `record_segment_index` | int | Position of enumeration variable |
| `record_var_col` | int | Column index of enumeration variable |
| `record_literal` | str | Literal record key (no enumeration) |
| `tail_steps` | list[TailStep] | Steps below the record level |
| `leaf_kind` | int (LeafKind) | Type of leaf value |
| `enumerable_keys` | list[str] or None | Available keys at enumeration position |

#### AnalyzedGoal

One analyzed goal.

| Field | Type | Description |
|-------|------|-------------|
| `goal_class` | int (GoalClass) | Classification |
| `predicate` | str | Original predicate name |
| `segments` | list[str] | Dotted path segments (patterns only) |
| `segment_var_cols` | list[int] | Column index per segment (-1 for literals) |
| `leaf_col` | int | Column for leaf binding |
| `builtin_op` | int (BuiltinOp) or None | Builtin operation |
| `relation_name` | str | Relation name (relation/negation goals) |
| `args` | list[Term] | Argument terms |
| `arg_cols` | list[int] | Column index per argument |
| `plan` | PatternPlan or None | Resolution plan (patterns only) |

#### AnalyzedStatement

One analyzed statement.

| Field | Type | Description |
|-------|------|-------------|
| `goals` | list[AnalyzedGoal] | Goals in execution order |
| `head_args` | list[Term] | Head projection arguments |
| `head_arg_cols` | list[int] | Column indices for head args |
| `relation_name` | str | Name of produced relation (empty for queries) |
| `layer` | int | Stratification layer |
| `uses_prior` | bool | True if referencing columns from prior statements |
| `self_invalid` | bool | True if unorderable |

#### Functions

| Function | Returns | Description |
|----------|---------|-------------|
| `builtin_from_name(name)` | int or None | BuiltinOp for a name, strips leading `@` |
| `is_aggregate(op)` | bool | True for count/sum/min/max |
| `build_pattern_plan(columns, goal, registry, pattern_index, source)` | None | Populates goal.plan by walking mount structure |
| `analyze_args(columns, goal, args)` | None | Map variable args to columns |
| `validate_builtin_arity(goal, source)` | None | Check argument count, report errors to stderr |
| `analyze_goal(columns, fact, index, registry, source, statement)` | AnalyzedGoal | Classify and analyze one goal |
| `append_template(goal, templates_list)` | None | Build PatternTemplate from pattern goal |
| `order_goals(columns, statement)` | bool | Greedy reordering by width. Returns False if unplaceable |
| `layer_rules(statements)` | bool | Max-propagation layering. Returns False on cycle |
| `analyze_statement(columns, rule, source, registry, prior_columns, templates)` | AnalyzedStatement | Full statement analysis |

---

### `engine/silog_engine.py`

The waterfall evaluator.

#### Staged

Temporary bindings within a goal pass. Fixed-size parallel arrays.

| Method | Returns | Description |
|--------|---------|-------------|
| `mark()` | int | Save current position |
| `rewind(saved)` | None | Restore to saved position |
| `stage(col, value)` | None | Add a binding |
| `find(col)` | Term or None | Search staged bindings last-to-first |

#### Relation

Accumulated relation rows with dedup.

| Field | Type | Description |
|-------|------|-------------|
| `name` | str | Relation name |
| `arity` | int | Number of columns |
| `rows` | list[Row] | Accumulated rows |
| `dedup` | set | Hash set for deduplication |
| `window_lo` | int | Semi-naive start index |

#### EvalState

Evaluation context for one statement.

| Field | Type | Description |
|-------|------|-------------|
| `columns` | ColumnMap | Column assignments |
| `statement` | AnalyzedStatement | Statement to evaluate |
| `registry` | MountRegistry | Data access |
| `relations` | list[Relation] | Accumulated relations |
| `templates` | list[PatternTemplate] | Pattern templates |
| `fn_registry` | FunctionRegistry or None | Registered PLF functions |

#### Functions

| Function | Returns | Description |
|----------|---------|-------------|
| `is_unbound(term)` | bool | True if term is Variable type |
| `bound_value(row, staged, col)` | Term or None | Get ground term at column, checking staged first |
| `new_row_from(col_count, base_row, staged)` | Row | Allocate row with staged values applied |
| `copy_row(col_count, source_row)` | Row | Copy row, extending to col_count |
| `term_test_equals(left, right)` | bool | Ground equality, cross-type Number/VDR promotion |
| `row_hash(row)` | int | Hash for dedup |
| `arg_value(row, goal, arg_index)` | Term or None | Resolve one argument from column or literal |
| `trim_quotes(atom_text)` | str | Strip one layer of double quotes |
| `eval_statement(state, start_rows=None)` | list[Row] | Run all goal passes in order |
| `pass_pattern(state, goal, in_rows)` | list[Row] | Enumerate mount data against pattern |
| `pass_builtin(state, goal, in_rows)` | list[Row] | Evaluate builtin operations |
| `pass_relation(state, goal, in_rows)` | list[Row] | Join against relation rows |
| `pass_negation(state, goal, in_rows)` | list[Row] | Keep rows with no relation match |
| `pass_aggregate(state, goal, in_rows)` | list[Row] | count/sum/min/max over relation |
| `find_relation(relations, name)` | Relation or None | Find by name |
| `get_or_create_relation(relations, name, arity)` | Relation | Find or create |
| `relation_append(relation, row)` | bool | Append with dedup. Returns True if new |
| `unify_leaf_and_emit(state, goal, row, staged, leaf_term, out_rows)` | None | Bind-once: unbound binds, bound tests equality |

---

### `engine/silog_saturation.py`

Fixed-point iteration for headed rules.

| Function | Returns | Description |
|----------|---------|-------------|
| `publish_head(state, relations, rows)` | bool | Project head args into named relation. Returns True if new rows added |
| `snapshot_counts(relations)` | list[int] | Capture row counts before iteration |
| `advance_windows(relations, marks)` | None | Move semi-naive window_lo forward |
| `run_saturation(registry, sourced_rules, existing_relations=None)` | list[Relation] | Fixed-point iteration. sourced_rules is list of (Rule, source_label) tuples |

---

### `engine/silog_query.py`

Public query API.

| Function | Returns | Description |
|----------|---------|-------------|
| `search(registry, goals)` | list[Row] | Execute goal list, return rows |
| `search_full(registry, goals)` | QueryResult | Execute goals, return columns and rows |
| `ask(registry, goals)` | bool | True if any results exist |
| `count(registry, goals)` | int | Number of result rows |
| `query(registry, goals, sort_column, ascending)` | QueryResult | Execute, optionally sort |
| `run_flow(registry, rule_set)` | FlowResult | Sequential derivation chain |
| `run_flow_rule_set(registry, rule_set)` | FlowResult | Entry point taking RuleSet |

#### FlowResult

| Field | Type | Description |
|-------|------|-------------|
| `results` | list[ResultSet] | Sealed outputs of unheaded statements |

---

### `engine/silog_flow.py`

Typed execution pipeline.

#### FlowItemResult

| Field | Type | Description |
|-------|------|-------------|
| `kind` | str | `"none"`, `"query"`, `"gate"`, `"operation"`, `"format"` |
| `name` | str | Output name |
| `result` | QueryResult | Query result (for `"query"` kind) |
| `pass_val` | bool | Boolean result |
| `number` | float | Numeric result |
| `lines` | list[str] | Formatted output lines |

| Function | Returns | Description |
|----------|---------|-------------|
| `execute_flow(registry, flow_config)` | list[FlowItemResult] | Execute a flow pipeline from dict config |
| `resolve_item_result(results, index, name)` | FlowItemResult or None | Find by index or name |
| `item_result_bool(item_result)` | bool | Truthiness of a result |

---

### `engine/silog_helpers.py`

Term builders, substitution, sort, format, extraction.

#### Term Builders

| Function | Returns | Description |
|----------|---------|-------------|
| `v(name)` | Term | Variable term |
| `atom(text)` | Term | Atom term |
| `num(value)` | Term | Number term |
| `vdr_term(v, d, r=0)` | Term | VDR term |
| `goal(predicate, args)` | Fact | Goal fact |

#### Substitution

| Function | Returns | Description |
|----------|---------|-------------|
| `substitute_goals(goals, var_name, replacement)` | list[Fact] | Replace variable in predicates and args |
| `substitute_rule_set(rule_set, var_name, literal)` | RuleSet | Replace across all rules |

#### Sorting

| Function | Returns | Description |
|----------|---------|-------------|
| `term_less_than(left, right)` | bool | Ordering: numbers by value, atoms by bytes, numbers before atoms |
| `sort_rows(result, column, ascending)` | None | Stable insertion sort on QueryResult |

#### Formatting

| Function | Returns | Description |
|----------|---------|-------------|
| `render_term(term)` | str | Display string for one term |
| `format_rows(result, template)` | list[str] | Render `{ColumnName}` holes against row values |

#### Extraction

| Function | Returns | Description |
|----------|---------|-------------|
| `extract_targets(result, column)` | list[int] | Pull int values from a named column |

---

### `engine/vdr_builtins.py`

VDR-specific operations. All functions delegate to vdr-math.

| Function | Returns | Description |
|----------|---------|-------------|
| `promote_to_vdr(term)` | VDR or None | Promote Number or VDR term to VDR object |
| `is_numeric(term)` | bool | True for Number or VDR |
| `either_is_vdr(left, right)` | bool | True if either term is VDR |
| `numeric_value(term)` | float or None | Extract float from Number or VDR |
| `vdr_arithmetic(op_name, left, right)` | Term or None | add/sub/mul/div/mod with VDR promotion |
| `vdr_comparison(op_name, left, right)` | bool or None | lt/lte/gt/gte with VDR promotion |

---

## PLF REPL and Runner

### `plf/repl.py`

#### ReplState

Accumulated session state.

| Field | Type | Description |
|-------|------|-------------|
| `registry` | MountRegistry | Data mount registry |
| `headed_rules` | list[tuple] | `(Rule, source_label)` tuples |
| `relations` | list[Relation] | Saturated relations |
| `imports` | dict | `plf_name -> registration dict` |
| `aliases` | dict | Bidirectional alias map |
| `last_result` | QueryResult or None | Last query result |
| `history` | list[str] | Input history |
| `rule_count` | int | Counter for source labels |
| `saturated` | bool | True if relations are up to date |

#### Functions

| Function | Description |
|----------|-------------|
| `run_repl(registry=None)` | Start interactive REPL with readline history |
| `_execute_source(state, source, label)` | Parse and execute PLF source within session state |
| `_execute_query(state, query_rule)` | Execute one query and display results |
| `_process_directive(state, dir_type, args)` | Route directive to handler |

#### Directive Handlers

| Handler | Directive | Description |
|---------|-----------|-------------|
| `_handle_mount` | `:mount` | Register data source |
| `_handle_unmount` | `:unmount` | Remove data source |
| `_handle_mounts` | `:mounts` | List all mounts |
| `_handle_inspect` | `:inspect` | Resolve and print path |
| `_handle_list` | `:list` | List children at path |
| `_handle_set` | `:set` | Write value at path |
| `_handle_import` | `:import` | Register Python function |
| `_handle_load` | `:load` | Execute PLF file |
| `_handle_save` | `:save` | Serialize session to PLF file |
| `_handle_help` | `:help` | Query help system |
| `_handle_stdlib` | `:stdlib` | Load function registrations |
| `_handle_alias` | `:alias` | Register symbol alias |
| `_handle_output` | `:output` | Store output for PLF experiments |
| `_handle_experiment` | `:experiment` | Experiment subcommands |

#### Experiment Subcommand Handlers

| Handler | Subcommand | Description |
|---------|-----------|-------------|
| `_experiment_mount` | `mount` | Mount experiments directory |
| `_experiment_list` | `list` | List all experiments with status |
| `_experiment_run` | `run` | Run one experiment |
| `_experiment_runall` | `runall` | Run all in dependency order |
| `_experiment_create` | `create` | Create from template |
| `_experiment_load` | `load` | Load module and register functions |
| `_experiment_loadall` | `loadall` | Load all experiment modules |
| `_experiment_report` | `report` | Display saved output |
| `_experiment_stale` | `stale` | List stale experiments |
| `_experiment_deps` | `deps` | Show dependency tree |
| `_experiment_program` | `program` | Run program file |

---

### `plf/runner.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `run_plf_file(path, registry=None)` | ReplState or None | Load and execute a .plf file |
| `run_plf_string(source, registry=None, label="string")` | ReplState | Execute PLF source string |

---

### `plf/importer.py`

#### RegisteredFunction

One registered Python function.

| Field | Type | Description |
|-------|------|-------------|
| `plf_name` | str | PLF callable name |
| `module_name` | str | Python module path |
| `function_name` | str | Python function name |
| `callable_fn` | callable or None | Resolved callable |
| `args_in` | list[dict] | Input argument specs: `{name, type, default}` |
| `args_out` | list[dict] | Output argument specs: `{name, type}` |
| `is_method` | bool | True if first arg is self |
| `is_filter` | bool | True if no output args |
| `is_builtin` | bool | True for engine-level builtins |
| `category` | str | Category string |

#### FunctionRegistry

| Method | Returns | Description |
|--------|---------|-------------|
| `register_from_dict(entry)` | (str, str) | Register from dict. Returns (name, error) |
| `register_all(entries)` | (int, list) | Register all. Returns (count, errors) |
| `lookup(plf_name)` | RegisteredFunction or None | Find by name |
| `resolve_callable(rf)` | callable or None | Lazy-resolve the Python callable |

#### dispatch_registered(rf, fn, goal_args, row, state)

Call a registered function with Term arguments. Converts Terms to Python values based on type specs, calls the function, converts result back to Term. Returns `(output_term, error_string)` or `(True/False, "")` for filters.

---

### `plf/engine_ext.py`

#### pass_registered(state, goal, in_rows, fn_registry)

Engine extension called when a goal predicate matches a registered function. Collects input arguments, dispatches through registry, handles output binding or filtering. Returns list of output rows.

---

### `plf/stdlib/vdr_math.py`

`REGISTRY` list of registration dicts for built-in functions: sqrt, sin, cos, ln, exp, arctan, pi, zeta, harmonic, factorial, binom, catalan, totient, gcd, lcm, det, inv, solve, dot, norm_sq, trace, rank, rref, normalize, rebase, to_float, to_decimal, vdr_is_closed, abs, neg, floordiv_reduce, transpose.

---

### `plf/stdlib_loader.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `load_builtin_stdlib()` | list[dict] | Load vdr_math REGISTRY |
| `load_user_stdlib(path)` | list[dict] | Load JSON registration file |
| `load_stdlib(source)` | list[dict] | Load from path or module name |

---

### `plf/explain.py`

#### explain(source, registry)

Parse a PLF fragment, run analysis, return formatted string showing goal types, column bindings, width estimates, execution order.

---

### `plf/help_system.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `lookup(name)` | dict or None | Find help entry by name |
| `list_category(category_name)` | list[tuple] | Entries in a category |
| `list_top()` | list[tuple] | Top-level categories |
| `search(keyword)` | list[tuple] | Search all entries |
| `format_entry(entry)` | str | Format one entry for display |
| `format_category(name, subcategories)` | str | Format category listing |
| `format_search_results(matches)` | str | Format search results |
| `auto_generate_from_registration(reg)` | dict | Create help entry from stdlib registration |

---

## Experiment System

### `experiment/runner.py`

#### RunResult

| Field | Type | Description |
|-------|------|-------------|
| `name` | str | Experiment name |
| `success` | bool | True on successful run |
| `error` | str | Error message |
| `results` | dict | name -> VDR object |
| `report_lines` | list[str] | Display lines |
| `duration_ms` | int | Execution time |
| `provenance` | dict | name -> provenance entry |

#### TrackingDict

Dict subclass that records which keys were accessed via `__getitem__` and `get`. Method `accessed_keys()` returns the set.

#### Functions

| Function | Returns | Description |
|----------|---------|-------------|
| `run_once(experiment_path, input_path=None, output_path=None)` | RunResult | Run an experiment file directly without a directory structure. Accepts `.json`, `.plf`, or `.py`. Input is optional. Output goes to stdout unless `output_path` is set |
| `run_experiment(name, root_dirs, experiment_mount=None)` | RunResult | Run one experiment by name from a directory structure |
| `run_all(root_dirs, experiment_mount=None)` | list[RunResult] | Run all in dependency order |
| `run_program(program_path, root_dirs, experiment_mount=None)` | list[RunResult] | Run experiments listed in program file |
| `load_experiment(name, root_dirs)` | (instance, error) | Load module without running |
| `register_experiment_functions(name, instance, fn_registry)` | int | Register functions from experiment.register() |
| `print_report(result)` | None | Print RunResult |
| `print_auto_report(name, exp_dir)` | None | Print from output.json |

Internal functions for run-once:

| Function | Returns | Description |
|----------|---------|-------------|
| `_run_once_json(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)` | RunResult | Execute a JSON experiment via `load_experiment_json` and `run_flow_rule_set` |
| `_run_once_plf(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)` | RunResult | Execute a PLF experiment via `run_plf_file` |
| `_run_once_py(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)` | RunResult | Execute a Python experiment by loading the module and calling `compute()` |
| `_apply_directives(registry, directives)` | None | Process mount/vdr_constants/vdr_data directive dicts against a registry |
| `_write_run_once_output(output_path, results, duration_ms)` | None | Write results dict to JSON file |

Internal functions handle: loading input/output JSON, resolving imports (from vdr-math or other experiments), building tracking context, computing provenance, writing output.json with VDR values and provenance chains, dependency ordering via topological sort, PLF experiment execution with temporary input mount and `:output` directives.

---

## Display

### `display.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `format_term(term)` | str | Format one term. VDR: `[V, D, R]  (float)` |
| `format_query_result(result)` | str | Format as aligned table with type-tagged headers |
| `format_path_not_found(pnf)` | str | Diagnostic string |
| `format_value(value)` | str | Format raw Python value. Auto-detects VDR dicts |

---

## Programs

### `programs/program_loader.py`

JSON serialization for Term/Fact/Rule/RuleSet.

| Function | Returns | Description |
|----------|---------|-------------|
| `load_term(d)` | Term | Construct Term from dict with `type` field |
| `load_fact(d)` | Fact | Construct Fact from dict |
| `load_rule(d)` | Rule | Construct Rule from dict |
| `load_rule_set(file_path)` | RuleSet | Load from JSON file |
| `save_term(term)` | dict | Serialize Term |
| `save_fact(fact)` | dict | Serialize Fact |
| `save_rule(rule)` | dict | Serialize Rule |
| `save_rule_set(file_path, rule_set)` | None | Write to JSON file |
| `load_experiment_json(file_path)` | (RuleSet, list, list) | Load experiment JSON. Returns `(rule_set, outputs_list, directives_list)`. Outputs are dicts with `name`, `variable`, `description`. Directives are dicts with `type` and `args` |

---

## CLI

### `cli.py`

#### main()

Entry point for the `prologify` console script. Dispatches on first argument:

| Command | Action |
|---------|--------|
| (none) | PLF REPL |
| `repl` | PLF REPL |
| `run <file.plf>` | Execute PLF file |
| `query <plf text>` | One-shot PLF query |
| `experiment <subcommand>` | Experiment operations |
| `serve` | Start web server |

`serve` flags: `--port N`, `--host H`, `--no-cdn`, `--debug`, `--startup <file.plf>`.

Startup PLF resolution: explicit `--startup` arg, then `server_start.plf` via path fallback.

---

### `prologify.py`

Legacy CLI with JSON-based shell. Provides mount/unmount/inspect/list/set/query/ask/count/run/verify/shell commands. Uses `prologify_config.json` for persistent mount configuration.

---

## Web Server

### `server/sse.py`

SSE event formatting for Datastar v1.0.5.

| Function | Returns | Description |
|----------|---------|-------------|
| `patch_elements(html, merge_mode="outer")` | str | Patch HTML into DOM. Modes: outer, inner, replace, prepend, append, before, after, remove |
| `patch_signals(signals_dict)` | str | Update reactive signals |
| `execute_script(js_code)` | str | Execute JS via self-removing script tag appended to body |
| `remove_elements(css_selector)` | str | Remove element by CSS selector |

---

### `server/state.py`

#### ServerState

| Method | Returns | Description |
|--------|---------|-------------|
| `store_result(qr)` | int | Cache QueryResult, return query_id |
| `get_result(query_id)` | QueryResult or None | Retrieve cached result |
| `sort_result(query_id, column, ascending)` | bool | Sort in place |
| `get_experiment_mount()` | ExperimentMount or None | Find in registry |
| `get_function_registry()` | FunctionRegistry | Build from imports |
| `discover_available_mounts()` | list[tuple] | Scan data/ directory. Returns (name, path, is_active) tuples |

#### init_server_state(startup_plf=None)

Create ServerState with stdlib loaded. If startup_plf is provided, execute it into the state via `_run_startup_plf`.

---

### `server/app.py`

#### PrologifyHandler

HTTP request handler. All endpoints return SSE events via `_send_sse`.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Serve main HTML page |
| `/api/mounts` | GET | Mount list with discovered mounts |
| `/api/list` | GET | Tree children at path |
| `/api/inspect` | GET | Leaf value detail |
| `/api/set` | POST | Write value at path |
| `/api/edit-form` | GET | Inline edit form |
| `/api/mount` | POST | Register custom mount |
| `/api/unmount` | POST | Unregister mount |
| `/api/toggle-mount` | POST | Toggle discovered mount on/off |
| `/api/discover-mounts` | GET | Refresh discovered mounts |
| `/api/query` | POST | Execute PLF query |
| `/api/query/sort` | GET | Sort cached result |
| `/api/query/page` | GET | Paginate cached result |
| `/api/export` | GET | Download CSV or JSON |
| `/api/data-search` | GET | Search across mounts |
| `/api/nav` | GET | Switch navigation section |
| `/api/chart` | GET | Generate ECharts visualization |
| `/api/explain` | POST | Analyze PLF query |
| `/api/builder/*` | GET/POST | Visual query builder |
| `/api/experiment/*` | GET/POST | Experiment management |
| `/api/functions` | GET | Function registry browser |
| `/api/function/detail` | GET | Function help entry |
| `/api/function/try` | POST | Execute function with args |
| `/api/help` | GET | Help entry lookup |
| `/api/help/search` | GET | Search help |
| `/api/help/category` | GET | Category listing |
| `/api/clear-flash` | GET | Remove flash message |

#### run_server(port, host, use_cdn, debug, startup_plf)

Start HTTP server. Debug flag controls request logging.

#### _parse_params(handler)

Parse query string and POST body into a single dict. Unpacks the Datastar `datastar` query parameter (JSON-encoded signals from `@get` requests).

---

### `server/views/layout.py`

#### render_page(use_cdn=True)

Returns complete HTML document. Loads Datastar v1.0.5, ECharts, and Tailwind CSS from CDN (or local static files with `--no-cdn`). Declares initial signals on body tag. Contains navigation sidebar, mount list, main content area, detail panel, result panel, chart container, and PLF input bar.

---

### `server/views/components.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `esc(text)` | str | HTML entity escaping |
| `path_to_id(dotted_path)` | str | Convert path to valid HTML ID |
| `render_vdr_cell(value)` | str | VDR dict as colored HTML |
| `render_term_cell(term)` | str | Term as colored HTML table cell |
| `render_result_table(qr, query_id, page, page_size, sort_col, sort_dir)` | str | Sortable, paginated table with export buttons and chart config |
| `render_flash(message, flash_type)` | str | Auto-removing flash message |
| `render_breadcrumb(dotted_path)` | str | Clickable path breadcrumb |
| `render_error(message)` | str | Error message in detail panel |

---

### `server/views/data_browser.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `render_mount_list(mounts, available=None)` | str | Mount sidebar with toggle buttons for discovered mounts, custom mount section, manual form |
| `render_tree_children(path, children, registry)` | str | Tree view with inline leaf values and edit buttons |
| `render_leaf_detail(path, value)` | str | Detailed view of a leaf value |
| `render_edit_form(path, current_value)` | str | Inline edit form with save/cancel |
| `render_data_search_results(query, results)` | str | Search results across mounts |

---

### `server/views/charts.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `render_chart_config(columns, query_id)` | str | Chart config panel with type/X/Y selects and Draw button. Y defaults to second column |
| `build_echarts_bar(labels, values, title)` | dict | ECharts bar chart option |
| `build_echarts_line(labels, values, title)` | dict | ECharts line chart option |
| `build_echarts_scatter(x_values, y_values, title, x_label, y_label)` | dict | ECharts scatter chart option |
| `build_echarts_pie(labels, values, title)` | dict | ECharts pie chart option |
| `extract_chart_data(qr, x_col, y_col)` | tuple | Returns (labels, values, x_values, y_values) from QueryResult |
| `render_chart_script(option_dict)` | str | JavaScript code to init/update ECharts on chart-container div |

---

### `server/views/query.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `render_query_view(mounts)` | str | Query view with text and builder tabs |
| `render_builder_children(element_id, children)` | str | Select options for builder dropdown |
| `render_builder_goal_list(goals)` | str | List of goals in builder |
| `render_explain_output(text)` | str | Formatted explain output |

---

### `server/views/experiments.py`

| Function | Returns | Description |
|----------|---------|-------------|
| `render_experiment_list(experiment_mount)` | str | Experiment list with status and run buttons |
| `render_experiment_detail(name, input_data, output_data, status)` | str | Two-column input/output detail view |
| `render_create_form()` | str | Experiment creation form |

---

## Package Configuration

### `__init__.py`

Exports all public API classes and functions. Version `0.4.0`.

### `pyproject.toml`

Package name `prologify`, requires Python 3.8+, depends on `vdr-math`. Console script entry point: `prologify = prologify.cli:main`.
