# server/app.py
# HTTP server with SSE endpoints for the Datastar-driven UI.
# Uses http.server from the standard library.

import json
import sys
import os
import io
import math

try:
    from http.server import HTTPServer, BaseHTTPRequestHandler
    from urllib.parse import urlparse, parse_qs
except ImportError:
    from BaseHTTPServer import HTTPServer, BaseHTTPRequestHandler
    from urlparse import urlparse, parse_qs

from prologify.server.state import ServerState, init_server_state
from prologify.server import sse
from prologify.server.views.layout import render_page
from prologify.server.views.components import render_result_table, render_flash, render_error, render_breadcrumb, esc
from prologify.server.views.data_browser import render_mount_list, render_tree_children, render_leaf_detail, render_edit_form, render_data_search_results
from prologify.core.types import PathNotFound
from prologify.display import format_value


_state = None
_use_cdn = True
_debug = False
_startup_plf = None


def _get_state():
    global _state
    if _state is None:
        _state = init_server_state(startup_plf=_startup_plf)
    return _state


def _parse_params(handler):
    """Parse query string and POST body into a single dict.
    Datastar @get sends signals as a 'datastar' query param containing JSON.
    Datastar @post sends signals as JSON body."""
    parsed = urlparse(handler.path)
    params = {}
    for k, v in parse_qs(parsed.query).items():
        params[k] = v[0] if len(v) == 1 else v

    # Datastar @get: unpack the 'datastar' query param containing signals JSON
    if "datastar" in params:
        try:
            signals = json.loads(params["datastar"])
            if isinstance(signals, dict):
                params.update(signals)
        except (ValueError, TypeError):
            pass

    if handler.command == "POST":
        length = int(handler.headers.get("Content-Length", 0))
        if length > 0:
            raw = handler.rfile.read(length)
            content_type = handler.headers.get("Content-Type", "")
            if "json" in content_type:
                try:
                    body = json.loads(raw.decode("utf-8"))
                    params.update(body)
                except (ValueError, UnicodeDecodeError):
                    pass
            elif "form" in content_type:
                for k, v in parse_qs(raw.decode("utf-8")).items():
                    params[k] = v[0] if len(v) == 1 else v
            else:
                # Datastar sends signals as JSON in body
                try:
                    body = json.loads(raw.decode("utf-8"))
                    params.update(body)
                except (ValueError, UnicodeDecodeError):
                    pass
    return params


def _parse_vdr_input(text):
    """Parse a VDR value from text input. Handles (V, D) and (V, D, R) formats."""
    text = text.strip()
    if text.startswith("(") and text.endswith(")"):
        inner = text[1:-1]
        parts = [p.strip() for p in inner.split(",")]
        if len(parts) >= 2:
            try:
                v = int(parts[0])
                d = int(parts[1])
                r = int(parts[2]) if len(parts) >= 3 else 0
                return {"v": v, "d": d, "r": r}
            except ValueError:
                pass
    # Try as plain number
    try:
        int_val = int(text)
        return int_val
    except ValueError:
        pass
    try:
        float_val = float(text)
        return float_val
    except ValueError:
        pass
    # Return as string
    return text


def _term_to_json(term):
    """Convert a Term to a JSON-serializable value."""
    from prologify.core.enums import TermType
    if term.term_type == TermType.Atom:
        return term.atom_str
    if term.term_type == TermType.Number:
        iv = int(term.number_value)
        if float(iv) == term.number_value:
            return iv
        return term.number_value
    if term.term_type == TermType.Variable:
        return None
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return {
            "v": term.vdr_value.v,
            "d": term.vdr_value.d,
            "r": 0,
            "float": term.vdr_value.to_float(),
        }
    if term.term_type == TermType.List:
        return [_term_to_json(i) for i in term.list_items]
    return str(term.to_text())


def _query_result_to_json(qr):
    """Convert a QueryResult to a JSON-serializable dict."""
    rows_out = []
    for row in qr.rows:
        row_dict = {}
        for ci in range(len(qr.columns)):
            if ci < len(row.cols):
                row_dict[qr.columns[ci]] = _term_to_json(row.cols[ci])
            else:
                row_dict[qr.columns[ci]] = None
        rows_out.append(row_dict)
    return {
        "columns": list(qr.columns),
        "rows": rows_out,
        "row_count": len(qr.rows),
    }


def reset_server_state():
    """Reset the server state. Used by tests for isolation."""
    global _state, _startup_plf
    _state = None
    _startup_plf = None


