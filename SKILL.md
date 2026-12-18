---
name: prologify
description: Use prologify to verify constraints, query structured data, and perform exact arithmetic by writing experiment.json and input.json files and running them with the prologify CLI.
---

# Prologify Skill

## When to Use

Use prologify when the task requires any of the following:

- Verifying a mathematical identity or constraint with exact arithmetic and no floating-point tolerance
- Querying structured data from the vdr-math dataset (~630 physical and mathematical constants)
- Computing with exact rational arithmetic where floating-point error is unacceptable
- Producing an answer that must trace to specific data with specific values, not recalled from training data
- The user asks to run a prologify experiment or query

Do not use prologify when:

- The question is conversational with no structured data dependency
- A simpler tool (calculator, web search) answers the question directly
- The task is pure computation with no structured data (sorting, rendering, general code)

## Setup

Install prologify once per session:

```bash
pip install prologify --break-system-packages
```

## Workflow

Every use follows the same steps:

1. Write `input.json` to the working directory. Always write this file, even if empty `{}`.
2. Write `experiment.json` to the working directory with directives, rules, and outputs.
3. Run: `prologify experiment run-once experiment.json input.json`
4. Read stdout. The result contains output variable names and their exact VDR values.
5. Report exact values as fractions. Cite canonical names as sources.

Each run is stateless. No persistent session. No state carries between runs.

Always pass both files on the command line, even when input.json is empty. The input mount only loads when the file is passed as the second argument.

## File Formats

### input.json

A JSON object with a `data` key containing named values. Each value has a `value` field. Write `{}` when all data comes from mounted sources.

Non-empty format:

```json
{
  "data": {
    "charge_e": {"value": {"v": -1, "d": 1, "r": 0}},
    "count": {"value": 3},
    "precise_mass": {"value": "0.938272081"}
  }
}
```

Value types inside the `value` field:

- VDR dict: `{"v": 2, "d": 3, "r": 0}` — exact rational 2/3
- Integer: `3` — becomes VDR(3, 1, 0)
- Decimal string: `"0.938272081"` — exact VDR via decimal parsing, no float created

Empty format (when all data comes from mounts):

```json
{}
```

Values from input.json are addressable as `input.{key}` in goals.

**Input data is flat.** Each key under `data` holds one value. Nested objects with sub-keys are not traversable as paths. Variable enumeration (`input.Name` with uppercase `Name`) does not work on input data. For structured data with enumerable children, write a JSON file to disk and mount it with a `mount` directive.

### experiment.json

```json
{
  "name": "experiment_name",
  "directives": [
    {"type": "vdr_data", "args": []}
  ],
  "rules": [
    {
      "head": "",
      "head_fact": {"predicate": "", "args": []},
      "body": [
        {"predicate": "goal_predicate", "args": [Term, Term]}
      ]
    }
  ],
  "outputs": [
    {"name": "output_key", "variable": "BoundVariable", "description": "text"}
  ]
}
```

**Fields:**

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| name | string | yes | Experiment name for display |
| directives | list | no | Data sources to register before execution |
| rules | list | yes | Rule objects — the goals to execute |
| outputs | list | no | Which result variables to extract and display |

## Term Types

Every argument in a goal body is a Term object with a `type` field:

```json
{"type": "atom", "atom": "electron"}
{"type": "variable", "variable": "X"}
{"type": "number", "number": 42}
{"type": "vdr", "v": 1, "d": 3, "r": 0}
```

**Variable names must start with an uppercase letter A-Z.** The engine uses the first character to distinguish variables from literals. A lowercase name is treated as a literal atom, not a variable. `X`, `Mass`, `Total` are variables. `x`, `mass`, `total` are literals.

Use `variable` for values that should be bound by the engine. Use `atom` for string literals. Use `vdr` for exact rational numbers. Use `number` for integers that do not need VDR precision (they auto-promote when mixed with VDR operands).

## Directives

Each directive registers a data source before the rules execute.

```json
{"type": "vdr_data", "args": []}
{"type": "vdr_constants", "args": []}
{"type": "mount", "args": ["name", "path"]}
```

