# server/views/data_browser.py
# Tree view, inline edit, search rendering for the data browser.

from prologify.server.views.components import esc, path_to_id, render_vdr_cell, render_breadcrumb, render_flash
from prologify.core.types import PathNotFound
from prologify.display import format_value


def render_mount_list(mounts, available=None):
    """Render the mount list sidebar with toggle buttons for discovered mounts.
    available is a list of (name, path, is_active) from discover_available_mounts.
    Active mounts are clickable to browse. All discovered mounts have a toggle."""
    parts = []
    parts.append('<div id="mount-list">')
    parts.append('<div class="text-teal-400 text-xs font-bold mb-2 uppercase tracking-wide">Mounts</div>')

    # Render discovered mounts as toggle buttons
    if available is not None and len(available) > 0:
        for name, path, is_active in available:
            parts.append('<div class="flex items-center justify-between py-1">')
            if is_active:
                parts.append('<span class="text-teal-400 cursor-pointer hover:underline text-sm flex-1" data-on:click="@get(\'/api/list?path=%s\')">%s</span>' % (name, esc(name)))
                parts.append('<button class="text-xs px-2 py-0.5 rounded bg-teal-700 text-teal-100 hover:bg-teal-600" data-on:click="@post(\'/api/toggle-mount?name=%s&path=%s\')">on</button>' % (name, esc(path)))
            else:
                parts.append('<span class="text-gray-500 text-sm flex-1">%s</span>' % esc(name))
                parts.append('<button class="text-xs px-2 py-0.5 rounded bg-gray-700 text-gray-400 hover:bg-gray-600" data-on:click="@post(\'/api/toggle-mount?name=%s&path=%s\')">off</button>' % (name, esc(path)))
            parts.append('</div>')

    # Render any active mounts not in the discovered list (custom mounts)
    discovered_names = set()
    if available is not None:
        discovered_names = set(name for name, _p, _a in available)
    custom_mounts = sorted(n for n in mounts.keys() if n not in discovered_names)
    if len(custom_mounts) > 0:
        parts.append('<div class="mt-2 border-t border-gray-700 pt-2">')
        parts.append('<div class="text-gray-500 text-xs mb-1">Custom</div>')
        for name in custom_mounts:
            mount = mounts[name]
            mount_type = type(mount).__name__
            parts.append('<div class="flex items-center justify-between py-1 group">')
            parts.append('<span class="text-teal-400 cursor-pointer hover:underline text-sm flex-1" data-on:click="@get(\'/api/list?path=%s\')">%s</span>' % (name, esc(name)))
            parts.append('<div class="flex gap-1 items-center">')
            parts.append('<span class="text-gray-600 text-xs">%s</span>' % mount_type[:8])
            parts.append('<button class="text-xs text-red-400 hover:text-red-300" data-on:click="@post(\'/api/unmount?name=%s\')">×</button>' % name)
            parts.append('</div>')
            parts.append('</div>')
        parts.append('</div>')

    if len(mounts) == 0 and (available is None or len(available) == 0):
        parts.append('<div class="text-gray-500 text-sm">No mounts available.</div>')

    # Manual mount form at the bottom
    parts.append('<div class="mt-3 border-t border-gray-700 pt-2">')
    parts.append('<div class="text-gray-500 text-xs mb-1">Manual mount</div>')
    parts.append('<input class="w-full bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 mb-1" placeholder="name" data-bind:mountName />')
    parts.append('<input class="w-full bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 mb-1" placeholder="path" data-bind:mountPath />')
    parts.append('<button class="text-xs bg-teal-700 text-teal-100 px-2 py-1 rounded hover:bg-teal-600 w-full" data-on:click="@post(\'/api/mount\')">+ Mount</button>')
    parts.append('</div>')

    parts.append('</div>')
    return "\n".join(parts)


def render_tree_children(path, children, registry):
    """Render the children of a path as a list in the main content area."""
    parts = []
    parts.append(render_breadcrumb(path))

    parts.append('<div id="main-content">')
    parts.append(render_breadcrumb(path))

    if len(children) == 0:
        # Leaf node: show the value
        value = registry.resolve(path)
        if isinstance(value, PathNotFound):
            parts.append('<div class="text-gray-500 text-sm">Path not found.</div>')
        else:
            parts.append(render_leaf_detail(path, value))
    else:
        # List children
        parts.append('<div class="grid grid-cols-1 gap-0">')
        for child in children:
            child_path = "%s.%s" % (path, child) if path else child
            child_id = path_to_id(child_path)
            # Probe if this child has children (is a branch) or is a leaf
            sub_children = registry.list_children(child_path)
            if len(sub_children) > 0:
                # Branch node
                parts.append('<div id="node-%s" class="flex items-center py-1 px-2 hover:bg-gray-800 rounded cursor-pointer" data-on:click="@get(\'/api/list?path=%s\')">' % (child_id, child_path))
                parts.append('<span class="text-gray-500 mr-2 text-xs">▶</span>')
                parts.append('<span class="text-green-300 text-sm">%s</span>' % esc(child))
                parts.append('<span class="text-gray-600 text-xs ml-2">(%d)</span>' % len(sub_children))
                parts.append('</div>')
            else:
                # Leaf node: show value inline
                value = registry.resolve(child_path)
                if isinstance(value, PathNotFound):
                    parts.append('<div class="flex items-center py-1 px-2">')
                    parts.append('<span class="text-gray-500 mr-2 text-xs">●</span>')
                    parts.append('<span class="text-green-300 text-sm">%s</span>' % esc(child))
                    parts.append('<span class="text-gray-500 text-xs ml-2">(not found)</span>')
                    parts.append('</div>')
                else:
                    value_html = _format_inline_value(value)
                    parts.append('<div class="flex items-center py-1 px-2 hover:bg-gray-800 rounded group">')
                    parts.append('<span class="text-gray-500 mr-2 text-xs">●</span>')
                    parts.append('<span class="text-green-300 text-sm mr-3">%s</span>' % esc(child))
                    parts.append('<span class="text-sm">%s</span>' % value_html)
                    parts.append('<button class="text-xs text-gray-600 hover:text-teal-400 ml-auto opacity-0 group-hover:opacity-100" data-on:click="@get(\'/api/edit-form?path=%s\')">edit</button>' % child_path)
                    parts.append('</div>')
        parts.append('</div>')

    parts.append('</div>')
    return "\n".join(parts)


