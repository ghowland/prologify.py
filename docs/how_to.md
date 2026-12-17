# How To Use Prologify

Practical examples of using prologify to query, verify, derive, and transform data. Each example shows the Python code and the JSON program format side by side where applicable.

All examples assume you have installed prologify and have data mounted:

```python
from prologify import (
    Fact, Rule, RuleSet, MountRegistry, JsonFileMount, JsonDirMount,
    search, search_full, ask, count, query, run_flow, run_flow_rule_set,
    v, atom, num, vdr_term, goal, load_rule_set, save_rule_set,
)
```

---

## 1. Mount Your Data

### Mount a single JSON file

```python
mount = JsonFileMount("inventory", "warehouse.json")
mount.load()
registry = MountRegistry()
registry.register(mount)
```

`warehouse.json`:
```json
{
  "items": [
    {"sku": "A100", "name": "widget", "price": 12, "stock": 340},
    {"sku": "A101", "name": "gadget", "price": 45, "stock": 82},
    {"sku": "A102", "name": "sprocket", "price": 7, "stock": 1500},
    {"sku": "A103", "name": "flange", "price": 23, "stock": 0}
  ],
  "warehouse": "north",
  "last_audit": "2026-11-15"
}
```

### Mount a directory of JSON files

```python
registry = MountRegistry()
registry.register(JsonDirMount("company", "data/company"))
```

Directory structure:
```
data/company/
  employees.json
  departments.json
  projects.json
  budgets.json
```

Each file becomes a top-level key under the mount name. `company.employees.0.name` loads `employees.json` and walks to `[0].name`.

### Mount multiple data sources

```python
registry = MountRegistry()
registry.register(JsonDirMount("hr", "data/hr"))
registry.register(JsonDirMount("finance", "data/finance"))
registry.register(JsonFileMount("config", "app_config.json"))
```

Queries can join across mounts. A single query can read from `hr.employees`, `finance.budgets`, and `config.thresholds` in the same goal list.

---

## 2. Query Data

### List all records

Enumerate every item and read one field per record.

```python
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
])
for row in result.rows:
    print(row.cols[result.col("Name")].atom_str)
```

Output:
```
widget
gadget
sprocket
flange
```

### Read multiple fields per record

Bind several fields from the same record by using the same variable `X` across goals.

```python
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
])
```

Each row contains Name, Price, and Stock for the same item. The shared `X` variable ensures the fields come from the same record.

### Read a specific record by index

Use a literal integer instead of a variable to skip enumeration.

```python
result = search_full(registry, [
    Fact("inventory.items.0.name", [v("Name")]),
    Fact("inventory.items.0.price", [v("Price")]),
])
```

Returns one row for the first item.

### Read a specific record by field value

Filter with an equality check on a known field value.

```python
result = search_full(registry, [
    Fact("inventory.items.X.sku", [atom("A101")]),
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
])
```

Returns one row where sku equals "A101".

---

## 3. Filter Data

### Numeric comparison

```python
# Items with price >= 20
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gte", [v("Price"), num(20)]),
])
```

### String equality

```python
# Employees in the engineering department
result = search_full(registry, [
    Fact("hr.employees.X.name", [v("Name")]),
    Fact("hr.employees.X.department", [v("Dept")]),
    Fact("eq", [v("Dept"), atom("engineering")]),
])
```

### String inequality

```python
# All departments except marketing
result = search_full(registry, [
    Fact("hr.departments.X.name", [v("Dept")]),
    Fact("neq", [v("Dept"), atom("marketing")]),
])
```

### Range filter

```python
# Items with price between 10 and 50
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gte", [v("Price"), num(10)]),
    Fact("lte", [v("Price"), num(50)]),
])
```

### Zero stock filter

```python
# Items that are out of stock
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("eq", [v("Stock"), num(0)]),
])
```

---

## 4. Compute Derived Values

### Arithmetic on fields

