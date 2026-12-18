# Prologify Web Server

The prologify web server provides a browser-based interface for data browsing, query execution, experiment management, function exploration, and help documentation. All features available in the CLI and REPL are accessible through the web UI.

## Starting the Server

```
prologify serve                        # Default: localhost:8080
prologify serve --port 9090            # Custom port
prologify serve --host 0.0.0.0         # Listen on all interfaces
prologify serve --no-cdn               # Use self-hosted static files
```

Open `http://localhost:8080` in a browser.

## Technology

Three CDN-loaded libraries. No npm, no Node, no build step.

| Library | Purpose | Size |
|---------|---------|------|
| Datastar v1.0.5 | Backend-driven SSE reactivity | 12 KB |
| Tailwind CSS | Utility-first styling | CDN script |
| ECharts v5 | Data visualisation | 1 MB |

The Python backend uses `http.server` from the standard library. The server renders HTML fragments and pushes them to the browser as Server-Sent Events. The browser morphs them into the DOM without full page reloads.

## Page Layout

```
┌─────────────────────────────────────────────────────────┐
│  prologify                                    [status]  │
├──────────────┬──────────────────────────────────────────┤
│              │                                          │
│  Navigation  │  Main Content Area                       │
│              │                                          │
│  > Data      │  (changes based on nav selection)        │
│  > Query     │                                          │
│  > Expts     │                                          │
│  > Functions │                                          │
│  > Help      │                                          │
│              ├──────────────────────────────────────────┤
│  Mount List  │                                          │
│              │  Detail / Output Panel                   │
│  sm          │                                          │
│  pctrm       │  (results, charts, edit forms)           │
│  vdr_data    │                                          │
│              │                                          │
├──────────────┴──────────────────────────────────────────┤
│  ?- sm.particles.Name.charge(Q).              [Run ▶]  │
└─────────────────────────────────────────────────────────┘
```

**Navigation sidebar** — section links. Clicking a section loads its content into the main area.

**Mount list** — always visible below navigation. Shows registered mounts. Click a mount name to browse its data. Add and remove mounts using the form at the bottom of the list.

**Main content area** — displays the content for the selected section.

**Detail panel** — below the main content. Shows query results, charts, value detail, edit forms, and experiment reports.

**PLF input bar** — always visible at the bottom of the page. Type any PLF query or directive. Press Run or Ctrl+Enter to execute. Results appear in the detail panel regardless of which section is active.

## Data Browser

Select the **Data** section or click a mount name. The browser shows an expandable tree of all mounted data.

**Branch nodes** display the child count. Click to expand.

**Leaf nodes** display the VDR value inline as `[V, D, R] (float)`. Click the breadcrumb to navigate back up the path.

**Inline editing** — hover over a leaf value to reveal the "edit" button. Click to open an inline form with the current value. Edit and click Save to write back through the mount. The updated value displays immediately.

**Search** — type in the search field to find data across all mounts. Results link back to the tree view. The search checks mount names, collection names, and key names.

## Query Editor

Select the **Query** section. Two modes are available via tabs.

### Text Mode

A PLF text editor with a Run button. Write any PLF query and execute it. Results display in the detail panel as a sortable, paginated table.

```
?- sm.particles.Name.charge(Q), Q > (1, 3).
```

The **Explain** button runs the analysis phase and displays the goal types, column bindings, width estimates, and execution order.

### Builder Mode

A point-and-click query builder. Each goal is a row with dropdowns that populate from the mounted data.

1. Select a **Mount** from the dropdown.
2. Select a **Collection** (the first-level children of the mount).
3. Enter a **Variable** name (or select a literal key).
4. Select a **Field** (the children of a sample record).
5. Enter a **Leaf variable** name to bind the field value.
6. Optionally add a **Filter**: select an operator and enter a comparison value.
7. Click **+ Add Goal** to add the goal to the list.
8. Repeat for additional goals.

Click **Run** to execute the built query. Click **To PLF** to convert the builder state into PLF text and switch to text mode for further editing.

## Results Table

Query results display as a table with column headers showing variable names.

**Sorting** — click a column header to sort ascending. Click again to sort descending. The sort arrow indicates the current sort column and direction.

**Pagination** — large result sets display 20 rows per page. Use the page controls to navigate.

**Export** — click **CSV** or **JSON** above the table to download the result set.

**VDR display** — VDR values show the exact triple `[V, D, R]` with the lossy float approximation in parentheses. Click a VDR cell to see the full-precision value.

## Charts

After running a query, a chart configuration panel appears below the result table.

1. Select a **Chart type**: bar, line, scatter, or pie.
2. Select the **X axis** column (labels or values).
3. Select the **Y axis** column (numeric values).
4. Click **Draw** to render the chart.

Charts use ECharts with a dark theme. VDR values are converted to float for charting. The exact VDR values remain in the result table.

| Chart Type | Use Case |
|------------|----------|
| Bar | Compare values across categories (particle masses, charges) |
| Line | Trends across ordered data (experiment chains, convergence) |
| Scatter | Correlation between two numeric columns |
| Pie | Proportions (gauge cost distribution, density fractions) |

## Experiment Manager

Select the **Experiments** section. If no experiment directory is mounted, a form appears to mount one.

### Experiment List

Each experiment shows its name, status badge (done/stale/pending), description, and a Run button.

| Status | Colour | Meaning |
|--------|--------|---------|
| done | green | Output exists and input hash matches |
| stale | yellow | Output exists but input has changed since last run |
| pending | grey | No output file exists |