The `vdr_data` directive mounts the full vdr-math dataset (~630 constants). This is the primary data source for physics values. Use it for all particle masses, coupling constants, mixing angles, cosmological parameters, and mathematical constants.

The `vdr_constants` directive mounts Q335 transcendental constants (pi, e, sqrt2, etc.) at 100+ digit precision.

The `mount` directive mounts a JSON file or directory. Paths resolve through prologify's path fallback system.

## Rules

A rule has a head and a body. The body is a list of goals executed in sequence.

**All goals that reference the same variables must be in the same rule body.** Variables do not carry across rules. Each rule is an independent scope with its own column assignments.

**Unheaded rule (query):** head is empty string. Returns rows.

```json
{
  "head": "",
  "head_fact": {"predicate": "", "args": []},
  "body": [goal, goal, ...]
}
```

**Headed rule (derivation):** head names a relation. Publishes rows into that relation for saturation.

```json
{
  "head": "relation_name",
  "head_fact": {"predicate": "relation_name", "args": [
    {"type": "variable", "variable": "Col1"},
    {"type": "variable", "variable": "Col2"}
  ]},
  "body": [goal, goal, ...]
}
```

When both headed and unheaded rules exist, headed rules saturate first, then unheaded rules query the derived relations.

## Goals

**Path segment capitalisation rule:** In any dotted predicate path, each segment starting with A-Z is a variable (enumerated by the engine). Each segment starting with lowercase, digit, or underscore is a literal (resolved directly). `mydata.items.X.value` enumerates all keys at the `X` position. `mydata.items.electron.value` resolves `electron` directly.

### Data Goal — Access vdr_data Constants

Use a dotted predicate to resolve a canonical name from the vdr-math dataset:

```json
{"predicate": "vdr_data.mass_electron", "args": [{"type": "variable", "variable": "Me"}]}
```

This binds the electron mass VDR value to variable Me. Produces one row.

The two-segment path `vdr_data.{canonical_name}` searches all modules. The full path `vdr_data.{module}.{canonical_name}` resolves within a specific module.

### Input Goal — Access Input Data

Values from input.json are addressable with the `input` prefix:

```json
{"predicate": "input.charge_e", "args": [{"type": "variable", "variable": "Qe"}]}
```

Binds the value of key `charge_e` from input.json to variable Qe.

### Set Goal — Bind a Literal Value

```json
{"predicate": "set", "args": [
  {"type": "variable", "variable": "Target"},
  {"type": "vdr", "v": 42, "d": 1, "r": 0}
]}
```

Binds Target to the literal value. Use this when you need a constant in a computation without loading it from a data source.

### Comparison Goal — Filter Rows

Comparisons keep or drop the current row. Both arguments must be bound by prior goals.

```json
{"predicate": "gt",  "args": [A, B]}
{"predicate": "gte", "args": [A, B]}
{"predicate": "lt",  "args": [A, B]}
{"predicate": "lte", "args": [A, B]}
{"predicate": "eq",  "args": [A, B]}
{"predicate": "neq", "args": [A, B]}
```

### Arithmetic Goal — Compute and Bind

Arithmetic binds the last argument to the result. Input arguments must be bound by prior goals.

```json
{"predicate": "add", "args": [A, B, Out]}
{"predicate": "sub", "args": [A, B, Out]}
{"predicate": "mul", "args": [A, B, Out]}
{"predicate": "div", "args": [A, B, Out]}
{"predicate": "mod", "args": [A, B, Out]}
```

When either operand is VDR, both promote to VDR and the result is exact.

### Negation Goal — Exclude Matches

Prefix the predicate with `!`. All variables must be bound before the negation goal.

```json
{"predicate": "!visited", "args": [{"type": "variable", "variable": "X"}]}
```

Keeps the row only if X is not in the `visited` relation.

### Aggregation Goal — Summarise a Relation

Aggregation operates on a named relation (produced by a headed rule). The first argument is the relation name as an atom. The second argument is the column index (0-based) as an integer. The third argument is the output variable.

```json
{"predicate": "count", "args": [
  {"type": "atom", "atom": "heavy"},
  {"type": "variable", "variable": "N"}
]}
```