```python
# Total value = price * stock for each item
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("mul", [v("Price"), v("Stock"), v("TotalValue")]),
])
```

Each row now has a TotalValue column computed from Price and Stock.

### Chain multiple computations

```python
# Discounted price = price - (price * discount_rate)
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("set", [v("Rate"), num(0.15)]),
    Fact("mul", [v("Price"), v("Rate"), v("Discount")]),
    Fact("sub", [v("Price"), v("Discount"), v("FinalPrice")]),
])
```

### Compute with VDR exact arithmetic

```python
# Exact fractional computation: 1/3 + 1/6 = 1/2
result = search_full(registry, [
    Fact("set", [v("A"), vdr_term(1, 3, 0)]),
    Fact("set", [v("B"), vdr_term(1, 6, 0)]),
    Fact("add", [v("A"), v("B"), v("Sum")]),
])
# Sum is VDR(1, 2) — exactly 0.5, no floating point error
```

---

## 5. Join Across Data Sources

### Join two files in the same mount

```python
# Join employees with their department budgets
result = search_full(registry, [
    Fact("company.employees.X.name", [v("EmpName")]),
    Fact("company.employees.X.dept_id", [v("DeptId")]),
    Fact("company.departments.DeptId.name", [v("DeptName")]),
    Fact("company.departments.DeptId.budget", [v("Budget")]),
])
```

The variable `DeptId` is bound by the first goal and used as a literal path segment in the second goal. This performs an index join — the department record at position DeptId is resolved directly, not enumerated.

### Join across mounts

```python
# Join HR employees with finance salary bands
result = search_full(registry, [
    Fact("hr.employees.X.name", [v("Name")]),
    Fact("hr.employees.X.level", [v("Level")]),
    Fact("finance.salary_bands.Level.min", [v("MinSalary")]),
    Fact("finance.salary_bands.Level.max", [v("MaxSalary")]),
])
```

### Self-join: compare records within the same collection

```python
# Find all pairs of items where item A costs more than item B
result = search_full(registry, [
    Fact("inventory.items.X.name", [v("NameA")]),
    Fact("inventory.items.X.price", [v("PriceA")]),
    Fact("inventory.items.Y.name", [v("NameB")]),
    Fact("inventory.items.Y.price", [v("PriceB")]),
    Fact("gt", [v("PriceA"), v("PriceB")]),
])
```

---

## 6. Existence and Counting

### Check if something exists

```python
# Does any item cost more than 100?
exists = ask(registry, [
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gt", [v("Price"), num(100)]),
])
# Returns True or False
```

### Count matching records

```python
# How many items are in stock?
n = count(registry, [
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("gt", [v("Stock"), num(0)]),
])
# Returns an integer
```

---

## 7. Sort Results

### Sort by a numeric column

```python
result = query(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
], sort_column="Price", ascending=True)
```

### Sort by a string column

```python
result = query(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.sku", [v("SKU")]),
], sort_column="Name", ascending=True)
```

Numbers sort before atoms. VDR values sort by their float representation.

---

## 8. Derive Relations (Datalog Rules)

### Publish a derived relation

A headed rule publishes its output rows into a named relation that later rules can query.

```python
rs = RuleSet("derive_expensive")

# Rule 0: derive "expensive(Name, Price)" from items where price >= 30
r0 = Rule()
r0.head = "expensive"
r0.head_fact = Fact("expensive", [v("Name"), v("Price")])
r0.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gte", [v("Price"), num(30)]),
]

# Rule 1: query the derived relation
r1 = Rule()
r1.body = [
    Fact("expensive", [v("ItemName"), v("ItemPrice")]),
]

rs.rules = [r0, r1]
flow_result = run_flow_rule_set(registry, rs)
```

Rule 0 runs first, publishes rows into the "expensive" relation. Rule 1 queries that relation and seals the results.

### Derive a classification relation

