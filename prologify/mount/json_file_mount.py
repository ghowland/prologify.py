# mount/json_file_mount.py
# Data mount backed by a single JSON file.

import json
from prologify.core.types import PathNotFound
from prologify.mount.data_mount import DataMount

class JsonFileMount(DataMount):
    """Data mount backed by a JSON file.
    Loads the file into memory. Resolves paths by walking dicts and lists.
    Integer segments index into lists. String segments key into dicts."""

    def __init__(self, mount_name="", file_path=""):
        DataMount.__init__(self, mount_name)
        self.file_path = file_path
        self.data = None

    def load(self):
        """Read JSON file into self.data. Returns True on success."""
        try:
            with open(self.file_path, "r") as f:
                self.data = json.load(f)
            return True
        except (IOError, ValueError) as e:
            print("JsonFileMount: load failed for %s: %s" % (self.file_path, e))
            return False

    def save(self):
        """Write self.data back to the JSON file. Returns True on success."""
        try:
            with open(self.file_path, "w") as f:
                json.dump(self.data, f, indent=2)
            return True
        except IOError as e:
            print("JsonFileMount: save failed for %s: %s" % (self.file_path, e))
            return False

    def resolve_path(self, segments):
        """Walk self.data by segments.
        Dict keys are string lookups. List indices are integer lookups.
        Returns the value at the leaf, or PathNotFound with diagnostics."""
        if self.data is None:
            return PathNotFound(
                requested_path=self.mount_name + "." + ".".join(segments),
                resolved_depth=0,
                resolved_path=self.mount_name,
                failed_segment=segments[0] if segments else ""
            )

        current = self.data
        resolved_parts = [self.mount_name]

        for depth in range(len(segments)):
            seg = segments[depth]

            if isinstance(current, dict):
                if seg in current:
                    current = current[seg]
                    resolved_parts.append(seg)
                else:
                    return PathNotFound(
                        requested_path=self.mount_name + "." + ".".join(segments),
                        resolved_depth=depth,
                        resolved_path=".".join(resolved_parts),
                        failed_segment=seg
                    )

            elif isinstance(current, list):
                try:
                    index = int(seg)
                except ValueError:
                    return PathNotFound(
                        requested_path=self.mount_name + "." + ".".join(segments),
                        resolved_depth=depth,
                        resolved_path=".".join(resolved_parts),
                        failed_segment=seg
                    )
                if 0 <= index < len(current):
                    current = current[index]
                    resolved_parts.append(seg)
                else:
                    return PathNotFound(
                        requested_path=self.mount_name + "." + ".".join(segments),
                        resolved_depth=depth,
                        resolved_path=".".join(resolved_parts),
                        failed_segment=seg
                    )

            else:
                # Scalar value encountered before path is fully consumed
                return PathNotFound(
                    requested_path=self.mount_name + "." + ".".join(segments),
                    resolved_depth=depth,
                    resolved_path=".".join(resolved_parts),
                    failed_segment=seg
                )

        return current

    def list_children(self, segments):
        """List child keys at the given path.
        For dicts: returns sorted list of key strings.
        For lists: returns list of index strings ["0", "1", ...]."""
        if self.data is None:
            return []

        current = self.data

        for seg in segments:
            if isinstance(current, dict):
                if seg in current:
                    current = current[seg]
                else:
                    return []
            elif isinstance(current, list):
                try:
                    index = int(seg)
                except ValueError:
                    return []
                if 0 <= index < len(current):
                    current = current[index]
                else:
                    return []
            else:
                return []

        if isinstance(current, dict):
            return sorted(current.keys())
        if isinstance(current, list):
            return [str(i) for i in range(len(current))]
        return []

    def set_value(self, segments, value):
        """Set a value at the given path.
        Resolves the parent container, then sets the leaf.
        Returns True on success, False on failure."""
        if self.data is None:
            return False
        if len(segments) == 0:
            return False

        parent_segments = segments[:-1]
        leaf_seg = segments[-1]

        # Resolve parent
        current = self.data
        for seg in parent_segments:
            if isinstance(current, dict):
                if seg in current:
                    current = current[seg]
                else:
                    return False
            elif isinstance(current, list):
                try:
                    index = int(seg)
                except ValueError:
                    return False
                if 0 <= index < len(current):
                    current = current[index]
                else:
                    return False
            else:
                return False

        # Set leaf
        if isinstance(current, dict):
            current[leaf_seg] = value
            return True
        if isinstance(current, list):
            try:
                index = int(leaf_seg)
            except ValueError:
                return False
            if 0 <= index < len(current):
                current[index] = value
                return True
            return False
        return False
    