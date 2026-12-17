# server/server.py
# HTTP server with JSON API endpoints for prologify.
# No external dependencies. Uses http.server from the standard library.

import json
import sys
import os

try:
    from http.server import HTTPServer, BaseHTTPRequestHandler
except ImportError:
    from BaseHTTPServer import HTTPServer, BaseHTTPRequestHandler

from prologify.mount.mount_registry import MountRegistry
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.core.types import PathNotFound, Term
from prologify.core.enums import TermType
from prologify.plf.repl import ReplState, _execute_source
from prologify.display import format_value


_server_state = None


def _init_state():
    """Create the shared server state."""
    global _server_state
    if _server_state is None:
        _server_state = ReplState()
        # Load stdlib
        try:
            from prologify.plf.stdlib_loader import load_builtin_stdlib
            entries = load_builtin_stdlib()
            for entry in entries:
                plf_name = entry.get("plf_name", "")
                if plf_name:
                    _server_state.imports[plf_name] = entry
        except ImportError:
            pass
    return _server_state


def _term_to_json(term):
    """Convert a Term to a JSON-serializable value."""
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
            "display": "%s  (%s)" % (term.vdr_value.bracket(), term.vdr_value.to_float()),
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


class PrologifyHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the prologify API."""

    def log_message(self, fmt, *args):
        """Suppress default logging."""
        pass

    def _send_json(self, code, data):
        """Send a JSON response."""
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, code, html):
        """Send an HTML response."""
        body = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        """Read and parse the JSON request body."""
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}

    def do_OPTIONS(self):
        """Handle CORS preflight."""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        state = _init_state()
        path = self.path.split("?")[0]

        if path == "/" or path == "/index.html":
            from prologify.server.ui import get_ui_html
            self._send_html(200, get_ui_html())
            return

        if path == "/mounts":
            names = sorted(state.registry.mounts.keys())
            self._send_json(200, {"mounts": names})
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        state = _init_state()
        path = self.path.split("?")[0]
        body = self._read_body()

        if path == "/query":
            return self._handle_query(state, body)
        if path == "/mount":
            return self._handle_mount(state, body)
        if path == "/unmount":
            return self._handle_unmount(state, body)
        if path == "/inspect":
            return self._handle_inspect(state, body)
        if path == "/list":
            return self._handle_list(state, body)
        if path == "/set":
            return self._handle_set(state, body)
        if path == "/run":
            return self._handle_run(state, body)

        self._send_json(404, {"error": "unknown endpoint"})

    def _handle_query(self, state, body):
        """Execute a PLF query string."""
        query_text = body.get("query", "")
        if not query_text:
            self._send_json(400, {"error": "missing query field"})
            return

        # Capture results by temporarily executing
        from prologify.plf.parser import parse_text
        from prologify.engine.silog_query import run_flow_rule_set
        from prologify.core.types import RuleSet, QueryResult

        result = parse_text(query_text)
        if len(result.errors) > 0:
            error_msgs = ["L%d:%d: %s" % (e.line, e.col, e.message) for e in result.errors]
            self._send_json(400, {"error": "parse error", "details": error_msgs})
            return

        all_results = []

        # Register headed rules
        for rule in result.rules:
            state.rule_count += 1
            state.headed_rules.append((rule, "api.rule.%d" % state.rule_count))
            state.saturated = False

        # Saturate if needed
        if not state.saturated and len(state.headed_rules) > 0:
            from prologify.engine.silog_saturation import run_saturation
            state.relations = run_saturation(
                state.registry, state.headed_rules, state.relations
            )
            state.saturated = True

        # Execute queries
        for query_rule in result.queries:
            rs = RuleSet("api_query")
            rs.rules = [query_rule]
            flow_result = run_flow_rule_set(state.registry, rs)
            if len(flow_result.results) > 0:
                sealed = flow_result.results[0]
                qr = QueryResult()
                qr.columns = list(sealed.columns)
                qr.rows = list(sealed.rows)
                for i in range(1, len(flow_result.results)):
                    for row in flow_result.results[i].rows:
                        qr.rows.append(row)
                all_results.append(_query_result_to_json(qr))

        self._send_json(200, {"results": all_results})

    def _handle_mount(self, state, body):
        """Mount a data source."""
        name = body.get("name", "")
        path = body.get("path", "")
        mount_type = body.get("type", "auto")

        if not name:
            self._send_json(400, {"error": "missing name"})
            return
        if not path:
            self._send_json(400, {"error": "missing path"})
            return

        if mount_type == "auto":
            if os.path.isdir(path):
                mount_type = "dir"
            elif os.path.isfile(path):
                mount_type = "file"
            else:
                self._send_json(400, {"error": "path not found: %s" % path})
                return

        if mount_type == "dir":
            mount = JsonDirMount(name, path)
            state.registry.register(mount)
        elif mount_type == "file":
            mount = JsonFileMount(name, path)
            if not mount.load():
                self._send_json(500, {"error": "failed to load %s" % path})
                return
            state.registry.register(mount)
        else:
            self._send_json(400, {"error": "unknown mount type: %s" % mount_type})
            return

        self._send_json(200, {"ok": True, "name": name, "type": mount_type})

    def _handle_unmount(self, state, body):
        """Unmount a data source."""
        name = body.get("name", "")
        if not name:
            self._send_json(400, {"error": "missing name"})
            return
        if state.registry.unregister(name):
            self._send_json(200, {"ok": True})
        else:
            self._send_json(404, {"error": "mount not found: %s" % name})

    def _handle_inspect(self, state, body):
        """Inspect a dotted path."""
        path = body.get("path", "")
        if not path:
            self._send_json(400, {"error": "missing path"})
            return
        value = state.registry.resolve(path)
        if isinstance(value, PathNotFound):
            self._send_json(404, {
                "error": "path not found",
                "requested": value.requested_path,
                "failed_at": value.failed_segment,
            })
        else:
            self._send_json(200, {"path": path, "value": value, "display": format_value(value)})

    def _handle_list(self, state, body):
        """List children at a dotted path."""
        path = body.get("path", "")
        children = state.registry.list_children(path)
        self._send_json(200, {"path": path, "children": children})

    def _handle_set(self, state, body):
        """Set a value at a dotted path."""
        path = body.get("path", "")
        value = body.get("value", None)
        if not path:
            self._send_json(400, {"error": "missing path"})
            return
        if value is None:
            self._send_json(400, {"error": "missing value"})
            return
        ok = state.registry.set_value(path, value)
        if ok:
            self._send_json(200, {"ok": True})
        else:
            self._send_json(500, {"error": "failed to set %s" % path})

    def _handle_run(self, state, body):
        """Execute a PLF file."""
        filename = body.get("filename", "")
        if not filename:
            self._send_json(400, {"error": "missing filename"})
            return
        if not os.path.isfile(filename):
            self._send_json(404, {"error": "file not found: %s" % filename})
            return

        import io
        old_stdout = sys.stdout
        sys.stdout = capture = io.StringIO()
        try:
            _execute_source(state, open(filename).read(), filename)
            output = capture.getvalue()
        except Exception as e:
            output = "Error: %s" % e
        finally:
            sys.stdout = old_stdout

        self._send_json(200, {"output": output})


def run_server(port=8080):
    """Start the prologify HTTP server."""
    _init_state()
    server = HTTPServer(("", port), PrologifyHandler)
    print("prologify server running on http://localhost:%d" % port)
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()
        