```python
rs = RuleSet("classify_stock")

# Rule 0: "low_stock(Name, Stock)" for items with stock < 100
r0 = Rule()
r0.head = "low_stock"
r0.head_fact = Fact("low_stock", [v("Name"), v("Stock")])
r0.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("lt", [v("Stock"), num(100)]),
]

# Rule 1: "adequate_stock(Name, Stock)" for items with stock >= 100
r1 = Rule()
r1.head = "adequate_stock"
r1.head_fact = Fact("adequate_stock", [v("Name"), v("Stock")])
r1.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("gte", [v("Stock"), num(100)]),
]

# Rule 2: query low stock items
r2 = Rule()
r2.body = [
    Fact("low_stock", [v("AlertName"), v("AlertStock")]),
]

rs.rules = [r0, r1, r2]
flow_result = run_flow_rule_set(registry, rs)
```

---

## 9. Transitive Closure

### Find all reachable nodes in a graph

Given a graph as edge records, compute the full transitive closure.

`graph.json`:
```json
{
  "edges": [
    {"from": "a", "to": "b"},
    {"from": "b", "to": "c"},
    {"from": "c", "to": "d"},
    {"from": "a", "to": "d"}
  ]
}
```

```python
from prologify.engine.silog_saturation import run_saturation

mount = JsonFileMount("graph", "graph.json")
mount.load()
registry = MountRegistry()
registry.register(mount)

# Rule 1: direct edges
r1 = Rule()
r1.head = "reachable"
r1.head_fact = Fact("reachable", [v("From"), v("To")])
r1.body = [
    Fact("graph.edges.X.from", [v("From")]),
    Fact("graph.edges.X.to", [v("To")]),
]

# Rule 2: transitive step
r2 = Rule()
r2.head = "reachable"
r2.head_fact = Fact("reachable", [v("From"), v("To")])
r2.body = [
    Fact("reachable", [v("From"), v("Mid")]),
    Fact("reachable", [v("Mid"), v("To")]),
]

relations = run_saturation(registry, [(r1, "direct"), (r2, "transitive")])

# Find the reachable relation
for rel in relations:
    if rel.name == "reachable":
        for row in rel.rows:
            print(row.cols[0].atom_str, "->", row.cols[1].atom_str)
```

Output:
```
a -> b
b -> c
c -> d
a -> d
a -> c
b -> d
```

The saturation engine runs both rules repeatedly until no new pairs appear.

### Ancestor query on a hierarchy

```json
{
  "reports_to": [
    {"employee": "alice", "manager": "bob"},
    {"employee": "bob", "manager": "carol"},
    {"employee": "carol", "manager": "dave"},
    {"employee": "eve", "manager": "bob"}
  ]
}
```

```python
# Rule 1: direct reports
r1 = Rule()
r1.head = "manages"
r1.head_fact = Fact("manages", [v("Manager"), v("Employee")])
r1.body = [
    Fact("org.reports_to.X.employee", [v("Employee")]),
    Fact("org.reports_to.X.manager", [v("Manager")]),
]

# Rule 2: transitive management
r2 = Rule()
r2.head = "manages"
r2.head_fact = Fact("manages", [v("Manager"), v("Employee")])
r2.body = [
    Fact("manages", [v("Manager"), v("Mid")]),
    Fact("manages", [v("Mid"), v("Employee")]),
]

relations = run_saturation(registry, [(r1, "direct"), (r2, "transitive")])
```

Now "manages" contains both direct and indirect reports. Dave manages everyone. Bob manages alice and eve directly, plus anyone alice or eve manage.

---

## 10. Negation

### Find records NOT in a derived set

```python
rs = RuleSet("find_unvisited")

# Rule 0: derive "visited(City)" from travel log
r0 = Rule()
r0.head = "visited"
r0.head_fact = Fact("visited", [v("City")])
r0.body = [
    Fact("travel.log.X.city", [v("City")]),
]

# Rule 1: find cities in the full list that are NOT visited
r1 = Rule()
r1.body = [
    Fact("travel.all_cities.X.name", [v("City")]),
    Fact("!visited", [v("City")]),
]

rs.rules = [r0, r1]
flow_result = run_flow_rule_set(registry, rs)
```

