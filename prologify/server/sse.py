# server/sse.py
# SSE response helpers for Datastar.
# Produces text/event-stream formatted events.
# Works without datastar-py installed.

import json


def patch_elements(html, merge_mode="morph"):
    """Create a datastar-patch-elements SSE event.
    html must contain elements with unique IDs.
    merge_mode: 'morph' (default), 'inner', 'outer', 'prepend', 'append'."""
    lines = []
    lines.append("event: datastar-merge-fragments")
    lines.append("data: fragments %s" % html.replace("\n", "\ndata: "))
    if merge_mode != "morph":
        lines.append("data: mergeMode %s" % merge_mode)
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def patch_signals(signals_dict):
    """Create a datastar-merge-signals SSE event.
    signals_dict is a dict of signal name -> value."""
    lines = []
    lines.append("event: datastar-merge-signals")
    lines.append("data: signals %s" % json.dumps(signals_dict))
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def execute_script(js_code):
    """Create a datastar-execute-script SSE event."""
    lines = []
    lines.append("event: datastar-execute-script")
    lines.append("data: script %s" % js_code.replace("\n", "\ndata: "))
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def remove_elements(element_id):
    """Create an SSE event that removes an element by ID."""
    lines = []
    lines.append("event: datastar-remove-fragments")
    lines.append("data: selector #%s" % element_id)
    lines.append("")
    lines.append("")
    return "\n".join(lines)
