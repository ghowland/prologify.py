# server/views/experiments.py
# Experiment list, detail, create form rendering.

from prologify.server.views.components import esc, render_vdr_cell, render_flash


def render_experiment_list(experiment_mount):
    """Render the experiment list view."""
    if experiment_mount is None:
        return """<div id="main-content">
<div class="text-gray-500 text-sm mb-2">No experiment directory mounted.</div>
<div class="border border-gray-700 rounded p-3">
  <div class="text-xs text-gray-400 mb-2">Mount Experiments</div>
  <input class="w-full bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 mb-1"
         placeholder="experiments" data-bind="expMountPath" />
  <button class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600"
          data-on:click="@post('/api/experiment/mount')">Mount</button>
</div>
</div>"""

    names = experiment_mount._list_experiments()
    parts = []
    parts.append('<div id="main-content">')
    parts.append('<div class="flex justify-between items-center mb-3">')
    parts.append('<div class="text-teal-400 text-sm font-bold">Experiments</div>')
    parts.append('<button class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600" data-on:click="@get(\'/api/experiment/create-form\')">+ Create New</button>')
    parts.append('</div>')

    if len(names) == 0:
        parts.append('<div class="text-gray-500 text-sm">No experiments found.</div>')
    else:
        for name in names:
            status = experiment_mount._experiment_status(name)
            status_color = {"done": "text-green-400", "stale": "text-yellow-400", "pending": "text-gray-500"}.get(status, "text-gray-500")
            input_data = experiment_mount._load_input(name)
            desc = ""
            if input_data is not None:
                desc = input_data.get("metadata", {}).get("description", "")

            parts.append('<div class="flex items-center py-2 px-3 hover:bg-gray-800 rounded group cursor-pointer" data-on:click="@get(\'/api/experiment/detail?name=%s\')">' % name)
            parts.append('<span class="text-teal-300 text-sm mr-3">%s</span>' % esc(name))
            parts.append('<span class="%s text-xs mr-3">[%s]</span>' % (status_color, status))
            parts.append('<span class="text-gray-500 text-xs flex-1 truncate">%s</span>' % esc(desc))
            parts.append('<button class="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded hover:bg-gray-600 opacity-0 group-hover:opacity-100" data-on:click.stop="@post(\'/api/experiment/run?name=%s\')">Run</button>' % name)
            parts.append('</div>')

    parts.append('</div>')
    return "\n".join(parts)