The `!` prefix on `visited` performs negation-as-failure. A city passes if it does NOT appear in the visited relation.

### Exclude specific categories

```python
rs = RuleSet("non_food_items")

# Rule 0: derive food items
r0 = Rule()
r0.head = "food_item"
r0.head_fact = Fact("food_item", [v("Id")])
r0.body = [
    Fact("store.products.X.id", [v("Id")]),
    Fact("store.products.X.category", [v("Cat")]),
    Fact("eq", [v("Cat"), atom("food")]),
]

# Rule 1: all products that are not food
r1 = Rule()
r1.body = [
    Fact("store.products.X.id", [v("Id")]),
    Fact("store.products.X.name", [v("Name")]),
    Fact("!food_item", [v("Id")]),
]

rs.rules = [r0, r1]
```

---

## 11. Aggregation

### Count rows in a derived relation

```python
rs = RuleSet("count_expensive")

# Rule 0: derive expensive items
r0 = Rule()
r0.head = "expensive"
r0.head_fact = Fact("expensive", [v("Name")])
r0.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gte", [v("Price"), num(30)]),
]

# Rule 1: count them
r1 = Rule()
r1.body = [
    Fact("count", [atom("expensive"), v("Total")]),
]

rs.rules = [r0, r1]
flow_result = run_flow_rule_set(registry, rs)
```

### Sum a column

```python
# Rule 0: derive item_value(Name, TotalValue)
r0 = Rule()
r0.head = "item_value"
r0.head_fact = Fact("item_value", [v("Name"), v("Value")])
r0.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("mul", [v("Price"), v("Stock"), v("Value")]),
]

# Rule 1: sum all values
r1 = Rule()
r1.body = [
    Fact("sum", [atom("item_value"), v("GrandTotal")]),
]
```

The `sum` builtin sums the last column of the named relation.

### Find min and max

```python
# min and max of a relation's last column
r_min = Rule()
r_min.body = [
    Fact("min", [atom("item_value"), v("Cheapest")]),
]

r_max = Rule()
r_max.body = [
    Fact("max", [atom("item_value"), v("MostExpensive")]),
]
```

---

## 12. Flow Derivation Chains

### Pipeline: enumerate, filter, compute, aggregate

```python
rs = RuleSet("full_pipeline")

# Step 0: get all items with stock > 0
r0 = Rule()
r0.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
    Fact("gt", [v("Stock"), num(0)]),
]

# Step 1: compute total value (uses prior columns)
r1 = Rule()
r1.body = [
    Fact("mul", [v("Price"), v("Stock"), v("TotalValue")]),
]

# Step 2: filter to high-value items
r2 = Rule()
r2.body = [
    Fact("gte", [v("TotalValue"), num(1000)]),
]

rs.rules = [r0, r1, r2]
flow_result = run_flow_rule_set(registry, rs)

# flow_result.results[0] = all in-stock items (3 columns)
# flow_result.results[1] = same items with TotalValue added
# flow_result.results[2] = only items with TotalValue >= 1000
```

Each step in the chain sees all columns from prior steps. Step 1 reads Price and Stock from step 0. Step 2 reads TotalValue from step 1.

### Pipeline with derived relations

```python
rs = RuleSet("derive_and_query")

# Step 0: publish category membership
r0 = Rule()
r0.head = "in_category"
r0.head_fact = Fact("in_category", [v("Name"), v("Cat")])
r0.body = [
    Fact("store.products.X.name", [v("Name")]),
    Fact("store.products.X.category", [v("Cat")]),
]

# Step 1: publish price info
r1 = Rule()
r1.head = "priced"
r1.head_fact = Fact("priced", [v("Name"), v("Price")])
r1.body = [
    Fact("store.products.X.name", [v("Name")]),
    Fact("store.products.X.price", [v("Price")]),
]

# Step 2: join the two relations
r2 = Rule()
r2.body = [
    Fact("in_category", [v("Name"), v("Cat")]),
    Fact("priced", [v("Name"), v("Price")]),
    Fact("eq", [v("Cat"), atom("electronics")]),
]

rs.rules = [r0, r1, r2]
flow_result = run_flow_rule_set(registry, rs)
# Results contain only electronics with their prices
```

