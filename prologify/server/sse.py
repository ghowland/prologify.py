# server/sse.py
# SSE response helpers for Datastar v1.0.5.
# Produces text/event-stream formatted events.
# Works without datastar-py installed.

import json


def patch_elements(html, merge_mode="outer"):
    """Create a datastar-patch-elements SSE event.
    Datastar v1.0.5 format:
      event: datastar-patch-elements
      data: mode outer
      data: elements <html on single line>
    Default mode is 'outer' per Datastar v1.0.5 spec.
    Other modes: inner, replace, prepend, append, before, after, remove.
    """
    flat = " ".join(html.split())
    lines = []
    lines.append("event: datastar-patch-elements")
    if merge_mode != "outer":
        lines.append("data: mode %s" % merge_mode)
    lines.append("data: elements %s" % flat)
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def patch_signals(signals_dict):
    """Create a datastar-patch-signals SSE event."""
    lines = []
    lines.append("event: datastar-patch-signals")
    lines.append("data: signals %s" % json.dumps(signals_dict))
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def execute_script(js_code):
    """Execute JavaScript on the client via Datastar v1.0.5.
    Appends a script tag to body using patch-elements.
    The data-effect attribute removes the script after execution."""
    escaped = js_code.replace("</script>", "<\\/script>")
    script_html = '<script data-effect="el.remove()">%s</script>' % escaped
    flat = " ".join(script_html.split())
    lines = []
    lines.append("event: datastar-patch-elements")
    lines.append("data: mode append")
    lines.append("data: selector body")
    lines.append("data: elements %s" % flat)
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def remove_elements(css_selector):
    """Create a datastar-patch-elements remove SSE event.
    Datastar v1.0.5: mode remove with a selector line."""
    lines = []
    lines.append("event: datastar-patch-elements")
    lines.append("data: mode remove")
    lines.append("data: selector %s" % css_selector)
    lines.append("")
    lines.append("")
    return "\n".join(lines)
