# server/state.py
# Server session state: registry, REPL state, query result cache.

import os
import sys
from collections import OrderedDict

from prologify.mount.mount_registry import MountRegistry
from prologify.plf.repl import ReplState


MAX_CACHED_RESULTS = 50


class ServerState:
    """Shared server state across all requests."""

    def __init__(self):
        self.repl = ReplState()
        self._results = OrderedDict()
        self._next_query_id = 1

    def store_result(self, qr):
        """Store a QueryResult. Returns the query_id integer."""
        qid = self._next_query_id
        self._next_query_id += 1
        self._results[qid] = qr
        # Evict oldest if over limit
        while len(self._results) > MAX_CACHED_RESULTS:
            self._results.popitem(last=False)
        return qid

    def get_result(self, query_id):
        """Retrieve a stored QueryResult by ID. Returns None if evicted."""
        return self._results.get(query_id, None)

    def sort_result(self, query_id, column, ascending):
        """Sort a stored result in place. Returns True on success."""
        qr = self._results.get(query_id, None)
        if qr is None:
            return False
        from prologify.engine.silog_helpers import sort_rows
        sort_rows(qr, column, ascending)
        return True

    def get_experiment_mount(self):
        """Return the ExperimentMount from the registry, or None."""
        from prologify.mount.experiment_mount import ExperimentMount
        for name, mount in self.repl.registry.mounts.items():
            if isinstance(mount, ExperimentMount):
                return mount
        return None

    def get_function_registry(self):
        """Build a FunctionRegistry from current imports. Returns FunctionRegistry."""
        from prologify.plf.importer import FunctionRegistry
        fn_reg = FunctionRegistry()
        if len(self.repl.imports) > 0:
            fn_reg.register_all(list(self.repl.imports.values()))
        return fn_reg

    def discover_available_mounts(self):
        """Scan data/ directory via path fallback for available mount directories.
        Returns a list of (name, path, is_active) tuples."""
        from prologify.mount.path_fallback import resolve_mount_path
        available = []
        resolved, _tried = resolve_mount_path("data")
        if resolved is None:
            return available
        if not os.path.isdir(resolved):
            return available
        for entry in sorted(os.listdir(resolved)):
            entry_path = os.path.join(resolved, entry)
            if os.path.isdir(entry_path):
                is_active = entry in self.repl.registry.mounts
                available.append((entry, entry_path, is_active))
        return available


def init_server_state(startup_plf=None):
    """Create and initialise a ServerState with stdlib loaded.
    If startup_plf is provided, execute it to configure mounts and state."""
    state = ServerState()
    try:
        from prologify.plf.stdlib_loader import load_builtin_stdlib
        entries = load_builtin_stdlib()
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.repl.imports[plf_name] = entry
    except ImportError:
        pass

    if startup_plf is not None:
        _run_startup_plf(state, startup_plf)

    return state


def _run_startup_plf(state, plf_path):
    """Execute a PLF startup file into the server state.
    The PLF file runs against the server's registry.
    Headed rules, relations, imports, and saturation state transfer."""
    from prologify.plf.runner import run_plf_file
    sys.stderr.write("Server: loading startup %s\n" % plf_path)
    result_state = run_plf_file(plf_path, registry=state.repl.registry)
    if result_state is None:
        sys.stderr.write("Server: startup file failed: %s\n" % plf_path)
        return
    state.repl.headed_rules = result_state.headed_rules
    state.repl.relations = result_state.relations
    state.repl.saturated = result_state.saturated
    for plf_name, entry in result_state.imports.items():
        if plf_name not in state.repl.imports:
            state.repl.imports[plf_name] = entry
    sys.stderr.write("Server: startup loaded (%d mounts, %d rules, %d imports)\n" % (
        len(state.repl.registry.mounts),
        len(state.repl.headed_rules),
        len(state.repl.imports),
    ))
    