---

## 13. Constraint Verification

### Verify a sum equals a known constant

```python
# Verify gauge indices sum to 6
result = ask(registry, [
    Fact("pctrm.gauge.index.U1", [v("N1")]),
    Fact("pctrm.gauge.index.SU2", [v("N2")]),
    Fact("pctrm.gauge.index.SU3", [v("N3")]),
    Fact("add", [v("N1"), v("N2"), v("S12")]),
    Fact("add", [v("S12"), v("N3"), v("Total")]),
    Fact("eq", [v("Total"), vdr_term(6, 1, 0)]),
])
# True if the constraint holds
```

### Verify a quantity is zero

```python
# Anomaly cancellation: Qe + 3*Qu + 3*Qd = 0
result = ask(registry, [
    Fact("sm.particles.electron.charge", [v("Qe")]),
    Fact("sm.particles.u.charge", [v("Qu")]),
    Fact("sm.particles.u.color_multiplicity", [v("Ncu")]),
    Fact("sm.particles.d.charge", [v("Qd")]),
    Fact("sm.particles.d.color_multiplicity", [v("Ncd")]),
    Fact("mul", [v("Qu"), v("Ncu"), v("QuNc")]),
    Fact("mul", [v("Qd"), v("Ncd"), v("QdNc")]),
    Fact("add", [v("Qe"), v("QuNc"), v("S1")]),
    Fact("add", [v("S1"), v("QdNc"), v("Total")]),
    Fact("eq", [v("Total"), vdr_term(0, 1, 0)]),
])
```

With VDR arithmetic, this check is exact. No floating point tolerance needed.

### Verify a value is within tolerance

```python
result = ask(registry, [
    Fact("set", [v("Predicted"), vdr_term(100, 1000, 0)]),
    Fact("set", [v("Measured"), vdr_term(99, 1000, 0)]),
    Fact("set", [v("Tolerance"), vdr_term(1, 100, 0)]),
    Fact("vdr_within_tolerance", [v("Predicted"), v("Measured"), v("Tolerance")]),
])
# True if |Predicted - Measured| <= Tolerance
```

### Verify all records satisfy a constraint

```python
# Check that every employee has a salary above minimum wage
n_employees = count(registry, [
    Fact("hr.employees.X.name", [v("Name")]),
])

n_above_min = count(registry, [
    Fact("hr.employees.X.name", [v("Name")]),
    Fact("hr.employees.X.salary", [v("Salary")]),
    Fact("gte", [v("Salary"), num(15)]),
])

all_compliant = (n_employees == n_above_min)
```

---

## 14. JSON Programs

### Write a query as a JSON file

```json
{
  "name": "in_stock_items",
  "rules": [{
    "head": "",
    "head_fact": {"predicate": "", "args": []},
    "body": [
      {"predicate": "inventory.items.X.name",
       "args": [{"type": "variable", "variable": "Name"}]},
      {"predicate": "inventory.items.X.stock",
       "args": [{"type": "variable", "variable": "Stock"}]},
      {"predicate": "gt",
       "args": [{"type": "variable", "variable": "Stock"},
                {"type": "number", "number": 0}]}
    ]
  }]
}
```

```python
rule_set = load_rule_set("programs/in_stock_items.json")
flow_result = run_flow_rule_set(registry, rule_set)
```

### Write a multi-step program as JSON

