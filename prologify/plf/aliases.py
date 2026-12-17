# plf/aliases.py
# Greek letter alias loading and bidirectional substitution.

# Default Greek letter aliases
DEFAULT_ALIASES = {
    "\u03b1": "alpha",
    "\u03b2": "beta",
    "\u03b3": "gamma",
    "\u03b4": "delta",
    "\u03b5": "epsilon",
    "\u03b6": "zeta",
    "\u03b7": "eta",
    "\u03b8": "theta",
    "\u03bb": "lambda",
    "\u03bc": "mu",
    "\u03c0": "pi",
    "\u03c1": "rho",
    "\u03c3": "sigma",
    "\u03c4": "tau",
    "\u03c6": "phi",
    "\u03c7": "chi",
    "\u03c8": "psi",
    "\u03c9": "omega",
    "\u0394": "Delta",
    "\u03a3": "Sigma",
    "\u03a0": "Pi",
    "\u03a9": "Omega",
}


def build_alias_map(extra_aliases=None):
    """Build a bidirectional alias map.
    Returns a dict mapping each form to its counterpart."""
    result = {}
    for symbol, name in DEFAULT_ALIASES.items():
        result[symbol] = name
        result[name] = symbol
    if extra_aliases is not None:
        for key, val in extra_aliases.items():
            result[key] = val
            result[val] = key
    return result


def apply_aliases(text, alias_map):
    """Replace alias keys found in text with their values.
    Processes longest keys first to avoid partial matches."""
    keys = sorted(alias_map.keys(), key=len, reverse=True)
    for key in keys:
        if key in text:
            text = text.replace(key, alias_map[key])
    return text


def supports_unicode():
    """Check if the terminal supports Unicode output."""
    import sys
    try:
        encoding = sys.stdout.encoding
        if encoding is None:
            return False
        return encoding.lower() in ("utf-8", "utf8", "utf-16", "utf16")
    except Exception:
        return False


def display_form(name, alias_map):
    """Return the display form of a name: Unicode if supported, ASCII otherwise."""
    if not supports_unicode():
        return name
    if name in alias_map:
        candidate = alias_map[name]
        # Return the shorter form (usually the Unicode symbol)
        if len(candidate) < len(name):
            return candidate
    return name
