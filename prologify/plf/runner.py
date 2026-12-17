# plf/runner.py
# Load and execute .plf files as standalone scripts.

import os
import sys

from prologify.plf.repl import ReplState, _execute_source


def run_plf_file(path, registry=None):
    """Load and execute a .plf file.
    If registry is provided, it is used as the initial mount state.
    Returns the ReplState after execution."""
    if not os.path.isfile(path):
        sys.stderr.write("File not found: %s\n" % path)
        return None

    try:
        with open(path, "r") as f:
            source = f.read()
    except IOError as e:
        sys.stderr.write("Error reading %s: %s\n" % (path, e))
        return None

    state = ReplState()
    if registry is not None:
        state.registry = registry

    # Load built-in stdlib
    try:
        from prologify.plf.stdlib_loader import load_builtin_stdlib
        entries = load_builtin_stdlib()
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.imports[plf_name] = entry
    except ImportError:
        pass

    _execute_source(state, source, path)
    return state


def run_plf_string(source, registry=None, label="string"):
    """Execute a PLF source string.
    Returns the ReplState after execution."""
    state = ReplState()
    if registry is not None:
        state.registry = registry

    try:
        from prologify.plf.stdlib_loader import load_builtin_stdlib
        entries = load_builtin_stdlib()
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.imports[plf_name] = entry
    except ImportError:
        pass

    _execute_source(state, source, label)
    return state