class PrologifyHandler(BaseHTTPRequestHandler):
    """HTTP handler with SSE endpoints for the Datastar UI."""

    def log_message(self, fmt, *args):
        if _debug:
            sys.stderr.write("%s - %s\n" % (self.client_address[0], fmt % args))

    def _send_sse(self, *events):
        """Send one or more SSE events."""
        body = "".join(events).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, code, html):
        body = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, data, filename, content_type):
        """Send a file download."""
        body = data.encode("utf-8") if isinstance(data, str) else data
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", "attachment; filename=%s" % filename)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._handle_request()

    def do_POST(self):
        self._handle_request()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _handle_request(self):
        state = _get_state()
        parsed = urlparse(self.path)
        path = parsed.path
        params = _parse_params(self)

        # Serve main page
        if path == "/" or path == "/index.html":
            self._send_html(200, render_page(use_cdn=_use_cdn))
            return

        # Debug endpoint
        if path == "/api/debug":
            body = json.dumps({"ok": True, "mounts": sorted(state.repl.registry.mounts.keys())}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        # SSE endpoints
        if path == "/api/mounts":
            return self._api_mounts(state, params)
        if path == "/api/list":
            return self._api_list(state, params)
        if path == "/api/inspect":
            return self._api_inspect(state, params)
        if path == "/api/set":
            return self._api_set(state, params)
        if path == "/api/edit-form":
            return self._api_edit_form(state, params)
        if path == "/api/mount":
            return self._api_mount(state, params)
        if path == "/api/unmount":
            return self._api_unmount(state, params)
        if path == "/api/query":
            return self._api_query(state, params)
        if path == "/api/query/sort":
            return self._api_query_sort(state, params)
        if path == "/api/query/page":
            return self._api_query_page(state, params)
        if path == "/api/export":
            return self._api_export(state, params)
        if path == "/api/data-search":
            return self._api_data_search(state, params)
        if path == "/api/nav":
            return self._api_nav(state, params)
        if path == "/api/chart":
            return self._api_chart(state, params)
        if path == "/api/explain":
            return self._api_explain(state, params)
        if path == "/api/builder/children":
            return self._api_builder_children(state, params)
        if path == "/api/builder/add-goal":
            return self._api_builder_add_goal(state, params)
        if path == "/api/builder/remove-goal":
            return self._api_builder_remove_goal(state, params)
        if path == "/api/builder/run":
            return self._api_builder_run(state, params)
        if path == "/api/builder/to-plf":
            return self._api_builder_to_plf(state, params)
        if path == "/api/experiment/list":
            return self._api_experiment_list(state, params)
        if path == "/api/experiment/detail":
            return self._api_experiment_detail(state, params)
        if path == "/api/experiment/create-form":
            return self._api_experiment_create_form(state, params)
        if path == "/api/experiment/create":
            return self._api_experiment_create(state, params)
        if path == "/api/experiment/run":
            return self._api_experiment_run(state, params)
        if path == "/api/experiment/mount":
            return self._api_experiment_mount(state, params)
        if path == "/api/functions":
            return self._api_functions(state, params)
        if path == "/api/function/detail":
            return self._api_function_detail(state, params)
        if path == "/api/function/try":
            return self._api_function_try(state, params)
        if path == "/api/help":
            return self._api_help(state, params)
        if path == "/api/help/search":
            return self._api_help_search(state, params)
        if path == "/api/help/category":
            return self._api_help_category(state, params)
        if path == "/api/clear-flash":
            return self._send_sse(sse.remove_elements("#flash"))
        if path == "/api/toggle-mount":
            return self._api_toggle_mount(state, params)
        if path == "/api/discover-mounts":
            return self._api_discover_mounts(state, params)

        # Static files
        if path.startswith("/static/"):
            return self._serve_static(path[8:])

        self._send_sse(sse.patch_elements(render_error("Unknown endpoint: %s" % path)))

    # --- API handlers ---

    def _api_mounts(self, state, params):
        available = state.discover_available_mounts()
        html = render_mount_list(state.repl.registry.mounts, available)
        self._send_sse(sse.patch_elements(html))

    def _api_list(self, state, params):
        path = params.get("path", "")
        if not path:
            # List mount names
            children = sorted(state.repl.registry.mounts.keys())
            html = render_tree_children("", children, state.repl.registry)
        else:
            children = state.repl.registry.list_children(path)
            html = render_tree_children(path, children, state.repl.registry)
        self._send_sse(sse.patch_elements(html))

    def _api_inspect(self, state, params):
        path = params.get("path", "")
        if not path:
            self._send_sse(sse.patch_elements(render_error("Missing path parameter.")))
            return
        value = state.repl.registry.resolve(path)
        if isinstance(value, PathNotFound):
            self._send_sse(sse.patch_elements(render_error("Path not found: %s (failed at: %s)" % (path, value.failed_segment))))
        else:
            html = render_leaf_detail(path, value)
            self._send_sse(sse.patch_elements(html))

    def _api_set(self, state, params):
        path = params.get("path", "")
        value_text = params.get("value", params.get("editValue", ""))
        if not path:
            self._send_sse(sse.patch_elements(render_error("Missing path.")))
            return
        value = _parse_vdr_input(str(value_text))
        ok = state.repl.registry.set_value(path, value)
        if ok:
            # Re-render the value
            new_value = state.repl.registry.resolve(path)
            events = sse.patch_elements(render_flash("Set %s" % path))
            events += sse.patch_elements(render_leaf_detail(path, new_value))
            self._send_sse(events)
        else:
            self._send_sse(sse.patch_elements(render_error("Failed to set %s" % path)))

    def _api_edit_form(self, state, params):
        path = params.get("path", "")
        if not path:
            self._send_sse(sse.patch_elements(render_error("Missing path.")))
            return
        value = state.repl.registry.resolve(path)
        if isinstance(value, PathNotFound):
            value = None
        html = render_edit_form(path, value)
        self._send_sse(sse.patch_elements(html))

    def _api_mount(self, state, params):
        name = params.get("name", params.get("mountName", ""))
        path = params.get("path", params.get("mountPath", ""))
        if not name or not path:
            self._send_sse(sse.patch_elements(render_error("Name and path are required.")))
            return

        from prologify.mount.path_fallback import resolve_mount_path
        resolved, tried = resolve_mount_path(path)
        if resolved is not None:
            path = resolved

        if os.path.isdir(path):
            from prologify.mount.json_dir_mount import JsonDirMount
            mount = JsonDirMount(name, path)
            state.repl.registry.register(mount)
        elif os.path.isfile(path):
            from prologify.mount.json_file_mount import JsonFileMount
            mount = JsonFileMount(name, path)
            if not mount.load():
                self._send_sse(sse.patch_elements(render_error("Failed to load %s" % path)))
                return
            state.repl.registry.register(mount)
        else:
            msg = "Path not found: %s" % path
            if tried:
                msg += " (tried: %s)" % ", ".join(tried)
            self._send_sse(sse.patch_elements(render_error(msg)))
            return

        events = sse.patch_elements(render_flash("Mounted '%s'" % name))
        events += sse.patch_elements(render_mount_list(state.repl.registry.mounts, state.discover_available_mounts()))
        self._send_sse(events)

    def _api_unmount(self, state, params):
        name = params.get("name", "")
        if not name:
            self._send_sse(sse.patch_elements(render_error("Missing mount name.")))
            return
        if state.repl.registry.unregister(name):
            events = sse.patch_elements(render_flash("Unmounted '%s'" % name))
            events += sse.patch_elements(render_mount_list(state.repl.registry.mounts, state.discover_available_mounts()))
            self._send_sse(events)
        else:
            self._send_sse(sse.patch_elements(render_error("Mount '%s' not found." % name)))

    def _api_toggle_mount(self, state, params):
        name = params.get("name", "")
        path = params.get("path", "")
        if not name:
            self._send_sse(sse.patch_elements(render_error("Missing mount name.")))
            return
        if name in state.repl.registry.mounts:
            state.repl.registry.unregister(name)
        else:
            if not path:
                self._send_sse(sse.patch_elements(render_error("Missing path for mount '%s'." % name)))
                return
            if not os.path.isdir(path):
                self._send_sse(sse.patch_elements(render_error("Not a directory: %s" % path)))
                return
            from prologify.mount.json_dir_mount import JsonDirMount
            mount = JsonDirMount(name, path)
            state.repl.registry.register(mount)
        events = sse.patch_elements(render_mount_list(state.repl.registry.mounts, state.discover_available_mounts()))
        self._send_sse(events)

    def _api_discover_mounts(self, state, params):
        available = state.discover_available_mounts()
        events = sse.patch_elements(render_mount_list(state.repl.registry.mounts, available))
        self._send_sse(events)

    def _api_query(self, state, params):
        plf_text = params.get("plf", params.get("plfInput", params.get("query", "")))
        if not plf_text:
            self._send_sse(sse.patch_elements(render_error("No query text provided.")))
            return

        # Check if this is a directive (starts with :)
        stripped = plf_text.strip()
        if stripped.startswith(":"):
            return self._api_directive(state, stripped)

        # Check if this is an explain command
        if stripped.startswith("explain ") or stripped.startswith("explain\t"):
            explain_text = stripped[8:].strip()
            if explain_text:
                from prologify.plf.explain import explain
                output = explain(explain_text, state.repl.registry)
                from prologify.server.views.query import render_explain_output
                self._send_sse(sse.patch_elements(render_explain_output(output)))
                return

        # Execute as PLF
        from prologify.core.types import QueryResult
        from prologify.engine.silog_analysis import ColumnMap, analyze_statement
        from prologify.engine.silog_engine import EvalState, eval_statement
        from prologify.plf.parser import parse_text as plf_parse

        result = plf_parse(plf_text)
        if len(result.errors) > 0:
            msgs = ["L%d:%d: %s" % (e.line, e.col, e.message) for e in result.errors]
            self._send_sse(sse.patch_elements(render_error("Parse error: " + "; ".join(msgs))))
            return

        # Register headed rules
        for rule in result.rules:
            state.repl.rule_count += 1
            state.repl.headed_rules.append((rule, "web.rule.%d" % state.repl.rule_count))
            state.repl.saturated = False

        # Saturate
        if not state.repl.saturated and len(state.repl.headed_rules) > 0:
            from prologify.engine.silog_saturation import run_saturation
            state.repl.relations = run_saturation(
                state.repl.registry, state.repl.headed_rules, state.repl.relations
            )
            state.repl.saturated = True

        # Execute queries
        all_events = ""
        for query_rule in result.queries:
            columns = ColumnMap()
            templates = []
            stmt = analyze_statement(columns, query_rule, "web_query", state.repl.registry, 0, templates)

            es = EvalState()
            es.columns = columns
            es.statement = stmt
            es.registry = state.repl.registry
            es.relations = state.repl.relations
            es.templates = templates

            if len(state.repl.imports) > 0:
                from prologify.plf.importer import FunctionRegistry
                fn_reg = FunctionRegistry()
                fn_reg.register_all(list(state.repl.imports.values()))
                es.fn_registry = fn_reg

            rows = eval_statement(es)

            qr = QueryResult()
            qr.columns = list(columns.names)
            qr.rows = rows
            state.repl.last_result = qr

            query_id = state.store_result(qr)
            html = render_result_table(qr, query_id)
            all_events += sse.patch_elements(html)

        if len(result.queries) == 0 and len(result.rules) > 0:
            all_events += sse.patch_elements(render_flash("Registered %d rule(s)." % len(result.rules)))

        if not all_events:
            all_events = sse.patch_elements('<div id="result-panel"><div class="text-gray-500 text-sm">No results.</div></div>')

        self._send_sse(all_events)

    def _api_directive(self, state, text):
        """Execute a PLF directive from the input bar."""
        old_stdout = sys.stdout
        sys.stdout = capture = io.StringIO()
        try:
            from prologify.plf.repl import _execute_source
            _execute_source(state.repl, text, "web")
            output = capture.getvalue()
        except Exception as e:
            output = "Error: %s" % e
        finally:
            sys.stdout = old_stdout

        events = ""
        if output.strip():
            events += sse.patch_elements('<div id="result-panel"><pre class="text-sm text-gray-300 whitespace-pre-wrap">%s</pre></div>' % esc(output))
        events += sse.patch_elements(render_mount_list(state.repl.registry.mounts, state.discover_available_mounts()))
        self._send_sse(events)

    def _api_query_sort(self, state, params):
        query_id = int(params.get("query_id", 0))
        col = params.get("col", "")
        direction = params.get("dir", "asc")
        ascending = direction != "desc"

        if not state.sort_result(query_id, col, ascending):
            self._send_sse(sse.patch_elements(render_error("Result not found (expired).")))
            return

        qr = state.get_result(query_id)
        html = render_result_table(qr, query_id, sort_col=col, sort_dir=direction)
        self._send_sse(sse.patch_elements(html))

    def _api_query_page(self, state, params):
        query_id = int(params.get("query_id", 0))
        page = int(params.get("page", 0))
        page_size = int(params.get("size", 20))

        qr = state.get_result(query_id)
        if qr is None:
            self._send_sse(sse.patch_elements(render_error("Result not found (expired).")))
            return

        html = render_result_table(qr, query_id, page=page, page_size=page_size)
        self._send_sse(sse.patch_elements(html))

    def _api_export(self, state, params):
        query_id = int(params.get("query_id", 0))
        fmt = params.get("format", "csv")

        qr = state.get_result(query_id)
        if qr is None:
            self._send_sse(sse.patch_elements(render_error("Result not found (expired).")))
            return

        if fmt == "csv":
            return self._export_csv(qr)
        elif fmt == "json":
            return self._export_json(qr)

    def _export_csv(self, qr):
        lines = []
        lines.append(",".join(qr.columns))
        for row in qr.rows:
            cells = []
            for ci in range(len(qr.columns)):
                if ci < len(row.cols):
                    cells.append(_term_to_csv(row.cols[ci]))
                else:
                    cells.append("")
            lines.append(",".join(cells))
        self._send_file("\n".join(lines), "results.csv", "text/csv")

    def _export_json(self, qr):
        data = _query_result_to_json(qr)
        self._send_file(json.dumps(data, indent=2), "results.json", "application/json")

    def _api_data_search(self, state, params):
        query = params.get("q", "")
        if not query:
            self._send_sse(sse.patch_elements(render_data_search_results("", [])))
            return

        results = []
        query_lower = query.lower()
        for mount_name in sorted(state.repl.registry.mounts.keys()):
            children = state.repl.registry.list_children(mount_name)
            for child in children:
                if query_lower in child.lower():
                    path = "%s.%s" % (mount_name, child)
                    value = state.repl.registry.resolve(path)
                    if not isinstance(value, PathNotFound):
                        results.append((path, value))
                # Search one level deeper
                child_path = "%s.%s" % (mount_name, child)
                sub_children = state.repl.registry.list_children(child_path)
                for sub in sub_children:
                    if query_lower in sub.lower():
                        sub_path = "%s.%s" % (child_path, sub)
                        value = state.repl.registry.resolve(sub_path)
                        if not isinstance(value, PathNotFound):
                            results.append((sub_path, value))
            if len(results) >= 50:
                break

        html = render_data_search_results(query, results[:50])
        self._send_sse(sse.patch_elements(html))

    def _api_chart(self, state, params):
        query_id = int(params.get("query_id", 0))
        chart_type = params.get("chartType", "bar")
        x_col = params.get("chartX", "")
        y_col = params.get("chartY", "")

        qr = state.get_result(query_id)
        if qr is None:
            self._send_sse(sse.patch_elements(render_error("Result expired.")))
            return

        if not x_col and len(qr.columns) > 0:
            x_col = qr.columns[0]
        if not y_col and len(qr.columns) > 1:
            y_col = qr.columns[1]

        from prologify.server.views.charts import extract_chart_data, build_echarts_bar, build_echarts_line, build_echarts_scatter, build_echarts_pie, render_chart_script, render_chart_config

        labels, values, x_values, y_values = extract_chart_data(qr, x_col, y_col)
        title = "%s vs %s" % (y_col, x_col)

        if chart_type == "bar":
            option = build_echarts_bar(labels, values, title)
        elif chart_type == "line":
            option = build_echarts_line(labels, values, title)
        elif chart_type == "scatter":
            option = build_echarts_scatter(x_values, y_values, title, x_col, y_col)
        elif chart_type == "pie":
            option = build_echarts_pie(labels, values, title)
        else:
            option = build_echarts_bar(labels, values, title)

        events = sse.patch_elements(render_chart_config(qr.columns, query_id))
        events += sse.execute_script(render_chart_script(option))
        self._send_sse(events)

    def _api_explain(self, state, params):
        plf_text = params.get("queryText", params.get("plfInput", ""))
        if not plf_text:
            self._send_sse(sse.patch_elements(render_error("No query text.")))
            return
        from prologify.plf.explain import explain
        output = explain(plf_text, state.repl.registry)
        from prologify.server.views.query import render_explain_output
        self._send_sse(sse.patch_elements(render_explain_output(output)))

    def _api_builder_children(self, state, params):
        path = params.get("path", "")
        target = params.get("target", "builder-collection")
        children = state.repl.registry.list_children(path) if path else []
        from prologify.server.views.query import render_builder_children
        html = render_builder_children(target, children)
        self._send_sse(sse.patch_elements(html))

    def _api_builder_add_goal(self, state, params):
        mount = params.get("builderMount", "")
        collection = params.get("builderCollection", "")
        var = params.get("builderVar", "X")
        field = params.get("builderField", "")
        leaf_var = params.get("builderLeafVar", "")
        op = params.get("builderOp", "")
        op_right = params.get("builderOpRight", "")

        # Build goal text
        if mount and collection and field:
            goal = "%s.%s.%s.%s" % (mount, collection, var, field)
            if leaf_var:
                goal += "(%s)" % leaf_var
        elif mount and collection:
            goal = "%s.%s.%s" % (mount, collection, var)
            if leaf_var:
                goal += "(%s)" % leaf_var
        else:
            self._send_sse(sse.patch_elements(render_error("Fill in mount, collection, and field.")))
            return

        if not hasattr(state, "_builder_goals"):
            state._builder_goals = []
        state._builder_goals.append(goal)

        if op and op_right and leaf_var:
            filter_goal = "%s %s %s" % (leaf_var, op, op_right)
            state._builder_goals.append(filter_goal)

        from prologify.server.views.query import render_builder_goal_list
        self._send_sse(sse.patch_elements(render_builder_goal_list(state._builder_goals)))

    def _api_builder_remove_goal(self, state, params):
        index = int(params.get("index", -1))
        if hasattr(state, "_builder_goals") and 0 <= index < len(state._builder_goals):
            state._builder_goals.pop(index)
        goals = getattr(state, "_builder_goals", [])
        from prologify.server.views.query import render_builder_goal_list
        self._send_sse(sse.patch_elements(render_builder_goal_list(goals)))

    def _api_builder_run(self, state, params):
        goals = getattr(state, "_builder_goals", [])
        if len(goals) == 0:
            self._send_sse(sse.patch_elements(render_error("No goals to run.")))
            return
        plf = "?- %s." % ", ".join(goals)
        params["plfInput"] = plf
        return self._api_query(state, params)

    def _api_builder_to_plf(self, state, params):
        goals = getattr(state, "_builder_goals", [])
        plf = "?- %s." % ", ".join(goals) if goals else ""
        self._send_sse(sse.patch_signals({"queryText": plf, "plfInput": plf}))

    def _api_experiment_list(self, state, params):
        from prologify.server.views.experiments import render_experiment_list
        em = state.get_experiment_mount()
        self._send_sse(sse.patch_elements(render_experiment_list(em)))

    def _api_experiment_detail(self, state, params):
        name = params.get("name", "")
        em = state.get_experiment_mount()
        if em is None:
            self._send_sse(sse.patch_elements(render_error("No experiment mount.")))
            return
        input_data = em._load_input(name)
        output_data = em._load_output(name)
        status = em._experiment_status(name)
        from prologify.server.views.experiments import render_experiment_detail
        self._send_sse(sse.patch_elements(render_experiment_detail(name, input_data, output_data, status)))

    def _api_experiment_create_form(self, state, params):
        from prologify.server.views.experiments import render_create_form
        self._send_sse(sse.patch_elements(render_create_form()))

    def _api_experiment_create(self, state, params):
        name = params.get("expName", "")
        if not name:
            self._send_sse(sse.patch_elements(render_error("Name is required.")))
            return
        em = state.get_experiment_mount()
        if em is None:
            self._send_sse(sse.patch_elements(render_error("No experiment mount.")))
            return
        exp_dir = em.create_experiment(name)
        if exp_dir is None:
            self._send_sse(sse.patch_elements(render_error("Failed to create experiment.")))
            return
        # Update description if provided
        desc = params.get("expDesc", "")
        if desc:
            em.set_value([name, "input", "metadata"], None)
            # Write description directly
            input_data = em._load_input(name)
            if input_data:
                input_data["metadata"]["description"] = desc
                import json
                input_path = os.path.join(exp_dir, "input.json")
                with open(input_path, "w") as f:
                    json.dump(input_data, f, indent=2)
                em.invalidate(name)

        events = sse.patch_elements(render_flash("Created experiment: %s" % name))
        from prologify.server.views.experiments import render_experiment_list
        events += sse.patch_elements(render_experiment_list(em))
        self._send_sse(events)

    def _api_experiment_run(self, state, params):
        name = params.get("name", "")
        em = state.get_experiment_mount()
        if em is None:
            self._send_sse(sse.patch_elements(render_error("No experiment mount.")))
            return
        from prologify.experiment.runner import run_experiment
        r = run_experiment(name, em.root_dirs, em)
        if r.success:
            report = "\n".join(r.report_lines)
            events = sse.patch_elements(render_flash("Ran %s (%d ms)" % (name, r.duration_ms)))
            events += sse.patch_elements('<div id="result-panel"><pre class="text-sm text-gray-300 whitespace-pre-wrap font-mono">%s</pre></div>' % esc(report))
            # Refresh experiment list
            from prologify.server.views.experiments import render_experiment_list
            events += sse.patch_elements(render_experiment_list(em))
            self._send_sse(events)
        else:
            self._send_sse(sse.patch_elements(render_error("Run failed: %s" % r.error)))

    def _api_experiment_mount(self, state, params):
        path = params.get("expMountPath", params.get("path", "experiments"))
        from prologify.mount.path_fallback import resolve_mount_path
        resolved, tried = resolve_mount_path(path)
        if resolved is not None:
            path = resolved
        if not os.path.isdir(path):
            msg = "Not a directory: %s" % path
            if tried:
                msg += " (tried: %s)" % ", ".join(tried)
            self._send_sse(sse.patch_elements(render_error(msg)))
            return
        from prologify.mount.experiment_mount import ExperimentMount
        em = state.get_experiment_mount()
        if em is not None:
            if path not in em.root_dirs:
                em.root_dirs.insert(0, path)
        else:
            em = ExperimentMount("experiment", [path])
            em._parent_registry = state.repl.registry
            state.repl.registry.register(em)
        events = sse.patch_elements(render_flash("Experiments mounted: %s" % path))
        events += sse.patch_elements(render_mount_list(state.repl.registry.mounts, state.discover_available_mounts()))
        from prologify.server.views.experiments import render_experiment_list
        events += sse.patch_elements(render_experiment_list(em))
        self._send_sse(events)

    def _api_functions(self, state, params):
        q = params.get("q", "")
        if q:
            # Filter
            filtered = {}
            q_lower = q.lower()
            for name, entry in state.repl.imports.items():
                if q_lower in name.lower():
                    filtered[name] = entry
            # Render filtered
            parts = ['<div id="main-content">']
            parts.append('<div class="text-teal-400 text-sm font-bold mb-3">Functions matching "%s"</div>' % esc(q))
            for name in sorted(filtered.keys()):
                entry = filtered[name]
                args_in = entry.get("args_in", [])
                arg_names = ", ".join(a.get("name", "?") for a in args_in)
                parts.append('<div class="py-1 px-2 hover:bg-gray-800 rounded cursor-pointer text-sm" data-on:click="@get(\'/api/function/detail?name=%s\')">' % name)
                parts.append('<span class="text-teal-300 font-mono">%s(%s)</span>' % (esc(name), esc(arg_names)))
                parts.append('</div>')
            if len(filtered) == 0:
                parts.append('<div class="text-gray-500 text-sm">No matches.</div>')
            parts.append('</div>')
            self._send_sse(sse.patch_elements("\n".join(parts)))
        else:
            html = self._render_functions_view(state)
            self._send_sse(sse.patch_elements(html))

    def _api_function_detail(self, state, params):
        name = params.get("name", "")
        from prologify.plf.help_system import lookup, format_entry, auto_generate_from_registration
        entry = lookup(name)
        if entry is None and name in state.repl.imports:
            entry = auto_generate_from_registration(state.repl.imports[name])
        if entry is None:
            self._send_sse(sse.patch_elements(render_error("Function '%s' not found." % name)))
            return
        formatted = format_entry(entry)
        html = '<div id="detail-panel"><pre class="text-sm text-gray-300 whitespace-pre-wrap font-mono">%s</pre></div>' % esc(formatted)

        # Try-it form
        reg = state.repl.imports.get(name, {})
        args_in = reg.get("args_in", [])
        if len(args_in) > 0:
            html += '<div class="mt-2 border border-gray-700 rounded p-3">'
            html += '<div class="text-xs text-gray-400 mb-2">Try: %s</div>' % esc(name)
            html += '<div class="flex gap-2 items-center flex-wrap">'
            for a in args_in:
                aname = a.get("name", "?")
                default = a.get("default", "")
                html += '<label class="text-xs text-gray-500">%s:</label>' % esc(aname)
                html += '<input class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 w-20" data-bind="tryArg_%s" value="%s" />' % (esc(aname), esc(str(default)))
            html += '<button class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600" data-on:click="@post(\'/api/function/try?name=%s\')">Execute ▶</button>' % name
            html += '</div>'
            html += '<div id="try-result" class="mt-2"></div>'
            html += '</div>'

        self._send_sse(sse.patch_elements(html))

    def _api_function_try(self, state, params):
        name = params.get("name", "")
        reg = state.repl.imports.get(name, None)
        if reg is None:
            self._send_sse(sse.patch_elements('<div id="try-result" class="text-red-400 text-xs">Function not found.</div>'))
            return

        args_in = reg.get("args_in", [])
        plf_args = []
        for a in args_in:
            aname = a.get("name", "?")
            val = params.get("tryArg_%s" % aname, params.get(aname, ""))
            if not val:
                default = a.get("default", None)
                if default is not None:
                    val = str(default)
                else:
                    self._send_sse(sse.patch_elements('<div id="try-result" class="text-red-400 text-xs">Missing argument: %s</div>' % esc(aname)))
                    return
            plf_args.append(val)

        plf = "?- R = %s(%s)." % (name, ", ".join(plf_args))
        params["plfInput"] = plf
        return self._api_query(state, params)

    def _api_help(self, state, params):
        name = params.get("name", "")
        from prologify.plf.help_system import lookup, format_entry
        entry = lookup(name)
        if entry is None:
            self._send_sse(sse.patch_elements(render_error("No help for '%s'." % name)))
            return
        formatted = format_entry(entry)
        self._send_sse(sse.patch_elements('<div id="detail-panel"><pre class="text-sm text-gray-300 whitespace-pre-wrap font-mono">%s</pre></div>' % esc(formatted)))

    def _api_help_search(self, state, params):
        q = params.get("q", "")
        html = self._render_help_view(state, q)
        self._send_sse(sse.patch_elements(html))

    def _api_help_category(self, state, params):
        cat_name = params.get("name", "")
        from prologify.plf.help_system import list_category, format_entry, lookup
        cats = list_category(cat_name)
        parts = ['<div id="main-content">']
        parts.append('<div class="flex items-center gap-3 mb-3">')
        parts.append('<button class="text-xs text-gray-400 hover:text-teal-400" data-on:click="@get(\'/api/nav?section=help\')">← back</button>')
        parts.append('<span class="text-teal-400 font-bold">%s</span>' % esc(cat_name))
        parts.append('</div>')
        for title, names in cats:
            parts.append('<div class="mb-2">')
            parts.append('<div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-1">%s</div>' % esc(title))
            for n in names:
                parts.append('<div class="py-1 px-2 hover:bg-gray-800 rounded cursor-pointer text-sm" data-on:click="@get(\'/api/help?name=%s\')">' % n)
                parts.append('<span class="text-teal-300">%s</span>' % esc(n))
                parts.append('</div>')
            parts.append('</div>')
        if len(cats) == 0:
            parts.append('<div class="text-gray-500 text-sm">No entries in this category.</div>')
        parts.append('</div>')
        self._send_sse(sse.patch_elements("\n".join(parts)))

    def _api_nav(self, state, params):
        section = params.get("section", "data")
        if section == "data":
            children = sorted(state.repl.registry.mounts.keys())
            html = render_tree_children("", children, state.repl.registry)
            self._send_sse(sse.patch_elements(html))
        elif section == "query":
            from prologify.server.views.query import render_query_view
            html = render_query_view(state.repl.registry.mounts)
            self._send_sse(sse.patch_elements(html))
        elif section == "experiments":
            from prologify.server.views.experiments import render_experiment_list
            em = state.get_experiment_mount()
            html = render_experiment_list(em)
            self._send_sse(sse.patch_elements(html))
        elif section == "functions":
            html = self._render_functions_view(state)
            self._send_sse(sse.patch_elements(html))
        elif section == "help":
            html = self._render_help_view(state, "")
            self._send_sse(sse.patch_elements(html))
        else:
            self._send_sse(sse.patch_elements('<div id="main-content"><div class="text-gray-500">Unknown section.</div></div>'))

    def _render_functions_view(self, state):
        """Render the function registry view."""
        parts = ['<div id="main-content">']
        parts.append('<div class="text-teal-400 text-sm font-bold mb-3">Functions</div>')
        parts.append('<input class="w-full bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 mb-3" placeholder="Search functions..." data-on:input__debounce_300ms="@get(\'/api/functions?q=\' + this.value)" />')

        # Group by category
        categories = {}
        for plf_name, entry in sorted(state.repl.imports.items()):
            cat = entry.get("category", "other")
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(entry)

        for cat in sorted(categories.keys()):
            entries = categories[cat]
            parts.append('<div class="mb-3">')
            parts.append('<div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-1">%s (%d)</div>' % (esc(cat), len(entries)))
            for entry in entries:
                plf_name = entry.get("plf_name", "")
                args_in = entry.get("args_in", [])
                args_out = entry.get("args_out", [])
                arg_names = ", ".join(a.get("name", "?") for a in args_in)
                out_type = args_out[0].get("type", "") if len(args_out) > 0 else ""
                sig = "%s(%s)" % (plf_name, arg_names)
                if out_type:
                    sig += " → %s" % out_type
                parts.append('<div class="py-1 px-2 hover:bg-gray-800 rounded cursor-pointer text-sm" data-on:click="@get(\'/api/function/detail?name=%s\')">' % plf_name)
                parts.append('<span class="text-teal-300 font-mono">%s</span>' % esc(sig))
                parts.append('</div>')
            parts.append('</div>')

        if len(categories) == 0:
            parts.append('<div class="text-gray-500 text-sm">No functions registered.</div>')

        parts.append('</div>')
        return "\n".join(parts)

    def _render_help_view(self, state, query):
        """Render the help viewer."""
        from prologify.plf.help_system import list_top, lookup, search as help_search, format_entry

        parts = ['<div id="main-content">']
        parts.append('<div class="text-teal-400 text-sm font-bold mb-3">Help</div>')
        parts.append('<input class="w-full bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 mb-3" placeholder="Search help..." data-on:input__debounce_300ms="@get(\'/api/help/search?q=\' + this.value)" />')

        if query:
            matches = help_search(query)
            if len(matches) == 0:
                parts.append('<div class="text-gray-500 text-sm">No results for "%s".</div>' % esc(query))
            else:
                for name, title, cat in matches:
                    parts.append('<div class="py-1 px-2 hover:bg-gray-800 rounded cursor-pointer text-sm" data-on:click="@get(\'/api/help?name=%s\')">' % name)
                    parts.append('<span class="text-teal-300">%s</span> <span class="text-gray-500">— %s</span>' % (esc(name), esc(title)))
                    if cat:
                        parts.append(' <span class="text-gray-600 text-xs">(%s)</span>' % esc(cat))
                    parts.append('</div>')
        else:
            tops = list_top()
            for cat_name, cat_title in tops:
                parts.append('<div class="py-1 px-2 hover:bg-gray-800 rounded cursor-pointer text-sm" data-on:click="@get(\'/api/help/category?name=%s\')">' % cat_name)
                parts.append('<span class="text-teal-300">%s</span> <span class="text-gray-500">— %s</span>' % (esc(cat_name), esc(cat_title)))
                parts.append('</div>')

        parts.append('</div>')
        return "\n".join(parts)
    
    def _serve_static(self, filename):
        """Serve a static file from prologify/server/static/."""
        static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
        file_path = os.path.join(static_dir, filename)
        if not os.path.isfile(file_path):
            self.send_response(404)
            self.end_headers()
            return
        ext = os.path.splitext(filename)[1]
        ct = {".js": "application/javascript", ".css": "text/css", ".html": "text/html"}.get(ext, "application/octet-stream")
        try:
            with open(file_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            self.wfile.write(data)
        except IOError:
            self.send_response(500)
            self.end_headers()


def _term_to_csv(term):
    """Convert a Term to a CSV cell string."""
    from prologify.core.enums import TermType
    if term.term_type == TermType.Atom:
        s = term.atom_str
        if "," in s or '"' in s:
            return '"%s"' % s.replace('"', '""')
        return s
    if term.term_type == TermType.Number:
        iv = int(term.number_value)
        if float(iv) == term.number_value:
            return str(iv)
        return str(term.number_value)
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return str(term.vdr_value.to_float())
    if term.term_type == TermType.Variable:
        return ""
    return str(term.to_text())


def run_server(port=8080, host="", use_cdn=True, debug=False, startup_plf=None):
    """Start the prologify HTTP server."""
    global _use_cdn, _debug, _startup_plf
    _use_cdn = use_cdn
    _debug = debug
    _startup_plf = startup_plf
    _get_state()
    server = HTTPServer((host, port), PrologifyHandler)
    display_host = host if host else "localhost"
    print("prologify server running on http://%s:%d" % (display_host, port))
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()

