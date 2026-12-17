# plf/help_system.py
# Help command dispatch, lazy loading, search, formatting.
# All help data is in Python modules under prologify.plf.help_data.

import sys
import importlib


_index = None
_module_cache = {}
_entry_cache = {}


def _load_index():
    """Load the help index. Cached after first call."""
    global _index
    if _index is not None:
        return _index
    mod = importlib.import_module("prologify.plf.help_data.index")
    _index = mod.DATA
    return _index


def _load_help_module(module_name):
    """Load one help data module. Cached after first call."""
    if module_name in _module_cache:
        return _module_cache[module_name]
    try:
        mod = importlib.import_module("prologify.plf.help_data.%s" % module_name)
        data = mod.DATA
        _module_cache[module_name] = data
        for entry in data.get("entries", []):
            name = entry.get("name", "")
            if name:
                _entry_cache[name] = entry
        return data
    except ImportError as e:
        sys.stderr.write("Help: cannot load module %s: %s\n" % (module_name, e))
        return None


def _ensure_all_loaded():
    """Load all help modules. Used for search."""
    index = _load_index()
    for cat in index.get("categories", []):
        for module_name in cat.get("modules", []):
            _load_help_module(module_name)


def lookup(name):
    """Look up a help entry by name. Returns the entry dict or None."""
    # Check cache first
    if name in _entry_cache:
        return _entry_cache[name]

    # Load all modules and try again
    _ensure_all_loaded()
    return _entry_cache.get(name, None)


def list_category(category_name):
    """List entries in a category.
    Returns a list of (subcategory_title, [entry_names]) tuples."""
    index = _load_index()
    results = []
    for cat in index.get("categories", []):
        if cat["name"] == category_name:
            for module_name in cat.get("modules", []):
                data = _load_help_module(module_name)
                if data is not None:
                    names = [e["name"] for e in data.get("entries", [])]
                    results.append((data.get("title", module_name), names))
    return results


def list_top():
    """List top-level categories.
    Returns a list of (name, title) tuples."""
    index = _load_index()
    return [(cat["name"], cat["title"]) for cat in index.get("categories", [])]


def search(keyword):
    """Search all help entries for a keyword.
    Returns a list of (name, title, category) tuples."""
    _ensure_all_loaded()
    keyword_lower = keyword.lower()
    matches = []
    seen = set()
    for name, entry in _entry_cache.items():
        if name in seen:
            continue
        title = entry.get("title", "")
        desc = entry.get("description", "")
        cat = entry.get("category", "")
        if (keyword_lower in name.lower()
                or keyword_lower in title.lower()
                or keyword_lower in desc.lower()):
            matches.append((name, title, cat))
            seen.add(name)
    return matches


def format_entry(entry):
    """Format one help entry for display. Returns a string."""
    lines = []
    lines.append("")
    lines.append("  %s -- %s" % (entry.get("name", "?"), entry.get("title", "")))
    cat = entry.get("category", "")
    if cat:
        lines.append("  Category: %s" % cat)
    lines.append("")

    syntax = entry.get("syntax", "")
    if syntax:
        lines.append("  Syntax:")
        lines.append("    %s" % syntax)
        lines.append("")

    desc = entry.get("description", "")
    if desc:
        # Wrap at ~72 chars
        words = desc.split()
        current = "  "
        for w in words:
            if len(current) + len(w) + 1 > 72:
                lines.append(current)
                current = "  " + w
            else:
                if len(current) > 2:
                    current += " "
                current += w
        if len(current) > 2:
            lines.append(current)
        lines.append("")

    args_list = entry.get("args", [])
    if len(args_list) > 0:
        lines.append("  Arguments:")
        for a in args_list:
            default = a.get("default", None)
            d_str = a.get("desc", "")
            if default is not None:
                d_str += " (default: %s)" % default
            lines.append("    %-12s : %-8s  %s" % (a.get("name", ""), a.get("type", ""), d_str))
        lines.append("")

    ret = entry.get("returns", None)
    if ret is not None:
        lines.append("  Returns:")
        lines.append("    %-8s  %s" % (ret.get("type", ""), ret.get("desc", "")))
        lines.append("")

    examples = entry.get("examples", [])
    if len(examples) > 0:
        lines.append("  Examples:")
        for ex in examples:
            line = "    %s" % ex.get("input", "")
            out = ex.get("output", "")
            if out:
                line += "  ->  %s" % out
            lines.append(line)
            note = ex.get("note", "")
            if note:
                lines.append("      %s" % note)
        lines.append("")

    notes = entry.get("notes", "")
    if notes:
        lines.append("  Notes:")
        lines.append("    %s" % notes)
        lines.append("")

    related = entry.get("related", [])
    if len(related) > 0:
        lines.append("  See also: %s" % ", ".join([":help %s" % r for r in related]))
        lines.append("")

    return "\n".join(lines)


def format_category(category_name, subcategories):
    """Format a category listing. Returns a string."""
    lines = []
    lines.append("")
    lines.append("  %s" % category_name)
    lines.append("")
    for title, names in subcategories:
        lines.append("  %s:" % title)
        # Format names in columns
        row = "    "
        for n in names:
            if len(row) + len(n) + 2 > 72:
                lines.append(row)
                row = "    " + n
            else:
                if len(row) > 4:
                    row += ", "
                row += n
        if len(row) > 4:
            lines.append(row)
        lines.append("")
    return "\n".join(lines)


def format_search_results(matches):
    """Format search results. Returns a string."""
    lines = []
    lines.append("")
    for name, title, cat in matches:
        cat_str = "(%s)" % cat if cat else ""
        lines.append("  %-20s  %s  %s" % (name, title, cat_str))
    lines.append("")
    return "\n".join(lines)


def auto_generate_from_registration(reg):
    """Create a minimal help entry from a stdlib registration entry.
    Returns an entry dict."""
    entry = {
        "name": reg.get("plf_name", ""),
        "title": "%s function" % reg.get("plf_name", ""),
        "category": reg.get("category", ""),
        "args": reg.get("args_in", []),
    }
    out_list = reg.get("args_out", [])
    if len(out_list) > 0:
        entry["returns"] = out_list[0]

    # Build syntax string
    args_in = reg.get("args_in", [])
    args_out = reg.get("args_out", [])
    in_names = [a.get("name", "?") for a in args_in]
    if len(args_out) > 0:
        entry["syntax"] = "%s = %s(%s)" % (
            args_out[0].get("name", "Result"),
            reg.get("plf_name", "fn"),
            ", ".join(in_names),
        )
    else:
        entry["syntax"] = "%s(%s)" % (reg.get("plf_name", "fn"), ", ".join(in_names))

    return entry
