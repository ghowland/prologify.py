# mount/mount_registry.py
# Global mount table. Single point of entry for all path resolution.

from prologify.core.types import PathNotFound


class MountRegistry:
    """Registry of data mounts. Routes dotted paths to the correct mount."""

    def __init__(self):
        self.mounts = {}

    def register(self, mount):
        """Register a data mount by its mount_name."""
        self.mounts[mount.mount_name] = mount

    def unregister(self, mount_name):
        """Remove a mount by name. Returns True if it existed."""
        if mount_name in self.mounts:
            del self.mounts[mount_name]
            return True
        return False

    def resolve(self, dotted_path):
        """Split on '.', route first segment to mount, pass remaining segments.
        Returns the resolved value or PathNotFound."""
        segments = dotted_path.split(".")
        if len(segments) == 0:
            return PathNotFound(
                requested_path=dotted_path,
                resolved_depth=0,
                resolved_path="",
                failed_segment=""
            )

        mount_name = segments[0]
        if mount_name not in self.mounts:
            return PathNotFound(
                requested_path=dotted_path,
                resolved_depth=0,
                resolved_path="",
                failed_segment=mount_name
            )

        mount = self.mounts[mount_name]
        remaining = segments[1:]

        if len(remaining) == 0:
            # Requesting the mount root itself
            return mount.resolve_path([])

        return mount.resolve_path(remaining)

    def list_children(self, dotted_path):
        """List children at a dotted path.
        Empty path returns mount names."""
        if dotted_path == "" or dotted_path is None:
            return sorted(self.mounts.keys())

        segments = dotted_path.split(".")
        mount_name = segments[0]
        if mount_name not in self.mounts:
            return []

        mount = self.mounts[mount_name]
        remaining = segments[1:]
        return mount.list_children(remaining)

    def set_value(self, dotted_path, value):
        """Set a value at a dotted path. Returns True on success."""
        segments = dotted_path.split(".")
        if len(segments) < 2:
            return False

        mount_name = segments[0]
        if mount_name not in self.mounts:
            return False

        mount = self.mounts[mount_name]
        remaining = segments[1:]
        return mount.set_value(remaining, value)
    