```json
{
  "name": "stock_report",
  "rules": [
    {
      "head": "valued_item",
      "head_fact": {"predicate": "valued_item", "args": [
        {"type": "variable", "variable": "Name"},
        {"type": "variable", "variable": "Value"}
      ]},
      "body": [
        {"predicate": "inventory.items.X.name",
         "args": [{"type": "variable", "variable": "Name"}]},
        {"predicate": "inventory.items.X.price",
         "args": [{"type": "variable", "variable": "Price"}]},
        {"predicate": "inventory.items.X.stock",
         "args": [{"type": "variable", "variable": "Stock"}]},
        {"predicate": "mul",
         "args": [{"type": "variable", "variable": "Price"},
                  {"type": "variable", "variable": "Stock"},
                  {"type": "variable", "variable": "Value"}]}
      ]
    },
    {
      "head": "",
      "head_fact": {"predicate": "", "args": []},
      "body": [
        {"predicate": "sum",
         "args": [{"type": "atom", "atom": "valued_item"},
                  {"type": "variable", "variable": "GrandTotal"}]}
      ]
    }
  ]
}
```

Rule 0 derives a "valued_item" relation with Name and Value columns. Rule 1 sums the Value column across all valued items.

### Create a program in Python and save it

```python
rs = RuleSet("my_query")
r = Rule()
r.body = [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("gte", [v("Price"), num(20)]),
]
rs.rules = [r]

save_rule_set("programs/expensive_items.json", rs)
```

The saved file is valid JSON that can be loaded and executed by any prologify instance.

---

## 15. Typed Execution Pipelines

The `execute_flow` function runs a JSON-configured pipeline with named steps, conditional gates, and result references.

```python
from prologify.engine.silog_flow import execute_flow

flow_config = {
    "name": "inventory_check",
    "items": [
        {
            "name": "get_items",
            "operation": "SilogQuery",
            "output_name": "items",
            "rule_set": {
                "name": "all_items",
                "rules": [{
                    "head": "",
                    "head_fact": {"predicate": "", "args": []},
                    "body": [
                        {"predicate": "inventory.items.X.name",
                         "args": [{"type": "variable", "variable": "Name"}]},
                        {"predicate": "inventory.items.X.stock",
                         "args": [{"type": "variable", "variable": "Stock"}]}
                    ]
                }]
            }
        },
        {
            "name": "check_any_items",
            "operation": "TestBool",
            "output_name": "has_items",
            "input_index": 0
        },
        {
            "name": "count_items",
            "operation": "SilogCount",
            "output_name": "item_count",
            "rule_set": {
                "name": "count",
                "rules": [{
                    "head": "",
                    "head_fact": {"predicate": "", "args": []},
                    "body": [
                        {"predicate": "inventory.items.X.name",
                         "args": [{"type": "variable", "variable": "Name"}]}
                    ]
                }]
            }
        }
    ]
}

results = execute_flow(registry, flow_config)
# results[0].kind == "query", results[0].result.rows has all items
# results[1].kind == "gate", results[1].pass_val is True if items exist
# results[2].kind == "operation", results[2].number is the count
```

If the TestBool gate returns False, all subsequent items are skipped (kind == "none").

---

## 16. Use the ClassMount for Dynamic Data

### Mount a Python function as a data source

```python
from prologify import ClassMount, MountRegistry
from prologify.core.types import PathNotFound

prices = {"BTC": 43250.00, "ETH": 2280.00, "SOL": 98.50}

def get_price(segments):
    if len(segments) == 1 and segments[0] in prices:
        return prices[segments[0]]
    return PathNotFound(".".join(segments), 0, "", segments[0] if segments else "")

def list_symbols(segments):
    if len(segments) == 0:
        return sorted(prices.keys())
    return []

mount = ClassMount("crypto", get_price, None, list_symbols)
registry = MountRegistry()
registry.register(mount)

# Query it like any other mount
result = search_full(registry, [
    Fact("crypto.X", [v("Price")]),
])
# Enumerates BTC, ETH, SOL with their prices
```

### Mount a database query result

