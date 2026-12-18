# server/sse.py
# SSE response helpers for Datastar.
# Produces text/event-stream formatted events.
# Works without datastar-py installed.

import json


def patch_elements(html, merge_mode="morph"):
    """Create a datastar-patch-elements SSE event.
    Datastar v1.0.5 format:
      event: datastar-patch-elements
      data: mode morph
      data: elements <html on single line>
    """
    flat = " ".join(html.split())
    lines = []
    lines.append("event: datastar-patch-elements")
    if merge_mode != "morph":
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
    """Create a datastar-execute-script SSE event."""
    flat = " ".join(js_code.split())
    lines = []
    lines.append("event: datastar-execute-script")
    lines.append("data: script %s" % flat)
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def remove_elements(element_id):
    """Create a datastar-patch-elements remove SSE event."""
    lines = []
    lines.append("event: datastar-patch-elements")
    lines.append("data: mode remove")
    lines.append("data: selector #%s" % element_id)
    lines.append("")
    lines.append("")
    return "\n".join(lines)
