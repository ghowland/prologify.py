# engine/path_resolve.py
# Procedural module for path operations.
# All resolution goes through the mount registry.


def split_path(dotted_path):
    """Split a dotted path into a list of string segments."""
    if dotted_path == "" or dotted_path is None:
        return []
    return dotted_path.split(".")


def is_variable_segment(segment):
    """A segment is a variable if its first character is uppercase A-Z."""
    if len(segment) == 0:
        return False
    c = segment[0]
    return c >= "A" and c <= "Z"


def resolve_path(registry, dotted_path):
    """Resolve a dotted path through the registry.
    Returns the value or PathNotFound."""
    return registry.resolve(dotted_path)


def resolve_path_segments(registry, segments):
    """Resolve pre-split segments through the registry.
    Joins segments and routes through registry.resolve."""
    dotted = ".".join(segments)
    return registry.resolve(dotted)


def list_children(registry, dotted_path):
    """List children at a dotted path."""
    return registry.list_children(dotted_path)


def set_value(registry, dotted_path, value):
    """Write a value through the mount at the given path."""
    return registry.set_value(dotted_path, value)