def render_experiment_detail(name, input_data, output_data, status):
    """Render the experiment detail view."""
    status_color = {"done": "text-green-400", "stale": "text-yellow-400", "pending": "text-gray-500"}.get(status, "text-gray-500")
    meta = input_data.get("metadata", {}) if input_data else {}
    data_section = input_data.get("data", {}) if input_data else {}
    import_section = input_data.get("import", {}) if input_data else {}
    results = output_data.get("results", {}) if output_data else {}
    out_meta = output_data.get("metadata", {}) if output_data else {}

    parts = []
    parts.append('<div id="main-content">')

    # Header
    parts.append('<div class="flex items-center gap-3 mb-3">')
    parts.append('<button class="text-xs text-gray-400 hover:text-teal-400" data-on:click="@get(\'/api/nav?section=experiments\')">← back</button>')
    parts.append('<span class="text-teal-400 font-bold">%s</span>' % esc(name))
    parts.append('<span class="%s text-xs">[%s]</span>' % (status_color, status))
    parts.append('<button class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600 ml-auto" data-on:click="@post(\'/api/experiment/run?name=%s\')">Run ▶</button>' % name)
    parts.append('</div>')

    # Description
    desc = meta.get("description", "")
    if desc:
        parts.append('<div class="text-gray-400 text-sm mb-3">%s</div>' % esc(desc))

    # Two columns: inputs and outputs
    parts.append('<div class="grid grid-cols-2 gap-4">')

    # Inputs column
    parts.append('<div>')
    parts.append('<div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-2">Inputs</div>')
    for key in sorted(data_section.keys()):
        entry = data_section[key]
        value = entry.get("value", {})
        unit = entry.get("unit", "")
        source = entry.get("source", "")
        notes = entry.get("notes", None)

        parts.append('<div class="mb-2 py-1 px-2 hover:bg-gray-800 rounded group">')
        parts.append('<div class="flex items-center gap-2">')
        parts.append('<span class="text-green-300 text-sm">%s</span>' % esc(key))
        if unit and unit != "dimensionless":
            parts.append('<span class="text-gray-600 text-xs">[%s]</span>' % esc(unit))
        parts.append('<button class="text-xs text-gray-600 hover:text-teal-400 ml-auto opacity-0 group-hover:opacity-100" data-on:click="@get(\'/api/edit-form?path=experiment.%s.input.%s\')">edit</button>' % (name, key))
        parts.append('</div>')
        parts.append('<div class="text-sm ml-2">%s</div>' % render_vdr_cell(value))
        if source:
            parts.append('<div class="text-xs text-gray-600 ml-2">source: %s</div>' % esc(source))
        if notes:
            parts.append('<div class="text-xs text-gray-500 ml-2 italic">%s</div>' % esc(notes))
        parts.append('</div>')

    # Imports
    if len(import_section) > 0:
        parts.append('<div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-2 mt-3">Imports</div>')
        for key, spec in sorted(import_section.items()):
            if "experiment" in spec:
                parts.append('<div class="text-sm py-1 px-2"><span class="text-green-300">%s</span> <span class="text-gray-600">← experiment/%s.%s</span></div>' % (esc(key), esc(spec["experiment"]), esc(spec.get("key", ""))))
            elif spec.get("source") == "vdr":
                parts.append('<div class="text-sm py-1 px-2"><span class="text-green-300">%s</span> <span class="text-gray-600">← vdr-math/%s</span></div>' % (esc(key), esc(spec.get("key", ""))))
    parts.append('</div>')

    # Outputs column
    parts.append('<div>')
    parts.append('<div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-2">Outputs</div>')
    if len(results) == 0:
        parts.append('<div class="text-gray-500 text-sm">Not run yet.</div>')
    else:
        for key in sorted(results.keys()):
            entry = results[key]
            value = entry.get("value", {})
            notes = entry.get("notes", None)
            prov = entry.get("provenance", [])

            parts.append('<div class="mb-2 py-1 px-2">')
            parts.append('<div class="text-purple-300 text-sm">%s</div>' % esc(key))
            parts.append('<div class="text-sm ml-2">%s</div>' % render_vdr_cell(value))
            if notes:
                parts.append('<div class="text-xs text-gray-500 ml-2 italic">%s</div>' % esc(notes))
            if len(prov) > 0:
                prov_text = ", ".join(["%s (%s)" % (p.get("key", ""), p.get("citation", "")) for p in prov])
                parts.append('<div class="text-xs text-gray-600 ml-2">provenance: %s</div>' % esc(prov_text))
            parts.append('</div>')
    parts.append('</div>')

    parts.append('</div>')  # end grid

    # Footer: metadata
    if out_meta:
        ran_at = out_meta.get("ran_at", "")
        duration = out_meta.get("duration_ms", 0)
        parts.append('<div class="mt-3 pt-2 border-t border-gray-800 text-xs text-gray-600">')
        if ran_at:
            parts.append('Ran: %s · %d ms' % (esc(ran_at), duration))
        parts.append('</div>')

    # Dependencies
    deps = meta.get("dependencies", [])
    if len(deps) > 0:
        parts.append('<div class="text-xs text-gray-600 mt-1">Dependencies: %s</div>' % ", ".join(esc(d) for d in deps))

    parts.append('</div>')
    return "\n".join(parts)


def render_create_form():
    """Render the experiment creation form."""
    return """<div id="main-content">
<div class="flex items-center gap-3 mb-3">
  <button class="text-xs text-gray-400 hover:text-teal-400" data-on:click="@get('/api/nav?section=experiments')">← back</button>
  <span class="text-teal-400 font-bold">Create Experiment</span>
</div>
<div class="border border-gray-700 rounded p-4 max-w-lg"
     data-signals='{"expName": "", "expDesc": "", "expType": "plf"}'>
  <div class="mb-3">
    <label class="text-xs text-gray-400 block mb-1">Name</label>
    <input class="w-full bg-gray-900 text-gray-300 text-sm border border-gray-700 rounded px-2 py-1 font-mono"
           data-bind="expName" placeholder="my_experiment" />
  </div>
  <div class="mb-3">
    <label class="text-xs text-gray-400 block mb-1">Description</label>
    <input class="w-full bg-gray-900 text-gray-300 text-sm border border-gray-700 rounded px-2 py-1"
           data-bind="expDesc" placeholder="What this experiment computes" />
  </div>
  <div class="mb-3">
    <label class="text-xs text-gray-400 block mb-1">Type</label>
    <div class="flex gap-4">
      <label class="text-sm text-gray-300"><input type="radio" name="expType" value="plf" data-bind="expType" checked /> PLF</label>
      <label class="text-sm text-gray-300"><input type="radio" name="expType" value="python" data-bind="expType" /> Python</label>
    </div>
  </div>
  <div class="flex gap-2">
    <button class="bg-teal-600 text-white px-4 py-1 rounded hover:bg-teal-500 text-sm"
            data-on:click="@post('/api/experiment/create')">Create</button>
    <button class="bg-gray-700 text-gray-300 px-3 py-1 rounded hover:bg-gray-600 text-sm"
            data-on:click="@get('/api/nav?section=experiments')">Cancel</button>
  </div>
</div>
</div>"""


def render_run_progress(name, message):
    """Render a progress update during experiment run."""
    return '<div id="exp-progress" class="text-xs text-gray-400 mt-1">%s: %s</div>' % (esc(name), esc(message))