```python
import sqlite3

conn = sqlite3.connect("app.db")

def db_get(segments):
    if len(segments) == 2:
        table, key = segments
        cursor = conn.execute(
            "SELECT value FROM kv WHERE table_name=? AND key=?",
            (table, key)
        )
        row = cursor.fetchone()
        if row:
            return row[0]
    return PathNotFound(".".join(segments), 0, "", segments[0] if segments else "")

def db_list(segments):
    if len(segments) == 0:
        cursor = conn.execute("SELECT DISTINCT table_name FROM kv")
        return [row[0] for row in cursor.fetchall()]
    if len(segments) == 1:
        cursor = conn.execute(
            "SELECT key FROM kv WHERE table_name=?", (segments[0],)
        )
        return [row[0] for row in cursor.fetchall()]
    return []

mount = ClassMount("db", db_get, None, db_list)
registry.register(mount)
```

Now prologify queries can join SQL data with JSON data in the same goal list.

---

## 17. Modify Data Through Mounts

### Set a value

```python
registry.set_value("inventory.items.0.stock", 500)
```

The change is applied to the in-memory data. For JsonFileMount, call `mount.save()` to persist to disk.

### Query, modify, re-query

```python
# Read current stock
result = search_full(registry, [
    Fact("inventory.items.0.stock", [v("Stock")]),
])
current = result.rows[0].cols[result.col("Stock")].number_value

# Update
registry.set_value("inventory.items.0.stock", current + 100)

# Re-query to verify
result2 = search_full(registry, [
    Fact("inventory.items.0.stock", [v("Stock")]),
])
```

---

## 18. Format and Display Results

### Format rows with a template

```python
from prologify.engine.silog_helpers import format_rows

result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
    Fact("inventory.items.X.stock", [v("Stock")]),
])

lines = format_rows(result, "{Name}: ${Price} x {Stock} units")
for line in lines:
    print(line)
```

Output:
```
widget: $12 x 340 units
gadget: $45 x 82 units
sprocket: $7 x 1500 units
flange: $23 x 0 units
```

### Display as a formatted table

```python
from prologify.display import format_query_result

result = search_full(registry, [
    Fact("inventory.items.X.name", [v("Name")]),
    Fact("inventory.items.X.price", [v("Price")]),
])

print(format_query_result(result))
```

Output:
```
X:num  Name:atom   Price:num
-----  ---------   ---------
0      widget      12
1      gadget      45
2      sprocket    7
3      flange      23
4 rows
```

### Extract column values for use in Python

```python
from prologify.engine.silog_helpers import extract_targets

result = search_full(registry, [
    Fact("inventory.items.X.price", [v("Price")]),
])

prices = extract_targets(result, "Price")
# [12, 45, 7, 23] — plain Python list of ints
```

---

## 19. Substitution and Program Generation

### Substitute a variable across a rule set

```python
from prologify.engine.silog_helpers import substitute_rule_set

rs = RuleSet("template")
r = Rule()
r.body = [
    Fact("inventory.items.Slot.name", [v("Name")]),
    Fact("inventory.items.Slot.price", [v("Price")]),
]
rs.rules = [r]

# Generate a query for slot 2
specific = substitute_rule_set(rs, "Slot", 2)
# specific.rules[0].body[0].predicate is now "inventory.items.2.name"
```

### Generate multiple queries from a template

```python
for slot in range(4):
    specific = substitute_rule_set(rs, "Slot", slot)
    result = run_flow_rule_set(registry, specific)
    sealed = result.results[0]
    if len(sealed.rows) > 0:
        print("Slot %d: %s" % (slot, sealed.rows[0].cols[0].atom_str))
```

---

## 20. VDR Constants and Transcendental Functions

### Access mathematical constants

```python
from prologify.mount.vdr_constants_mount import VdrConstantMount

registry.register(VdrConstantMount())

pi = registry.resolve("vdr_constants.pi")
e = registry.resolve("vdr_constants.e")
sqrt2 = registry.resolve("vdr_constants.sqrt2")
zeta3 = registry.resolve("vdr_constants.zeta3")
```

