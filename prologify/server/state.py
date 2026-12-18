# server/state.py
# Server session state: registry, REPL state, query result cache.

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


def init_server_state():
    """Create and initialise a ServerState with stdlib loaded."""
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
    return state