Counts the number of rows in the `heavy` relation.

```json
{"predicate": "sum", "args": [
  {"type": "atom", "atom": "heavy"},
  {"type": "number", "number": 1},
  {"type": "variable", "variable": "Total"}
]}
```

Sums column 1 of the `heavy` relation. Column indices are 0-based and correspond to the order of variables in the headed rule's `head_fact` args.

```json
{"predicate": "min", "args": [
  {"type": "atom", "atom": "heavy"},
  {"type": "number", "number": 1},
  {"type": "variable", "variable": "Smallest"}
]}

{"predicate": "max", "args": [
  {"type": "atom", "atom": "heavy"},
  {"type": "number", "number": 1},
  {"type": "variable", "variable": "Largest"}
]}
```

Aggregation goals require that the named relation already exists (from a headed rule that saturated before this query runs).

### Registered Functions — VDR Math

These functions are available as goal predicates. Input arguments must be bound. The last argument binds the result.

| Predicate | Args | Description |
|-----------|------|-------------|
| `sqrt` | `(Value, Iterations, Out)` | Square root via Newton iterations |
| `pi` | `(Iterations, Out)` | Pi via Machin formula |
| `sin` | `(Value, Iterations, Out)` | Sine |
| `cos` | `(Value, Iterations, Out)` | Cosine |
| `ln` | `(Value, Iterations, Out)` | Natural logarithm |
| `exp` | `(Value, Iterations, Out)` | Exponential |
| `arctan` | `(Value, Iterations, Out)` | Arctangent |
| `abs` | `(Value, Out)` | Absolute value |
| `neg` | `(Value, Out)` | Negate |
| `factorial` | `(N, Out)` | Factorial (integer N) |
| `gcd` | `(A, B, Out)` | Greatest common divisor |
| `lcm` | `(A, B, Out)` | Least common multiple |
| `binom` | `(N, K, Out)` | Binomial coefficient |
| `harmonic` | `(N, Out)` | Harmonic number H_N |
| `totient` | `(N, Out)` | Euler's totient φ(N) |
| `to_float` | `(Value, Out)` | Convert VDR to float |
| `to_decimal` | `(Value, Digits, Out)` | Decimal string representation |
| `normalize` | `(Value, Out)` | GCD-reduce a VDR |
| `rebase` | `(Value, NewD, Out)` | Change denominator |
| `vdr_pow` | `(Base, Exponent, Out)` | Exponentiation |
| `vdr_within_tolerance` | `(A, B, Tolerance)` | Filter: keeps row if |A-B| ≤ Tolerance |
| `det` | `(Matrix, Out)` | Matrix determinant |
| `inv` | `(Matrix, Out)` | Matrix inverse |
| `solve` | `(Matrix, Vector, Out)` | Solve linear system |
| `dot` | `(VecA, VecB, Out)` | Dot product |
| `norm_sq` | `(Vector, Out)` | Squared norm |
| `trace` | `(Matrix, Out)` | Matrix trace |
| `transpose` | `(Matrix, Out)` | Matrix transpose |

Example — compute sqrt(2) to 10 Newton iterations:

```json
{"predicate": "sqrt", "args": [
  {"type": "vdr", "v": 2, "d": 1, "r": 0},
  {"type": "number", "number": 10},
  {"type": "variable", "variable": "Root2"}
]}
```

## Output Specs

Each output spec extracts one variable from the result rows:

```json
{"name": "total", "variable": "Total", "description": "Sum of charges"}
```

The variable must match a variable name bound in the rule body (uppercase, matching exactly). The name becomes the key in the stdout output.

**Output specs extract from the first result row only.** For single-row computations (arithmetic chains, identity checks, constant lookups), this is correct. For multi-row results (enumeration queries, relation queries), omit the `outputs` list entirely and the full result table prints to stdout.

To aggregate multi-row results into a single output value, use a headed rule to derive the relation, then use `count`, `sum`, `min`, or `max` in the query rule to reduce the relation to one row, and extract that row with an output spec.

## Available Data Sources

### vdr_data — vdr-math Dataset (~630 Constants)

