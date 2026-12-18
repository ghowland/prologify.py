# Datastar Integration Guide

Prologify uses Datastar v1.0.5 for reactive server-driven UI updates in the web server. This document describes how the integration works, what patterns are used, and what constraints Datastar v1.0.5 imposes.

## Datastar Version

The server loads Datastar v1.0.5 from CDN:

```
https://cdn.jsdelivr.net/gh/starfederation/datastar@v1.0.5/bundles/datastar.js
```

This is the standard bundle. The Rocket bundle (`datastar-rocket.js`) is not used.

## SSE Event Types

Datastar v1.0.5 supports exactly two SSE event types:

- `datastar-patch-elements` — patches HTML into the DOM
- `datastar-patch-signals` — updates reactive signal values

There is no `datastar-execute-script` event in v1.0.5. That event existed in older versions and was removed.

## SSE Event Format

Each SSE event is a block of lines ending with two newlines. The `event:` line names the event type. Each `data:` line carries one parameter.

### datastar-patch-elements

```
event: datastar-patch-elements
data: elements <div id="target">content</div>

```

Optional data lines:

| Line | Values | Default |
|------|--------|---------|
| `data: mode` | `outer`, `inner`, `replace`, `prepend`, `append`, `before`, `after`, `remove` | `outer` |
| `data: selector` | CSS selector | not needed for `outer` mode |

The `outer` mode is the default. It replaces the element matching the `id` in the HTML fragment. The element's `id` attribute determines the target.

The `remove` mode deletes the element matching the `selector`. No `elements` line is needed for removal.

### datastar-patch-signals

```
event: datastar-patch-signals
data: signals {foo: 1, bar: 2}

```

Optional: `data: onlyIfMissing true` updates a signal only if it does not already exist. Setting a signal to `null` removes it.

## Script Execution

Datastar v1.0.5 does not have a script execution event. To execute JavaScript on the client, the server appends a self-removing script tag to the body using `patch-elements`:

```
event: datastar-patch-elements
data: mode append
data: selector body
data: elements <script data-effect="el.remove()">alert('hello')</script>

```

The `data-effect="el.remove()"` attribute causes Datastar to remove the script element after it executes. Without this attribute, duplicate script tags accumulate in the DOM.

The `execute_script` function in `server/sse.py` implements this pattern. Any `</script>` in the JavaScript code is escaped to `<\/script>` to prevent premature tag closure.

## Element Removal

To remove an element from the DOM:

```
event: datastar-patch-elements
data: mode remove
data: selector #element-id

```

The `remove_elements` function in `server/sse.py` implements this. The selector is a CSS selector string (include the `#` for IDs).

## Python SSE Module

`server/sse.py` provides four functions:

| Function | Purpose |
|----------|---------|
| `patch_elements(html, merge_mode="outer")` | Patch HTML into the DOM |
| `patch_signals(signals_dict)` | Update reactive signals |
| `execute_script(js_code)` | Execute JavaScript via self-removing script tag |
| `remove_elements(css_selector)` | Remove an element by CSS selector |

All functions return SSE event strings. The server concatenates multiple events and sends them as one response with `Content-Type: text/event-stream`.

## Signals

Signals are Datastar's reactive state. They are declared in HTML and read/written in expressions.

### Declaring Signals

Key form (one signal per attribute):

```html
<div data-signals:count="0"></div>
<div data-signals:name="'hello'"></div>
```

The value is a JavaScript expression. Strings need inner quotes. Numbers and booleans do not.

**Signals are re-declared every time their element is patched into the DOM.** This means a `data-signals:foo="'bar'"` attribute on a server-rendered element resets `foo` to `'bar'` each time the server sends that element. Do not declare signals on elements that are frequently re-patched if the signal value should persist across patches.

### Reading Signals

Use `$signalName` in any Datastar expression:

```html
<div data-text="$count"></div>
<div data-show="$count > 0"></div>
```

### Two-Way Binding

`data-bind` creates a two-way binding between an input element and a signal:

```html
<select data-bind="chartType">
  <option value="bar">Bar</option>
  <option value="line">Line</option>
</select>
```

When the user changes the select, the signal updates. When the signal changes, the select updates. The signal is initialized from the element's current value if not already declared.

