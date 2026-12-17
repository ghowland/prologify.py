# mount/vdr_data_mount.py
# Data mount wrapping the vdr-math built-in dataset (~630 constants).
# Exposes value, unit, source, level, digits, uncertainty, notes
# through dotted path notation.

import sys
from prologify.core.types import PathNotFound
from prologify.mount.data_mount import DataMount


class VdrDataMount(DataMount):
    """Data mount exposing the vdr-math dataset.
    Path resolution: vdr_data.{module}.{canonical} or vdr_data.{canonical}."""

    def __init__(self, mount_name="vdr_data"):
        DataMount.__init__(self, mount_name)
        self._ds = None
        self._modules = None
        self._all_nodes = None

    def _load(self):
        """Lazy-load the vdr-math dataset."""
        if self._ds is not None:
            return True
        try:
            from vdr.data import load
            self._ds = load()
            self._modules = {}
            self._all_nodes = {}
            for mod_name in self._ds.modules():
                mod = self._ds.module(mod_name)
                nodes = {}
                for node in mod.nodes():
                    canonical = node.canonical
                    nodes[canonical] = node
                    self._all_nodes[canonical] = node
                self._modules[mod_name] = nodes
            return True
        except ImportError:
            self._ds = False
            self._modules = {}
            self._all_nodes = {}
            return False
        except Exception as e:
            sys.stderr.write("VdrDataMount: load failed: %s\n" % e)
            self._ds = False
            self._modules = {}
            self._all_nodes = {}
            return False

    def _find_node(self, name):
        """Find a node by canonical name across all modules."""
        if name in self._all_nodes:
            return self._all_nodes[name]
        return None

    def _node_field(self, node, field):
        """Read a metadata field from a node."""
        if field == "unit":
            return getattr(node, "unit", "")
        if field == "source":
            return getattr(node, "source", "")
        if field == "level":
            level = getattr(node, "level", None)
            if level is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return level
        if field == "digits":
            digits = getattr(node, "digits", None)
            if digits is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return digits
        if field == "uncertainty":
            unc = getattr(node, "uncertainty_vdr", None)
            if unc is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return unc
        if field == "notes":
            notes = getattr(node, "notes", None)
            if notes is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return notes
        return PathNotFound(self.mount_name, 0, "", field)

    def _node_value(self, node):
        """Extract the VDR value from a node."""
        vdr_obj = getattr(node, "vdr", None)
        if vdr_obj is None:
            return PathNotFound(self.mount_name, 0, "", "value")
        return {"v": vdr_obj.v, "d": vdr_obj.d, "r": 0}

    def resolve_path(self, segments):
        """Resolve path segments against the vdr-math dataset."""
        self._load()
        full_path = self.mount_name + "." + ".".join(segments)

        if len(segments) == 0:
            return PathNotFound(full_path, 0, self.mount_name, "")

        first = segments[0]

        # Try first segment as module name
        if first in self._modules:
            if len(segments) == 1:
                return self._modules[first]

            canonical = segments[1]
            if canonical in self._modules[first]:
                node = self._modules[first][canonical]
                if len(segments) == 2:
                    return self._node_value(node)
                if len(segments) == 3:
                    return self._node_field(node, segments[2])
                return PathNotFound(full_path, 3, self.mount_name + "." + first + "." + canonical, segments[3])

            return PathNotFound(full_path, 1, self.mount_name + "." + first, canonical)

        # Try first segment as canonical name (search all modules)
        node = self._find_node(first)
        if node is not None:
            if len(segments) == 1:
                return self._node_value(node)
            if len(segments) == 2:
                return self._node_field(node, segments[1])
            return PathNotFound(full_path, 2, self.mount_name + "." + first, segments[2])

        return PathNotFound(full_path, 0, self.mount_name, first)

    def list_children(self, segments):
        """List children at a path."""
        self._load()

        if len(segments) == 0:
            return sorted(self._modules.keys())

        first = segments[0]

        if first in self._modules:
            if len(segments) == 1:
                return sorted(self._modules[first].keys())
            canonical = segments[1]
            if canonical in self._modules[first]:
                if len(segments) == 2:
                    return ["unit", "source", "level", "digits", "uncertainty", "notes"]
            return []

        # Canonical name at root level
        node = self._find_node(first)
        if node is not None:
            if len(segments) == 1:
                return ["unit", "source", "level", "digits", "uncertainty", "notes"]
            return []

        return []
    