# mount/mount_proxy.py
# MountProxy class for dotted Python object access to mounted data.
# Wraps a MountRegistry and provides __getattr__ navigation.

from prologify.core.types import PathNotFound


class MountProxy:
    """Python object wrapping a mount path for dotted attribute access.
    
    Usage:
        data = MountProxy(registry, "pctrm")
        data.gauge.cost.SU3        # returns VDR value
        data.gauge.cost._children() # returns ["U1", "SU2", "SU3"]
        data.predictions[0].name   # list index access
    """

    def __init__(self, registry, path=""):
        # Use object.__setattr__ to avoid triggering __setattr__ override
        object.__setattr__(self, "_registry", registry)
        object.__setattr__(self, "_path", path)

    def __getattr__(self, name):
        # Internal methods
        if name.startswith("_") and name != "_children" and name != "_value" and name != "_path_str" and name != "_set":
            raise AttributeError(name)

        if name == "_children":
            return self._do_children
        if name == "_value":
            return self._do_value
        if name == "_path_str":
            return self._do_path_str
        if name == "_set":
            return self._do_set

        # Navigate to child
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")

        if path:
            child_path = "%s.%s" % (path, name)
        else:
            child_path = name

        # Check if this resolves to a leaf value
        value = registry.resolve(child_path)
        if isinstance(value, PathNotFound):
            # Check if it has children (is a container node)
            children = registry.list_children(child_path)
            if len(children) > 0:
                return MountProxy(registry, child_path)
            raise AttributeError("path not found: %s" % child_path)

        # If value is a dict or list, return a proxy for further navigation
        if isinstance(value, dict):
            # Check for VDR dict: auto-construct VDR object
            if "v" in value and "d" in value:
                try:
                    from vdr import VDR
                    v = value.get("v", 0)
                    d = value.get("d", 1)
                    r = value.get("r", 0)
                    return VDR(v, d, r)
                except ImportError:
                    pass
            return MountProxy(registry, child_path)

        if isinstance(value, list):
            return _ListProxy(registry, child_path, value)

        return value

    def __getitem__(self, key):
        """Integer or string key access."""
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")

        child_path = "%s.%s" % (path, str(key))
        value = registry.resolve(child_path)
        if isinstance(value, PathNotFound):
            raise KeyError(key)

        if isinstance(value, dict):
            if "v" in value and "d" in value:
                try:
                    from vdr import VDR
                    return VDR(value.get("v", 0), value.get("d", 1), value.get("r", 0))
                except ImportError:
                    pass
            return MountProxy(registry, child_path)

        if isinstance(value, list):
            return _ListProxy(registry, child_path, value)

        return value

    def _do_children(self):
        """List available child keys at the current path."""
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        return registry.list_children(path)

    def _do_value(self):
        """Get the raw value at the current path."""
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        return registry.resolve(path)

    def _do_path_str(self):
        """Get the full dotted path string to this position."""
        return object.__getattribute__(self, "_path")

    def _do_set(self, value):
        """Write a value at the current path."""
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        return registry.set_value(path, value)

    def __repr__(self):
        path = object.__getattribute__(self, "_path")
        return "MountProxy('%s')" % path

    def __str__(self):
        return repr(self)


class _ListProxy:
    """Proxy for list nodes in mounted data."""

    def __init__(self, registry, path, raw_list):
        object.__setattr__(self, "_registry", registry)
        object.__setattr__(self, "_path", path)
        object.__setattr__(self, "_raw_list", raw_list)

    def __getitem__(self, index):
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")

        child_path = "%s.%s" % (path, str(index))
        value = registry.resolve(child_path)
        if isinstance(value, PathNotFound):
            raise IndexError(index)

        if isinstance(value, dict):
            if "v" in value and "d" in value:
                try:
                    from vdr import VDR
                    return VDR(value.get("v", 0), value.get("d", 1), value.get("r", 0))
                except ImportError:
                    pass
            return MountProxy(registry, child_path)

        if isinstance(value, list):
            return _ListProxy(registry, child_path, value)

        return value

    def __getattr__(self, name):
        if name == "_children":
            return self._do_children
        if name == "_value":
            return self._do_value
        if name == "_path_str":
            return self._do_path_str

        # Try resolving as a child (for dict items in a list)
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        child_path = "%s.%s" % (path, name)
        value = registry.resolve(child_path)
        if isinstance(value, PathNotFound):
            raise AttributeError(name)
        return value

    def _do_children(self):
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        return registry.list_children(path)

    def _do_value(self):
        raw = object.__getattribute__(self, "_raw_list")
        return raw

    def _do_path_str(self):
        return object.__getattribute__(self, "_path")

    def __len__(self):
        raw = object.__getattribute__(self, "_raw_list")
        return len(raw)

    def __iter__(self):
        registry = object.__getattribute__(self, "_registry")
        path = object.__getattribute__(self, "_path")
        raw = object.__getattribute__(self, "_raw_list")
        for i in range(len(raw)):
            yield self[i]

    def __repr__(self):
        path = object.__getattribute__(self, "_path")
        raw = object.__getattribute__(self, "_raw_list")
        return "ListProxy('%s', %d items)" % (path, len(raw))


def mount_as_object(path, mount_name=None):
    """Create a MountProxy wrapping a JSON file or directory.
    
    Args:
        path: filesystem path to a JSON file or directory
        mount_name: mount name (default: derived from path)
    
    Returns:
        MountProxy wrapping the mounted data
    """
    import os
    from prologify.mount.mount_registry import MountRegistry
    from prologify.mount.json_file_mount import JsonFileMount
    from prologify.mount.json_dir_mount import JsonDirMount

    if mount_name is None:
        mount_name = os.path.splitext(os.path.basename(path))[0]

    registry = MountRegistry()

    if os.path.isdir(path):
        mount = JsonDirMount(mount_name, path)
        registry.register(mount)
    elif os.path.isfile(path):
        mount = JsonFileMount(mount_name, path)
        if not mount.load():
            raise IOError("failed to load %s" % path)
        registry.register(mount)
    else:
        raise IOError("path not found: %s" % path)

    return MountProxy(registry, mount_name)