Directive: `{"type": "vdr_data", "args": []}`

This is the primary data source. All values are exact VDR rationals with full metadata (source, unit, digits, uncertainty).

#### Lepton Masses (MeV)

| Canonical | Description |
|-----------|-------------|
| `mass_electron` | 0.51100 MeV (CODATA 2022) |
| `mass_muon` | 105.658 MeV |
| `mass_tau` | 1776.86 MeV |
| `mass_proton` | 938.272 MeV |
| `ratio_proton_electron_mass` | m_p/m_e ≈ 1836.15 |

#### Quark Masses (MeV, MS-bar)

| Canonical | Description |
|-----------|-------------|
| `mass_up_quark` | 2.16 MeV (PDG 2024) |
| `mass_down_quark` | 4.7 MeV |
| `mass_strange_quark` | 93.5 MeV |
| `mass_charm_quark` | 1273 MeV |
| `mass_bottom_quark` | 4183 MeV |
| `mass_top_quark` | 172570 MeV |

#### Boson Masses (MeV)

| Canonical | Description |
|-----------|-------------|
| `mass_z_boson` | 91187.6 MeV |
| `mass_w_boson` | 80369.2 MeV |
| `mass_higgs_boson` | 125200 MeV |
| `mass_z_boson_width` | 2495.2 MeV |

#### Hadron Masses (MeV)

| Canonical | Description |
|-----------|-------------|
| `mass_neutron` | 939.565 MeV |
| `mass_pion_charged` | 139.570 MeV |
| `mass_pion_neutral` | 134.977 MeV |
| `mass_kaon_charged` | 493.677 MeV |
| `hadron_mass_lambda` | 1115.683 MeV |
| `hadron_mass_rho` | 775.26 MeV |

#### Fundamental Couplings

| Canonical | Description |
|-----------|-------------|
| `coupling_alpha_em` | Fine structure constant α |
| `coupling_alpha_em_inverse` | 1/α = 137.036 |
| `coupling_sin2_theta_w` | sin²θ_W = 0.23122 |
| `coupling_alpha_s_mz` | α_s(M_Z) = 0.1180 |
| `coupling_fermi_constant` | G_F in GeV⁻² |

#### Mass Ratios

| Canonical | Description |
|-----------|-------------|
| `ratio_muon_electron` | m_μ/m_e ≈ 206.768 |
| `ratio_tau_electron` | m_τ/m_e ≈ 3477.23 |
| `ratio_w_z_mass` | M_W/M_Z ≈ 0.8814 |
| `ratio_higgs_z_mass` | m_H/M_Z ≈ 1.3730 |
| `ratio_top_z_mass` | m_t/M_Z ≈ 1.8925 |

#### CKM Matrix

| Canonical | Description |
|-----------|-------------|
| `ckm_sin_theta_12` | sin θ₁₂ (Cabibbo angle) |
| `ckm_sin_theta_23` | sin θ₂₃ |
| `ckm_sin_theta_13` | sin θ₁₃ |
| `ckm_vud_measured` | V_ud = 0.97373 |
| `ckm_vus_measured` | V_us = 0.2243 |
| `ckm_vub_measured` | V_ub = 0.00382 |
| `ckm_first_row_unitarity_measured` | |V_ud|²+|V_us|²+|V_ub|² |

#### SM Beta Function Coefficients

| Canonical | Description |
|-----------|-------------|
| `beta_sm_u1_total` | b₁(SM) = 41/10 |
| `beta_sm_su2_total` | b₂(SM) = -19/6 |
| `beta_sm_su3_total` | b₃(SM) = -7 |
| `gap_sm_ratio` | (b₁−b₂)/(b₂−b₃) = 218/115 |

#### SU(N) Group Theory

| Canonical | Description |
|-----------|-------------|
| `group_c2_adj_su3` | C₂(adj SU(3)) = 3 |
| `group_c2_fund_su3` | C₂(fund SU(3)) = 4/3 |
| `group_c2_adj_su2` | C₂(adj SU(2)) = 2 |
| `group_c2_fund_su2` | C₂(fund SU(2)) = 3/4 |
| `group_s2_fundamental` | S₂(fund) = 1/2 |
| `group_sm_generation_count` | 3 |

