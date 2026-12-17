# mount/json_dir_mount.py
# Data mount backed by a directory of JSON files.
# First segment after mount name selects the JSON file (without extension).
# Remaining segments walk into that file's data.
# Files are cached on first access.

import json
import os
from prologify.core.types import PathNotFound
from prologify.mount.data_mount import DataMount

class JsonDirMount(DataMount):
    """Data mount backed by a directory tree of JSON files."""

    def __init__(self, mount_name="", dir_path=""):
        DataMount.__init__(self, mount_name)
        from prologify.mount.path_fallback import resolve_mount_path
        resolved, tried = resolve_mount_path(dir_path)
        if resolved is not None:
            self.dir_path = resolved
        else:
            self.dir_path = dir_path
        self._cache = {}
        
    def _load_file(self, file_key):
        """Load a JSON file by key (filename without extension).
        Returns the parsed data or None."""
        if file_key in self._cache:
            return self._cache[file_key]

        file_path = os.path.join(self.dir_path, file_key + ".json")
        if not os.path.isfile(file_path):
            # Try subdirectory: key might be "tests/gauge_structure_cd_v2"
            # Also try with path separators
            alt_path = os.path.join(self.dir_path, *file_key.split("/"))
            if not alt_path.endswith(".json"):
                alt_path = alt_path + ".json"
            if os.path.isfile(alt_path):
                file_path = alt_path
            else:
                return None

        try:
            with open(file_path, "r") as f:
                data = json.load(f)
            self._cache[file_key] = data
            return data
        except (IOError, ValueError) as e:
            return None

    def _save_file(self, file_key):
        """Save cached data back to the JSON file."""
        if file_key not in self._cache:
            return False
        file_path = os.path.join(self.dir_path, file_key + ".json")
        try:
            with open(file_path, "w") as f:
                json.dump(self._cache[file_key], f, indent=2)
            return True
        except IOError:
            return False

    def _list_files(self):
        """List available JSON file keys (without extension)."""
        if not os.path.isdir(self.dir_path):
            return []
        keys = []
        for entry in sorted(os.listdir(self.dir_path)):
            if entry.endswith(".json"):
                keys.append(entry[:-5])
            elif os.path.isdir(os.path.join(self.dir_path, entry)):
                keys.append(entry)
        return keys

    def resolve_path(self, segments):
        """Resolve path: first segment is file key, rest walk into data."""
        if len(segments) == 0:
            return PathNotFound(
                requested_path=self.mount_name,
                resolved_depth=0,
                resolved_path=self.mount_name,
                failed_segment=""
            )

        file_key = segments[0]
        data = self._load_file(file_key)

        if data is None:
            return PathNotFound(
                requested_path=self.mount_name + "." + ".".join(segments),
                resolved_depth=0,
                resolved_path=self.mount_name,
                failed_segment=file_key
            )

        if len(segments) == 1:
            return data

        # Walk remaining segments
        current = data
        resolved_parts = [self.mount_name, file_key]

        for depth in range(1, len(segments)):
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
                return PathNotFound(
                    requested_path=self.mount_name + "." + ".".join(segments),
                    resolved_depth=depth,
                    resolved_path=".".join(resolved_parts),
                    failed_segment=seg
                )

        return current

    def list_children(self, segments):
        """List children: empty segments lists file keys.
        Otherwise resolves and lists dict keys or list indices."""
        if len(segments) == 0:
            return self._list_files()

        file_key = segments[0]
        data = self._load_file(file_key)
        if data is None:
            return []

        current = data
        for seg in segments[1:]:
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
        """Set a value and update the cache."""
        if len(segments) < 2:
            return False

        file_key = segments[0]
        data = self._load_file(file_key)
        if data is None:
            return False

        parent_segments = segments[1:-1]
        leaf_seg = segments[-1]

        current = data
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

    def clear_cache(self):
        """Clear the file cache to force reloads."""
        self._cache = {}

    def save_all(self):
        """Save all cached files back to disk."""
        for key in self._cache:
            self._save_file(key)
            