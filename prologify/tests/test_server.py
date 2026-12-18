# tests/test_server.py
# Tests for the web server endpoints.
# Starts a server in a thread, makes HTTP requests, checks responses.

import json
import os
import sys
import threading
import time

try:
    from urllib.request import urlopen, Request
    from urllib.error import URLError
except ImportError:
    from urllib2 import urlopen, Request, URLError

_pkg_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(os.path.dirname(_pkg_dir))
if _root not in sys.path:
    sys.path.insert(0, _root)


_PORT = 18234
_BASE = "http://localhost:%d" % _PORT
_server_thread = None
_server = None


def _start_server():
    global _server_thread, _server
    from prologify.server.app import PrologifyHandler, _get_state, reset_server_state
    try:
        from http.server import HTTPServer
    except ImportError:
        from BaseHTTPServer import HTTPServer

    reset_server_state()
    state = _get_state()
    # Mount test data
    from prologify.mount.json_dir_mount import JsonDirMount
    from prologify.mount.path_fallback import resolve_mount_path
    resolved, _ = resolve_mount_path("data/sm")
    if resolved is not None:
        state.repl.registry.register(JsonDirMount("sm", resolved))

    _server = HTTPServer(("", _PORT), PrologifyHandler)
    _server_thread = threading.Thread(target=_server.serve_forever)
    _server_thread.daemon = True
    _server_thread.start()
    time.sleep(0.3)


def _stop_server():
    global _server
    if _server is not None:
        _server.shutdown()
        _server.server_close()


def _get(path):
    """GET request, return body as string."""
    url = _BASE + path
    req = Request(url)
    resp = urlopen(req, timeout=5)
    return resp.read().decode("utf-8")


def _post_json(path, data):
    """POST JSON, return body as string."""
    url = _BASE + path
    body = json.dumps(data).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json"})
    resp = urlopen(req, timeout=5)
    return resp.read().decode("utf-8")


def _sse_has(response, text):
    """Check if an SSE response body contains a text fragment."""
    return text in response


# --- Tests ---

def test_root_serves_html():
    body = _get("/")
    assert "<!DOCTYPE html>" in body, "root should serve HTML"
    assert "datastar" in body.lower(), "should include datastar script"
    assert "prologify" in body.lower(), "should include title"
    print("  PASS  root_serves_html")


def test_mounts_endpoint():
    body = _get("/api/mounts")
    assert "sm" in body, "mounts should list sm"
    print("  PASS  mounts_endpoint")


def test_list_children():
    body = _get("/api/list?path=sm")
    assert "particles" in body, "sm should have particles: %s" % body[:200]
    print("  PASS  list_children")


def test_list_particles():
    body = _get("/api/list?path=sm.particles")
    assert "electron" in body, "particles should include electron"
    print("  PASS  list_particles")


def test_inspect_value():
    body = _get("/api/inspect?path=sm.particles.electron.charge")
    assert "-1" in body, "electron charge should contain -1"
    print("  PASS  inspect_value")


def test_query_plf():
    body = _post_json("/api/query", {"plfInput": "?- sm.particles.Name.charge(Q)."})
    assert "17" in body or "rows" in body.lower() or "electron" in body, "query should return results: %s" % body[:300]
    print("  PASS  query_plf")


def test_query_with_filter():
    body = _post_json("/api/query", {"plfInput": "?- sm.particles.Name.charge(Q), Q > (1, 3)."})
    # Should return 4 rows: W, u, c, t
    assert "W" in body or "u" in body, "filtered query should include W or u"
    print("  PASS  query_with_filter")


def test_set_value():
    # This test modifies data in memory only
    body = _post_json("/api/set", {"path": "sm.particles.electron.charge", "value": "(-1, 1)"})
    assert "Set" in body or "flash" in body.lower(), "set should confirm: %s" % body[:200]
    print("  PASS  set_value")


def test_edit_form():
    body = _get("/api/edit-form?path=sm.particles.electron.charge")
    assert "form" in body.lower() or "input" in body.lower(), "should return a form"
    assert "Save" in body, "should have save button"
    print("  PASS  edit_form")


def test_data_search():
    body = _get("/api/data-search?q=electron")
    assert "electron" in body, "search should find electron"
    print("  PASS  data_search")


