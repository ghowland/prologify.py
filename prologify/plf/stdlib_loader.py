# plf/stdlib_loader.py
# Load function registrations from Python modules or JSON files.
# Built-in content is Python modules. User content is JSON files.

import importlib
import json
import os


def load_builtin_stdlib():
    """Load the built-in VDR math stdlib.
    Returns a list of registration dicts."""
    mod = importlib.import_module("prologify.plf.stdlib.vdr_math")
    return mod.REGISTRY


def load_user_stdlib(path):
    """Load a user-supplied JSON registration file from the filesystem.
    Returns a list of registration dicts."""
    with open(path, "r") as f:
        return json.load(f)


def load_stdlib(source):
    """Load a stdlib from a source string.
    If source is a path to a .json file, load from filesystem.
    Otherwise, treat as a Python module name under prologify.plf.stdlib.
    Returns a list of registration dicts."""
    if os.path.isfile(source) and source.endswith(".json"):
        return load_user_stdlib(source)
    if os.path.isfile(source) and source.endswith(".py"):
        # Load as a Python module from path
        import importlib.util
        spec = importlib.util.spec_from_file_location("_user_stdlib", source)
        if spec is None:
            raise ImportError("cannot load %s" % source)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.REGISTRY

    # Try as a built-in module name
    mod = importlib.import_module("prologify.plf.stdlib.%s" % source)
    return mod.REGISTRY
