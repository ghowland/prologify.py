# display.py
# Display formatting for query results and terms.
# VDR values display as [V, D, R]  (float) — exact triple first, lossy float spaced after.

from prologify.core.enums import TermType
from prologify.core.types import PathNotFound


def format_term(term):
    """Format a single term for display."""
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return "%s  (%s)" % (term.vdr_value.bracket(), term.vdr_value.to_float())
    if term.term_type == TermType.Number:
        int_val = int(term.number_value)
        if float(int_val) == term.number_value:
            return str(int_val)
        return str(term.number_value)
    if term.term_type == TermType.Atom:
        return term.atom_str
    if term.term_type == TermType.Variable:
        return "(unbound)"
    if term.term_type == TermType.VdrVec and term.vdr_vec_value is not None:
        return "Vec(%d)" % len(term.vdr_vec_value)
    if term.term_type == TermType.VdrMat and term.vdr_mat_value is not None:
        return "Mat(%dx%d)" % (term.vdr_mat_value.nrows, term.vdr_mat_value.ncols)
    if term.term_type == TermType.List:
        return "[%s]" % ", ".join(format_term(item) for item in term.list_items)
    return str(term.to_text())


def _type_tag(term):
    """Short type tag for column headers."""
    tags = {
        TermType.Atom: "atom",
        TermType.Variable: "var",
        TermType.Number: "num",
        TermType.List: "list",
        TermType.Vdr: "vdr",
        TermType.VdrVec: "vec",
        TermType.VdrMat: "mat",
    }
    return tags.get(term.term_type, "?")


def _detect_column_type(result, col_index):
    """Detect the dominant type in a column from the first non-unbound row."""
    for row in result.rows:
        if col_index < len(row.cols):
            term = row.cols[col_index]
            if term.term_type != TermType.Variable:
                return _type_tag(term)
    return "?"


def format_query_result(result):
    """Format a QueryResult as a readable table string.
    Headers show column names with type tags.
    VDR values: [V, D, R]  (float). Numbers: plain. Atoms: plain."""
    if len(result.columns) == 0:
        return "(no columns)\n0 rows"

    if len(result.rows) == 0:
        header = "  ".join(result.columns)
        return header + "\n0 rows"

    # Detect types from data
    type_tags = []
    for ci in range(len(result.columns)):
        type_tags.append(_detect_column_type(result, ci))

    # Build header
    headers = []
    for ci in range(len(result.columns)):
        headers.append("%s:%s" % (result.columns[ci], type_tags[ci]))

    # Format all cells
    cell_strings = []
    for row in result.rows:
        row_cells = []
        for ci in range(len(result.columns)):
            if ci < len(row.cols):
                row_cells.append(format_term(row.cols[ci]))
            else:
                row_cells.append("(unbound)")
        cell_strings.append(row_cells)

    # Compute column widths
    col_widths = []
    for ci in range(len(headers)):
        max_w = len(headers[ci])
        for row_cells in cell_strings:
            if ci < len(row_cells):
                w = len(row_cells[ci])
                if w > max_w:
                    max_w = w
        col_widths.append(max_w)

    # Build output
    lines = []

    # Header line
    header_parts = []
    for ci in range(len(headers)):
        header_parts.append(headers[ci].ljust(col_widths[ci]))
    lines.append("  ".join(header_parts))

    # Separator
    sep_parts = []
    for w in col_widths:
        sep_parts.append("-" * w)
    lines.append("  ".join(sep_parts))

    # Data rows
    for row_cells in cell_strings:
        parts = []
        for ci in range(len(headers)):
            if ci < len(row_cells):
                parts.append(row_cells[ci].ljust(col_widths[ci]))
            else:
                parts.append("(unbound)".ljust(col_widths[ci]))
        lines.append("  ".join(parts))

    # Footer
    lines.append("%d rows" % len(result.rows))

    return "\n".join(lines)


def format_path_not_found(pnf):
    """Format a PathNotFound as a diagnostic string."""
    return "Path not found: '%s'\n  Resolved to: '%s' (depth %d)\n  Failed at segment: '%s'" % (
        pnf.requested_path, pnf.resolved_path, pnf.resolved_depth, pnf.failed_segment
    )


def format_value(value):
    """Format a resolved mount value for display.
    Handles raw Python types and PathNotFound."""
    if isinstance(value, PathNotFound):
        return format_path_not_found(value)

    if isinstance(value, dict):
        if "v" in value and "d" in value:
            v_val = value["v"]
            d_val = value["d"]
            r_val = value.get("r", 0)
            if d_val != 0:
                float_val = float(v_val) / float(d_val)
                if isinstance(r_val, int) or isinstance(r_val, float):
                    float_val = (float(v_val) + float(r_val)) / float(d_val)
            else:
                float_val = 0.0
            return "[%s, %s, %s]  (%s)" % (v_val, d_val, r_val, float_val)
        import json
        return json.dumps(value, indent=2)

    if isinstance(value, list):
        import json
        return json.dumps(value, indent=2)

    return str(value)