def render_leaf_detail(path, value):
    """Render a detailed view of a leaf value."""
    parts = []
    parts.append('<div id="detail-panel" class="mt-2">')
    parts.append('<div class="text-teal-400 text-sm font-bold mb-2">%s</div>' % esc(path))

    if isinstance(value, dict) and "v" in value and "d" in value:
        v = value["v"]
        d = value["d"]
        r = value.get("r", 0)
        d_safe = d if d != 0 else 1
        f = v / d_safe
        parts.append('<table class="text-sm">')
        parts.append('<tr><td class="text-gray-400 pr-4">Value</td><td class="text-purple-300">[%s, %s, %s]</td></tr>' % (v, d, r))
        parts.append('<tr><td class="text-gray-400 pr-4">Float</td><td class="text-orange-300">%s</td></tr>' % f)
        parts.append('<tr><td class="text-gray-400 pr-4">V</td><td>%s</td></tr>' % v)
        parts.append('<tr><td class="text-gray-400 pr-4">D</td><td>%s</td></tr>' % d)
        parts.append('<tr><td class="text-gray-400 pr-4">R</td><td>%s</td></tr>' % r)
        parts.append('</table>')
    else:
        parts.append('<div class="text-sm">%s</div>' % esc(format_value(value)))

    # Edit button
    parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded mt-2 hover:bg-gray-600" data-on:click="@get(\'/api/edit-form?path=%s\')">Edit</button>' % path)

    parts.append('</div>')
    return "\n".join(parts)


def render_edit_form(path, current_value):
    """Render an inline edit form for a value."""
    display = ""
    if isinstance(current_value, dict) and "v" in current_value and "d" in current_value:
        display = "(%s, %s)" % (current_value["v"], current_value["d"])
    else:
        display = str(current_value) if current_value is not None else ""

    elem_id = "edit-%s" % path_to_id(path)
    parts = []
    parts.append('<div id="detail-panel">')
    parts.append('<div class="text-teal-400 text-sm font-bold mb-2">Edit: %s</div>' % esc(path))
    parts.append('<form id="%s" data-on:submit__prevent="@post(\'/api/set\')">' % elem_id)
    parts.append('<input type="hidden" name="path" value="%s" />' % esc(path))
    parts.append('<input class="w-full bg-gray-900 text-gray-300 text-sm border border-gray-700 rounded px-2 py-1 mb-2 font-mono" name="value" value="%s" data-bind="editValue" />' % esc(display))
    parts.append('<div class="flex gap-2">')
    parts.append('<button type="submit" class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600">Save</button>')
    parts.append('<button type="button" class="text-xs bg-gray-700 text-gray-300 px-3 py-1 rounded hover:bg-gray-600" data-on:click="@get(\'/api/inspect?path=%s\')">Cancel</button>' % path)
    parts.append('</div>')
    parts.append('</form>')
    parts.append('</div>')
    return "\n".join(parts)


def render_data_search_results(query, results):
    """Render search results across all mounts."""
    parts = []
    parts.append('<div id="main-content">')
    parts.append('<div class="text-gray-400 text-sm mb-2">Search: "%s" (%d results)</div>' % (esc(query), len(results)))

    for path, value in results:
        value_html = _format_inline_value(value)
        parts.append('<div class="flex items-center py-1 px-2 hover:bg-gray-800 rounded cursor-pointer" data-on:click="@get(\'/api/list?path=%s\')">' % path)
        parts.append('<span class="text-teal-400 text-sm mr-3">%s</span>' % esc(path))
        parts.append('<span class="text-sm">%s</span>' % value_html)
        parts.append('</div>')

    if len(results) == 0:
        parts.append('<div class="text-gray-500 text-sm">No matches found.</div>')

    parts.append('</div>')
    return "\n".join(parts)


def _format_inline_value(value):
    """Format a value for inline display in the tree."""
    if isinstance(value, dict) and "v" in value and "d" in value:
        return render_vdr_cell(value)
    if isinstance(value, bool):
        return '<span class="text-orange-300">%s</span>' % ("true" if value else "false")
    if isinstance(value, int) or isinstance(value, float):
        return '<span class="text-orange-300">%s</span>' % value
    if isinstance(value, str):
        return '<span class="text-green-300">%s</span>' % esc(value)
    if isinstance(value, list):
        return '<span class="text-gray-500">[%d items]</span>' % len(value)
    if isinstance(value, dict):
        return '<span class="text-gray-500">{%d keys}</span>' % len(value)
    return '<span class="text-gray-500">%s</span>' % esc(str(value))