**Use `data-bind="name"` (quoted value form), not `data-bind:name` (key form).** Both forms exist in Datastar, but the quoted value form is what the original working code uses. Mixing forms can cause binding issues.

## Backend Actions

Datastar provides `@get()`, `@post()`, `@put()`, `@patch()`, `@delete()` actions for sending requests to the server:

```html
<button data-on:click="@get('/api/endpoint')">Click</button>
<button data-on:click="@post('/api/endpoint')">Submit</button>
```

### How Signals Are Sent

- `@get` sends all signals as a JSON-encoded `datastar` query parameter in the URL
- `@post`, `@put`, `@patch`, `@delete` send signals as a JSON body

The server must unpack the `datastar` query parameter for GET requests. The `_parse_params` function in `server/app.py` handles this:

```python
if "datastar" in params:
    signals = json.loads(params["datastar"])
    params.update(signals)
```

This flattens all signal values into the params dict so endpoint handlers can read them with `params.get("signalName")`.

### Event Modifiers

Modifiers go after the event name with double underscores:

```html
<input data-on:input__debounce.300ms="@get('/api/search')">
```

## Other Attributes

| Attribute | Purpose |
|-----------|---------|
| `data-on:event="expression"` | Attach event listener |
| `data-show="expression"` | Show/hide element |
| `data-text="expression"` | Set text content |
| `data-class:classname="expression"` | Toggle CSS class |
| `data-init="expression"` | Run on element initialization |
| `data-indicator:name` | Signal that is true during fetch |

## Charts Pattern

The chart system uses ECharts with server-driven configuration. The pattern is:

1. The query result table includes a chart config panel with select elements bound to signals via `data-bind="chartType"`, `data-bind="chartX"`, `data-bind="chartY"`.

2. The Draw button fires `@get('/api/chart?query_id=N')`. Datastar automatically includes all current signal values in the request.

3. The server reads the signal values from the unpacked `datastar` query parameter, builds an ECharts option dict, and responds with two SSE events:
   - `patch_elements` to refresh the chart config panel (preserving selected values through `selected` attributes on options)
   - `execute_script` to run the ECharts initialization/update code

4. The script creates or reinitializes the ECharts instance on the `chart-container` div.

### Why the config panel is re-sent on Draw

The chart config panel is re-sent on every Draw click via `patch_elements`. This refreshes the HTML but does NOT use `data-signals` declarations, so signal values are not reset. The select elements get their state from the `selected` attribute on option elements (set server-side based on the current signal values) and from `data-bind` which preserves the binding.

### Why data-signals must not be on the chart config

If `data-signals:chartType="'bar'"` were on the chart config div, every Draw click would re-patch that div and reset the signal to `bar`, overwriting whatever the user selected. Signal declarations on frequently-patched elements cause reset loops.

## Common Mistakes

### Signal reset on re-patch

**Wrong:**
```html
<div id="panel" data-signals:mode="'default'">
  <select data-bind="mode">...</select>
</div>
```

If the server re-sends this div, `mode` resets to `'default'` every time.

**Right:** Let `data-bind` on the select establish the signal from the element's value. Do not declare the signal on a re-patched parent.

### Using datastar-execute-script

**Wrong:**
```
event: datastar-execute-script
data: script alert('hello')
```

This event type does not exist in Datastar v1.0.5.

**Right:**
```
event: datastar-patch-elements
data: mode append
data: selector body
data: elements <script data-effect="el.remove()">alert('hello')</script>
```

### Merge mode morph

**Wrong:** `patch_elements(html, merge_mode="morph")` — `morph` is not a valid mode in v1.0.5.

**Right:** `patch_elements(html)` — the default mode is `outer`, which replaces the element by ID match.

## File Reference

| File | Role |
|------|------|
| `server/sse.py` | SSE event formatting functions |
| `server/app.py` | HTTP handler, endpoint routing, parameter parsing |
| `server/state.py` | Server session state, query result cache |
| `server/views/layout.py` | Main page HTML template with Datastar script tag |
| `server/views/components.py` | Result tables, flash messages, breadcrumbs |
| `server/views/data_browser.py` | Mount list, tree view, inline edit |
| `server/views/charts.py` | ECharts option builders, chart config panel |
| `server/views/query.py` | Query builder UI |
| `server/views/experiments.py` | Experiment list and detail views |
