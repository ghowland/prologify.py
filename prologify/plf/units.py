# plf/units.py
# Unit annotation parsing and display metadata.
# Units are display-only. They do not participate in computation.


class UnitAnnotation:
    """One unit annotation on a column."""

    def __init__(self, column_name="", unit_text=""):
        self.column_name = column_name
        self.unit_text = unit_text


def parse_unit_annotation(text):
    """Parse a [unit] annotation from PLF text.
    Returns (remaining_text, UnitAnnotation) or (text, None) if no annotation."""
    bracket_pos = text.rfind("[")
    if bracket_pos == -1:
        return text, None
    close_pos = text.find("]", bracket_pos)
    if close_pos == -1:
        return text, None

    unit_text = text[bracket_pos + 1:close_pos].strip()
    remaining = text[:bracket_pos].strip()

    ann = UnitAnnotation()
    ann.unit_text = unit_text
    return remaining, ann


def format_with_units(value_text, unit_ann):
    """Append unit annotation to a formatted value string."""
    if unit_ann is None or not unit_ann.unit_text:
        return value_text
    return "%s [%s]" % (value_text, unit_ann.unit_text)


def format_header_with_unit(header_text, unit_ann):
    """Append unit annotation to a column header."""
    if unit_ann is None or not unit_ann.unit_text:
        return header_text
    return "%s [%s]" % (header_text, unit_ann.unit_text)
