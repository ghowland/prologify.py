# server/views/components.py
# Shared HTML fragment renderers: tables, flash, pagination, VDR cells.

import math


def path_to_id(dotted_path):
    """Convert a dotted path to a valid HTML element ID.
    Replaces dots and special characters with hyphens."""
    result = ""
    for c in dotted_path:
        if c == "." or c == "/" or c == " ":
            result += "-"
        elif c.isalnum() or c == "_" or c == "-":
            result += c
        else:
            result += "-"
    return result


def esc(text):
    """Escape HTML special characters."""
    s = str(text)
    s = s.replace("&", "&amp;")
    s = s.replace("<", "&lt;")
    s = s.replace(">", "&gt;")
    s = s.replace('"', "&quot;")
    return s


def render_vdr_cell(value):
    """Render a VDR dict or value as an HTML table cell string."""
    if isinstance(value, dict) and "v" in value and "d" in value:
        v = value["v"]
        d = value["d"]
        r = value.get("r", 0)
        d_safe = d if d != 0 else 1
        f = v / d_safe
        return '<span class="text-purple-300">[%s, %s, %s]</span> <span class="text-gray-500">(%s)</span>' % (v, d, r, f)
    return esc(str(value))


def render_term_cell(term):
    """Render a Term to an HTML cell string."""
    from prologify.core.enums import TermType
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        v = term.vdr_value
        return '<span class="text-purple-300">[%s, %s, 0]</span> <span class="text-gray-500">(%s)</span>' % (v.v, v.d, v.to_float())
    if term.term_type == TermType.Number:
        iv = int(term.number_value)
        if float(iv) == term.number_value:
            return '<span class="text-orange-300">%s</span>' % iv
        return '<span class="text-orange-300">%s</span>' % term.number_value
    if term.term_type == TermType.Atom:
        return '<span class="text-green-300">%s</span>' % esc(term.atom_str)
    if term.term_type == TermType.Variable:
        return '<span class="text-gray-500">(unbound)</span>'
    if term.term_type == TermType.List:
        items = []
        for item in term.list_items:
            items.append(render_term_cell(item))
        return "[%s]" % ", ".join(items)
    return esc(term.to_text())


def render_result_table(qr, query_id, page=0, page_size=20, sort_col="", sort_dir="asc"):
    """Render a QueryResult as an HTML table with sort headers and pagination."""
    total = len(qr.rows)
    total_pages = max(1, math.ceil(total / page_size))
    start = page * page_size
    end = min(start + page_size, total)
    page_rows = qr.rows[start:end]

    parts = []
    parts.append('<div id="result-panel">')

    # Header bar
    parts.append('<div class="flex justify-between items-center mb-2">')
    parts.append('<span class="text-gray-400 text-sm">%d rows</span>' % total)
    parts.append('<div class="flex gap-2">')
    parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded hover:bg-gray-600" data-on-click="@get(\'/api/export?query_id=%d&format=csv\')">CSV</button>' % query_id)
    parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded hover:bg-gray-600" data-on-click="@get(\'/api/export?query_id=%d&format=json\')">JSON</button>' % query_id)
    parts.append('</div>')
    parts.append('</div>')

    # Table
    parts.append('<div class="overflow-x-auto">')
    parts.append('<table class="w-full text-sm font-mono">')

    # Column headers with sort
    parts.append('<thead><tr>')
    for col in qr.columns:
        arrow = ""
        if col == sort_col:
            arrow = " ▲" if sort_dir == "asc" else " ▼"
        next_dir = "desc" if col == sort_col and sort_dir == "asc" else "asc"
        parts.append('<th class="text-left text-teal-400 px-2 py-1 border-b border-gray-700 cursor-pointer hover:text-teal-300" data-on-click="@get(\'/api/query/sort?query_id=%d&col=%s&dir=%s\')">%s%s</th>' % (query_id, col, next_dir, esc(col), arrow))
    parts.append('</tr></thead>')

    # Rows
    parts.append('<tbody>')
    for row in page_rows:
        parts.append('<tr class="hover:bg-gray-800">')
        for ci in range(len(qr.columns)):
            if ci < len(row.cols):
                parts.append('<td class="px-2 py-1 border-b border-gray-800">%s</td>' % render_term_cell(row.cols[ci]))
            else:
                parts.append('<td class="px-2 py-1 border-b border-gray-800 text-gray-500">—</td>')
        parts.append('</tr>')
    parts.append('</tbody>')
    parts.append('</table>')
    parts.append('</div>')

    # Pagination
    if total_pages > 1:
        parts.append('<div class="flex justify-between items-center mt-2 text-sm text-gray-400">')
        parts.append('<div>')
        if page > 0:
            parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded mr-1 hover:bg-gray-600" data-on-click="@get(\'/api/query/page?query_id=%d&page=%d&size=%d\')">◀</button>' % (query_id, page - 1, page_size))
        parts.append('Page %d / %d' % (page + 1, total_pages))
        if page < total_pages - 1:
            parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded ml-1 hover:bg-gray-600" data-on-click="@get(\'/api/query/page?query_id=%d&page=%d&size=%d\')">▶</button>' % (query_id, page + 1, page_size))
        parts.append('</div>')
        parts.append('<div>Rows %d–%d of %d</div>' % (start + 1, end, total))
        parts.append('</div>')

    # Chart config
    from prologify.server.views.charts import render_chart_config
    parts.append(render_chart_config(qr.columns, query_id))

    parts.append('</div>')
    return "\n".join(parts)


def render_flash(message, flash_type="success"):
    """Render a flash message that auto-removes after 3 seconds."""
    color = "bg-green-800 text-green-200" if flash_type == "success" else "bg-red-800 text-red-200"
    return '<div id="flash" class="%s px-4 py-2 rounded text-sm mb-2" data-on-load="setTimeout(() => document.getElementById(\'flash\')?.remove(), 3000)">%s</div>' % (color, esc(message))


def render_breadcrumb(dotted_path):
    """Render a clickable breadcrumb for a dotted path."""
    if not dotted_path:
        return '<div id="breadcrumb" class="text-sm text-gray-500 mb-2">(select a mount)</div>'
    parts = dotted_path.split(".")
    crumbs = []
    for i in range(len(parts)):
        partial = ".".join(parts[:i + 1])
        crumbs.append('<span class="text-teal-400 cursor-pointer hover:underline" data-on-click="@get(\'/api/list?path=%s\')">%s</span>' % (partial, esc(parts[i])))
    return '<div id="breadcrumb" class="text-sm mb-2">%s</div>' % '<span class="text-gray-600">.</span>'.join(crumbs)


def render_error(message):
    """Render an error message in the detail panel."""
    return '<div id="detail-panel"><div class="text-red-400 text-sm">%s</div></div>' % esc(message)