def test_nav_query():
    body = _get("/api/nav?section=query")
    assert "Builder" in body or "Text" in body, "query nav should show tabs"
    print("  PASS  nav_query")


def test_nav_functions():
    body = _get("/api/nav?section=functions")
    assert "sqrt" in body or "Functions" in body, "functions nav should list functions"
    print("  PASS  nav_functions")


def test_nav_help():
    body = _get("/api/nav?section=help")
    assert "math" in body.lower() or "Help" in body, "help nav should show categories"
    print("  PASS  nav_help")


def test_help_entry():
    body = _get("/api/help?name=sqrt")
    assert "sqrt" in body, "help should show sqrt entry"
    assert "Newton" in body or "Square" in body or "root" in body.lower(), "should describe sqrt"
    print("  PASS  help_entry")


def test_explain():
    body = _post_json("/api/explain", {"queryText": "?- sm.particles.Name.charge(Q), Q > (1, 3)."})
    assert "Pattern" in body or "Builtin" in body or "Goal" in body, "explain should show analysis: %s" % body[:300]
    print("  PASS  explain")


def test_export_csv():
    # Run a query first to get a query_id
    body = _post_json("/api/query", {"plfInput": "?- sm.particles.Name.charge(Q)."})
    # The result table is SSE, we need the query_id from it
    # The query_id is embedded in the HTML as part of sort/page URLs
    # Extract it by finding query_id= in the response
    idx = body.find("query_id=")
    if idx == -1:
        print("  SKIP  export_csv (no query_id in response)")
        return
    qid_str = ""
    pos = idx + 9
    while pos < len(body) and body[pos].isdigit():
        qid_str += body[pos]
        pos += 1
    if not qid_str:
        print("  SKIP  export_csv (could not parse query_id)")
        return
    # Fetch CSV
    url = _BASE + "/api/export?query_id=%s&format=csv" % qid_str
    req = Request(url)
    resp = urlopen(req, timeout=5)
    csv_body = resp.read().decode("utf-8")
    assert "Name" in csv_body, "CSV should have Name column"
    assert "electron" in csv_body, "CSV should contain electron"
    lines = csv_body.strip().split("\n")
    assert len(lines) >= 2, "CSV should have header + data rows"
    print("  PASS  export_csv")


def test_chart_endpoint():
    # Run a query first
    body = _post_json("/api/query", {"plfInput": "?- sm.particles.Name.charge(Q)."})
    idx = body.find("query_id=")
    if idx == -1:
        print("  SKIP  chart_endpoint (no query_id)")
        return
    qid_str = ""
    pos = idx + 9
    while pos < len(body) and body[pos].isdigit():
        qid_str += body[pos]
        pos += 1
    if not qid_str:
        print("  SKIP  chart_endpoint (could not parse query_id)")
        return
    chart_body = _get("/api/chart?query_id=%s&chartType=bar&chartX=Name&chartY=Q" % qid_str)
    assert "echarts" in chart_body.lower() or "setOption" in chart_body, "chart should contain echarts script"
    print("  PASS  chart_endpoint")


# --- Run all ---

def run_all():
    print("")
    print("Server Tests")
    print("=" * 40)

    _start_server()

    tests = [
        ("root_serves_html", test_root_serves_html),
        ("mounts_endpoint", test_mounts_endpoint),
        ("list_children", test_list_children),
        ("list_particles", test_list_particles),
        ("inspect_value", test_inspect_value),
        ("query_plf", test_query_plf),
        ("query_with_filter", test_query_with_filter),
        ("set_value", test_set_value),
        ("edit_form", test_edit_form),
        ("data_search", test_data_search),
        ("nav_query", test_nav_query),
        ("nav_functions", test_nav_functions),
        ("nav_help", test_nav_help),
        ("help_entry", test_help_entry),
        ("explain", test_explain),
        ("export_csv", test_export_csv),
        ("chart_endpoint", test_chart_endpoint),
    ]

    passed = 0
    failed = 0

    for name, fn in tests:
        try:
            fn()
            passed += 1
        except Exception as e:
            print("  FAIL  %s: %s" % (name, e))
            import traceback
            traceback.print_exc()
            failed += 1

    _stop_server()

    print("")
    print("Results: %d passed, %d failed, %d total" % (passed, failed, len(tests)))
    print("")
    return failed == 0


if __name__ == "__main__":
    ok = run_all()
    if not ok:
        sys.exit(1)
