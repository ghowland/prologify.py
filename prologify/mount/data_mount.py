# mount/data_mount.py
# Base class for all data sources.
# Subclasses implement resolve_path, list_children, set_value.

from prologify.core.types import PathNotFound


class DataMount:
    """Base data mount. All methods return PathNotFound or empty by default."""

    def __init__(self, mount_name=""):
        self.mount_name = mount_name

    def resolve_path(self, segments):
        """Resolve a list of path segments to a value.
        Returns the value or a PathNotFound instance."""
        return PathNotFound(
            requested_path=self.mount_name + "." + ".".join(segments),
            resolved_depth=0,
            resolved_path=self.mount_name,
            failed_segment=segments[0] if segments else ""
        )

    def list_children(self, segments):
        """List child keys at the given path.
        Returns a list of strings."""
        return []

    def set_value(self, segments, value):
        """Set a value at the given path.
        Returns True on success, False on failure."""
        return False
    