All constants are VDR objects with Q335 precision (335 correct digits).

### Compute transcendental functions in queries

```python
# Compute sin(pi/6) with 20-term Taylor series
result = search_full(registry, [
    Fact("set", [v("X"), vdr_term(1, 6, 0)]),
    Fact("vdr_pi_machin", [num(160), v("Pi")]),
    Fact("mul", [v("X"), v("Pi"), v("Angle")]),
    Fact("vdr_sin", [v("Angle"), num(20), v("SinVal")]),
])
# SinVal is VDR(1, 2) — exactly 0.5
```

### Exact matrix operations

```python
# Solve a linear system Ax = b using VDR matrices
result = search_full(registry, [
    Fact("set", [v("A"), mat_term]),    # VdrMat term
    Fact("set", [v("B"), vec_term]),    # VdrVec term
    Fact("vdr_mat_solve", [v("A"), v("B"), v("X")]),
])
# X is the exact rational solution vector
```

---

## 21. Working With Test Batteries

### Load and inspect a test battery

```python
import json

with open("data/pctrm/tests/gauge_structure_cd_v2.json") as f:
    battery = json.load(f)

print("Battery:", battery["battery_name"])
print("Pass: %d  Fail: %d  Pending: %d" % (
    battery["pass"], battery["fail"], battery["pending"]
))

for t in battery["tests"]:
    print("  [%s] %s" % (t["status"], t["name"]))
```

### Verify battery tests programmatically

```python
for t in battery["tests"]:
    if t["status"] != "pass":
        continue
    pred = t["predicted"]
    meas = t["measured"]
    pred_val = pred["v"] / max(pred["d"], 1)
    meas_val = meas["v"] / max(meas["d"], 1)
    match = ask(registry, [
        Fact("set", [v("P"), vdr_term(pred["v"], pred["d"], pred.get("r", 0))]),
        Fact("set", [v("M"), vdr_term(meas["v"], meas["d"], meas.get("r", 0))]),
        Fact("vdr_within_tolerance", [
            v("P"), v("M"),
            vdr_term(t["tolerance"]["v"], t["tolerance"]["d"], t["tolerance"].get("r", 0)),
        ]),
    ])
    tag = "OK" if match else "MISMATCH"
    print("  [%s] %s: pred=%s meas=%s" % (tag, t["name"], pred_val, meas_val))
```

---

## 22. Common Patterns Summary

| Task | Approach |
|------|----------|
| List all records | Pattern with variable X: `mount.collection.X.field(Value)` |
| Filter by value | Add `eq`, `neq`, `gt`, `gte`, `lt`, `lte` goal after the pattern |
| Join two collections | Share a variable between patterns on different paths |
| Join across mounts | Same as join — the variable bridges the mount boundary |
| Compute a value | Use `add`, `sub`, `mul`, `div` with an output variable |
| Check existence | `ask(registry, goals)` returns True/False |
| Count results | `count(registry, goals)` returns an integer |
| Sort output | `query(registry, goals, sort_column="Col")` |
| Derive a relation | Headed rule publishes to a named relation |
| Transitive closure | Two headed rules (direct + recursive) with `run_saturation` |
| Negate a condition | Prefix relation name with `!` in a goal |
| Aggregate | `count`, `sum`, `min`, `max` over a named relation |
| Chain steps | Multiple rules in a RuleSet with `run_flow` |
| Exact arithmetic | Use `vdr_term(v, d, r)` instead of `num(value)` |
| Verify constraint | `ask` with an `eq` goal at the end |
| Template query | `substitute_rule_set` replaces a variable with a literal |
| Dynamic data | `ClassMount` wraps any Python function as a data source |
| Modify data | `registry.set_value(path, value)` then re-query |
| Save program | `save_rule_set(path, rule_set)` writes JSON |
| Load program | `load_rule_set(path)` reads JSON |
