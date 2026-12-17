# mount/path_fallback.py
# Three-step path resolution: CWD, CWD/prologify, package install.
# Returns resolved Path or (None, list_of_tried_paths).

import os
import importlib


def _package_root():
    """Return the prologify package directory as a string path."""
    mod = importlib.import_module("prologify")
    return os.path.dirname(os.path.abspath(mod.__file__))


def resolve_mount_path(user_path):
    """Resolve a mount path through three fallback locations.
    Returns (resolved_path_string, None) on success.
    Returns (None, list_of_tried_strings) on failure."""
    cwd = os.getcwd()
    tried = []

    # Try 1: relative to CWD
    candidate = os.path.join(cwd, user_path)
    tried.append(candidate)
    if os.path.exists(candidate):
        return candidate, None

    # Try 2: relative to CWD with prologify/ prefix
    candidate = os.path.join(cwd, "prologify", user_path)
    tried.append(candidate)
    if os.path.exists(candidate):
        return candidate, None

    # Try 3: relative to installed package
    candidate = os.path.join(_package_root(), user_path)
    tried.append(candidate)
    if os.path.exists(candidate):
        return candidate, None

    return None, tried


def resolve_mount_path_or_error(user_path):
    """Resolve a mount path. Returns the path string or None.
    Prints error with all tried paths on failure."""
    resolved, tried = resolve_mount_path(user_path)
    if resolved is not None:
        return resolved
    import sys
    sys.stderr.write("Mount error: could not find '%s'\n" % user_path)
    for t in tried:
        sys.stderr.write("  Tried: %s\n" % t)
    return None
