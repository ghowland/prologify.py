# mount/class_mount.py
# Data mount backed by callable functions.

from prologify.core.types import PathNotFound
from prologify.mount.data_mount import DataMount


class ClassMount(DataMount):
    """Data mount backed by getter/setter/lister callables.
    For API-backed or computed data sources."""

    def __init__(self, mount_name="", getter=None, setter=None, lister=None):
        DataMount.__init__(self, mount_name)
        self.getter = getter
        self.setter = setter
        self.lister = lister

    def resolve_path(self, segments):
        if self.getter is None:
            return PathNotFound(
                requested_path=self.mount_name + "." + ".".join(segments),
                resolved_depth=0,
                resolved_path=self.mount_name,
                failed_segment=segments[0] if segments else ""
            )
        try:
            result = self.getter(segments)
            return result
        except Exception as e:
            return PathNotFound(
                requested_path=self.mount_name + "." + ".".join(segments),
                resolved_depth=0,
                resolved_path=self.mount_name,
                failed_segment=str(e)
            )

    def list_children(self, segments):
        if self.lister is None:
            return []
        try:
            return self.lister(segments)
        except Exception:
            return []

    def set_value(self, segments, value):
        if self.setter is None:
            return False
        try:
            return self.setter(segments, value)
        except Exception:
            return False
        