Click an experiment name to open the detail view.

### Experiment Detail

A two-column layout:

**Left column — Inputs.** Each input data key shows its VDR value, unit, source, and notes. An "edit" button opens the inline edit form. Imports show their source (vdr-math or another experiment).

**Right column — Outputs.** Each output key shows its VDR value, notes, and provenance chain. Provenance lists which inputs contributed to each output.

**Footer** — run timestamp, duration, and dependency list.

**Run button** — executes the experiment. Progress appears in the detail panel. The status badge updates on completion.

### Create Experiment

Click **+ Create New** in the experiment list. Enter a name, description, and type (PLF or Python). Click Create to generate the experiment directory with template files.

## Function Registry

Select the **Functions** section. All registered PLF functions are listed, grouped by category.

Each function shows its signature: `name(args) → return_type`.

Click a function name to see its full documentation:
- Syntax
- Arguments with types and defaults
- Return type
- Examples
- Related functions

### Try-It Form

Each function detail view includes a form for direct execution. Enter argument values and click Execute. The result displays inline as a VDR value.

## Help Viewer

Select the **Help** section. The top level shows help categories.

Click a category to see its entries. Click an entry to see its full documentation.

**Search** — type in the search field. Results filter as you type (300ms debounce). Click a search result to view its documentation. Cross-reference links ("See also") are clickable.

## PLF Input Bar

The input bar at the bottom of the page is always active. It accepts any PLF text.

| Input | Action |
|-------|--------|
| `?- goals.` | Execute a query, display results |
| `:mount name "path"` | Register a mount, update mount list |
| `:unmount name` | Remove a mount |
| `:set path value` | Write a value |
| `:inspect path` | Display a value |
| `:experiment run name` | Run an experiment |
| `head(A, B) :- goals.` | Register a headed rule |

Ctrl+Enter submits the input. Results appear in the detail panel.

## API Endpoints

All endpoints except `/` and `/api/export` return SSE events with Datastar fragments.

### Data Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/mounts` | GET | List registered mounts |
| `/api/list?path=X` | GET | List children at dotted path |
| `/api/inspect?path=X` | GET | Resolve value at path |
| `/api/set` | POST | Write value at path |
| `/api/edit-form?path=X` | GET | Inline edit form for a value |
| `/api/mount` | POST | Register a new mount |
| `/api/unmount?name=X` | POST | Remove a mount |
| `/api/data-search?q=X` | GET | Search data across mounts |

### Query Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/query` | POST | Execute PLF query |
| `/api/query/sort` | GET | Re-sort a stored result |
| `/api/query/page` | GET | Paginate a stored result |
| `/api/export` | GET | Download result as CSV or JSON |
| `/api/chart` | GET | Generate ECharts chart from result |
| `/api/explain` | POST | Explain PLF analysis |

### Builder Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/builder/children` | GET | Populate dropdown options |
| `/api/builder/add-goal` | POST | Add a goal to the builder |
| `/api/builder/remove-goal` | POST | Remove a goal |
| `/api/builder/run` | POST | Execute the built query |
| `/api/builder/to-plf` | POST | Convert builder to PLF text |

### Experiment Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/experiment/list` | GET | List experiments |
| `/api/experiment/detail?name=X` | GET | Experiment detail view |
| `/api/experiment/create` | POST | Create from template |
| `/api/experiment/run?name=X` | POST | Run an experiment |
| `/api/experiment/mount` | POST | Mount experiments directory |
| `/api/experiment/create-form` | GET | Creation form |

### Function and Help Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/functions` | GET | Function registry listing |
| `/api/function/detail?name=X` | GET | Function documentation |
| `/api/function/try` | POST | Execute with arguments |
| `/api/help?name=X` | GET | Help entry |
| `/api/help/search?q=X` | GET | Search help |
| `/api/help/category?name=X` | GET | Help category listing |

### Navigation

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/nav?section=X` | GET | Load section content (data, query, experiments, functions, help) |
| `/api/clear-flash` | GET | Clear flash message |

## Self-Hosting for Offline Use

Download the CDN files into `prologify/server/static/`:

```bash
cd prologify/server/static
curl -O https://cdn.jsdelivr.net/gh/starfederation/datastar@v1.0.5/bundles/datastar.js
curl -O https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js
```

For Tailwind CSS, generate a static CSS file:

```bash
npx tailwindcss -o prologify/server/static/styles.css --minify
```

Start the server in offline mode:

```
prologify serve --no-cdn
```

The server serves the static files from `/static/` and uses a CSS link tag instead of the Tailwind CDN script.

## Architecture

```
prologify/server/
  __init__.py           Package init
  app.py                HTTP server, route handlers, SSE endpoints
  server.py             Compatibility shim (imports from app.py)
  sse.py                SSE event formatters for Datastar
  state.py              Session state: registry, query cache, experiment mount
  views/
    __init__.py          Package init
    layout.py            Main HTML page template
    components.py        Shared renderers: tables, flash, pagination, VDR cells
    data_browser.py      Tree view, inline edit, search
    query.py             Query editor, builder, explain output
    charts.py            Chart config, ECharts option builders
    experiments.py       Experiment list, detail, create form
  static/
    .gitkeep             Placeholder for self-hosted files
    README.md            Download instructions
```

All view modules produce HTML fragment strings. No template engine. The server renders HTML in Python string formatting and sends it via SSE. Tailwind classes are inline in the HTML strings.