#### QED Coefficients

| Canonical | Description |
|-----------|-------------|
| `qed_a1_schwinger` | A₁ = 1/2 (Schwinger term) |
| `qed_a2_rational_term` | 197/144 |
| `qed_a2_pi2_coeff` | 1/12 |
| `qed_a2_zeta3_coeff` | 3/4 |
| `qed_a4_laporta` | A₄ = -1.912... (30 digits) |
| `coupling_electron_anomalous_moment` | a_e measured |

#### Electroweak

| Canonical | Description |
|-----------|-------------|
| `ew_sin2_eff_measured` | sin²θ_eff from LEP/SLD |
| `ew_delta_rho` | One-loop ρ parameter |
| `ew_mw_pdg_2024` | World average M_W |
| `ew_gamma_z_had_measured` | Z hadronic width |
| `ew_r_l_measured` | R_l = Γ_had/Γ_lep |

#### Cosmology

| Canonical | Description |
|-----------|-------------|
| `cosmo_h0_planck` | H₀ = 67.4 km/s/Mpc (CMB) |
| `cosmo_h0_shoes` | H₀ = 73.04 km/s/Mpc (local) |
| `cosmo_omega_b_planck` | Baryon density Ω_b |
| `cosmo_omega_dm_planck` | Dark matter density Ω_DM |
| `cosmo_omega_de_planck` | Dark energy density Ω_Λ |
| `cosmo_dm_to_baryon_planck` | Ω_DM/Ω_b = 5.3204 |
| `cosmo_neff_standard` | N_eff = 3.044 (SM prediction) |

#### SI Defining Constants

| Canonical | Description |
|-----------|-------------|
| `si_speed_of_light` | c = 299792458 m/s (exact) |
| `si_planck_constant` | h (exact) |
| `si_elementary_charge` | e (exact) |
| `si_boltzmann_constant` | k_B (exact) |
| `si_avogadro_number` | N_A (exact) |

#### General Relativity

| Canonical | Description |
|-----------|-------------|
| `gr_newton_g` | G = 6.674×10⁻¹¹ |
| `gr_planck_time` | t_P = 5.39×10⁻⁴⁴ s |
| `gr_planck_length` | l_P = 1.62×10⁻³⁵ m |
| `gr_mercury_perihelion_measured` | 42.98 arcsec/century |

#### Nuclear and Hadron

| Canonical | Description |
|-----------|-------------|
| `mass_neutron_proton_diff` | m_n - m_p = 1.293 MeV |
| `energy_deuteron_binding` | B_d = 2.225 MeV |
| `nuclear_binding_av` | SEMF volume term |
| `nuclear_binding_as` | SEMF surface term |

### vdr_constants — Q335 Transcendental Constants

Directive: `{"type": "vdr_constants", "args": []}`

~30 constants at 100+ digit precision. Use for high-precision transcendental arithmetic.

| Canonical | Constant |
|-----------|----------|
| `geom_pi` | π |
| `geom_e_euler` | e |
| `geom_sqrt2` | √2 |
| `geom_sqrt3` | √3 |
| `geom_ln2` | ln(2) |
| `geom_ln3` | ln(3) |
| `geom_golden_ratio` | φ = (1+√5)/2 |
| `geom_zeta2` | ζ(2) = π²/6 |
| `geom_zeta3` | ζ(3) (Apéry's constant) |
| `geom_catalan` | Catalan's constant |
| `geom_two_pi` | 2π |
| `geom_pi_squared` | π² |

Access pattern: `vdr_constants.{canonical_name}`

### User Data

Any JSON file or directory can be mounted:

```json
{"type": "mount", "args": ["mydata", "path/to/file.json"]}
```

## Patterns

### Exact Arithmetic with Input Values

Compute 1/3 + 1/6:

input.json:
```json
{
  "data": {
    "a": {"value": {"v": 1, "d": 3, "r": 0}},
    "b": {"value": {"v": 1, "d": 6, "r": 0}}
  }
}
```

experiment.json:
```json
{
  "name": "fraction_sum",
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "input.a", "args": [{"type": "variable", "variable": "A"}]},
      {"predicate": "input.b", "args": [{"type": "variable", "variable": "B"}]},
      {"predicate": "add", "args": [
        {"type": "variable", "variable": "A"},
        {"type": "variable", "variable": "B"},
        {"type": "variable", "variable": "Sum"}
      ]}
    ]
  }],
  "outputs": [{"name": "sum", "variable": "Sum", "description": "A + B exact"}]
}
```

Result: sum = VDR(1, 2, 0) — exactly 1/2.

### Identity Verification with vdr_data

Verify that the electron mass ratio matches: m_μ/m_e ≈ ratio_muon_electron.

input.json: `{}`

experiment.json:
```json
{
  "name": "mass_ratio_check",
  "directives": [{"type": "vdr_data", "args": []}],
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "vdr_data.mass_muon", "args": [{"type": "variable", "variable": "Mmu"}]},
      {"predicate": "vdr_data.mass_electron", "args": [{"type": "variable", "variable": "Me"}]},
      {"predicate": "div", "args": [
        {"type": "variable", "variable": "Mmu"},
        {"type": "variable", "variable": "Me"},
        {"type": "variable", "variable": "Ratio"}
      ]},
      {"predicate": "vdr_data.ratio_muon_electron", "args": [{"type": "variable", "variable": "Published"}]}
    ]
  }],
  "outputs": [
    {"name": "ratio_computed", "variable": "Ratio", "description": "m_mu / m_e computed"},
    {"name": "ratio_published", "variable": "Published", "description": "Published ratio from dataset"}
  ]
}
```

### Computation with Constants from vdr_data

Compute the Bohr radius: a₀ = ħc / (m_e c² α) = ħ / (m_e c α).

input.json: `{}`

experiment.json:
```json
{
  "name": "bohr_radius",
  "directives": [{"type": "vdr_data", "args": []}],
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "vdr_data.coupling_alpha_em", "args": [{"type": "variable", "variable": "Alpha"}]},
      {"predicate": "vdr_data.mass_electron", "args": [{"type": "variable", "variable": "Me"}]},
      {"predicate": "mul", "args": [
        {"type": "variable", "variable": "Me"},
        {"type": "variable", "variable": "Alpha"},
        {"type": "variable", "variable": "MeAlpha"}
      ]},
      {"predicate": "vdr_data.si_hbar_c_mev_fm", "args": [{"type": "variable", "variable": "HbarC"}]},
      {"predicate": "div", "args": [
        {"type": "variable", "variable": "HbarC"},
        {"type": "variable", "variable": "MeAlpha"},
        {"type": "variable", "variable": "A0"}
      ]}
    ]
  }],
  "outputs": [
    {"name": "bohr_radius_fm", "variable": "A0", "description": "Bohr radius in fm"}
  ]
}
```

### Comparison Against a Threshold

Check whether the top quark is heavier than the Higgs:

input.json: `{}`

experiment.json:
```json
{
  "name": "top_vs_higgs",
  "directives": [{"type": "vdr_data", "args": []}],
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "vdr_data.mass_top_quark", "args": [{"type": "variable", "variable": "Mt"}]},
      {"predicate": "vdr_data.mass_higgs_boson", "args": [{"type": "variable", "variable": "Mh"}]},
      {"predicate": "sub", "args": [
        {"type": "variable", "variable": "Mt"},
        {"type": "variable", "variable": "Mh"},
        {"type": "variable", "variable": "Diff"}
      ]},
      {"predicate": "gt", "args": [
        {"type": "variable", "variable": "Mt"},
        {"type": "variable", "variable": "Mh"}
      ]}
    ]
  }],
  "outputs": [
    {"name": "mass_top", "variable": "Mt"},
    {"name": "mass_higgs", "variable": "Mh"},
    {"name": "difference", "variable": "Diff", "description": "m_t - m_H in MeV"}
  ]
}
```

If the `gt` comparison fails (top is NOT heavier), the query returns zero rows and no outputs appear. Zero rows from a comparison means the condition is false.

### Mixed Input and Dataset Values

Verify a user-provided value against the dataset:

input.json:
```json
{
  "data": {
    "my_alpha_inv": {"value": {"v": 137036, "d": 1000, "r": 0}}
  }
}
```

experiment.json:
```json
{
  "name": "alpha_check",
  "directives": [{"type": "vdr_data", "args": []}],
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "input.my_alpha_inv", "args": [{"type": "variable", "variable": "MyVal"}]},
      {"predicate": "vdr_data.coupling_alpha_em_inverse", "args": [{"type": "variable", "variable": "Published"}]},
      {"predicate": "sub", "args": [
        {"type": "variable", "variable": "MyVal"},
        {"type": "variable", "variable": "Published"},
        {"type": "variable", "variable": "Diff"}
      ]}
    ]
  }],
  "outputs": [
    {"name": "my_value", "variable": "MyVal"},
    {"name": "published", "variable": "Published"},
    {"name": "difference", "variable": "Diff"}
  ]
}
```

### Inline Constants with Set

When a value is not in any data source, use `set` to bind it directly:

input.json: `{}`

experiment.json:
```json
{
  "name": "inline_calc",
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "set", "args": [
        {"type": "variable", "variable": "A"},
        {"type": "vdr", "v": 22, "d": 7, "r": 0}
      ]},
      {"predicate": "set", "args": [
        {"type": "variable", "variable": "B"},
        {"type": "vdr", "v": 355, "d": 113, "r": 0}
      ]},
      {"predicate": "sub", "args": [
        {"type": "variable", "variable": "B"},
        {"type": "variable", "variable": "A"},
        {"type": "variable", "variable": "Diff"}
      ]}
    ]
  }],
  "outputs": [
    {"name": "pi_approx_1", "variable": "A", "description": "22/7"},
    {"name": "pi_approx_2", "variable": "B", "description": "355/113"},
    {"name": "difference", "variable": "Diff", "description": "355/113 - 22/7"}
  ]
}
```

### User-Uploaded Data

When the user provides a JSON file, mount it and query it:

```json
{
  "directives": [
    {"type": "mount", "args": ["mydata", "/path/to/uploaded/file.json"]}
  ],
  "rules": [{
    "head": "", "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "mydata.items.X.value", "args": [{"type": "variable", "variable": "Val"}]},
      {"predicate": "gt", "args": [
        {"type": "variable", "variable": "Val"},
        {"type": "number", "number": 100}
      ]}
    ]
  }],
  "outputs": [
    {"name": "item", "variable": "X"},
    {"name": "value", "variable": "Val"}
  ]
}
```

When enumerating mounted data, the variable in the path segment (here `X`) binds to each key at that position. `X` already holds the item name — there is no separate `name` field to look up.

## Error Interpretation

| Stdout Contains | Meaning | Fix |
|---|---|---|
| `(not found: variable 'X')` | Variable X was never bound by any goal | Check that a goal binds X before it is used. Check canonical name spelling |
| `mount not found (zero rows): vdr_data` | Missing vdr_data directive | Add `{"type": "vdr_data", "args": []}` to directives |
| `mount not found (zero rows): input` | input.json not passed on command line | Run with both files: `prologify experiment run-once experiment.json input.json` |
| No output lines at all | Zero rows — no combinations satisfy all conditions | A comparison filtered out all rows (the condition is false), or a data path does not exist |
| VDR values in output | Success | Report as exact fractions |

**Zero rows is the most common failure.** The usual causes are:
1. A canonical name is misspelled — the data goal silently returns no matches
2. A comparison goal filtered out all rows — the condition is false
3. Variables were split across multiple rules — they must share one rule body
4. A variable name starts with lowercase — it is treated as a literal, not a variable

## Output Reporting Rules

- Report VDR values as fractions: "2/3" not "0.6667"
- Include the float approximation when it aids understanding: "172570 MeV (172570/1)"
- Cite canonical names as data sources: "electron mass from vdr_data.mass_electron"
- State whether constraints hold: "the identity holds — the difference is exactly zero" or "the constraint fails — zero rows returned, meaning the condition is false"
- When input.json provided values, cite the key names
- Do not recall data values from training data — every value comes from the engine output
