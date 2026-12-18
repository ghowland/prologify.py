# server/views/query.py
# Query builder, PLF editor, result table, explain output rendering.

from prologify.server.views.components import esc, path_to_id


def render_query_view(mounts):
    """Render the query view with text and builder tabs."""
    mount_names = sorted(mounts.keys())
    mount_options = "".join('<option value="%s">%s</option>' % (esc(n), esc(n)) for n in mount_names)

    return """<div id="main-content">
<div class="flex gap-2 mb-3">
  <button class="text-xs px-3 py-1 rounded bg-teal-700 text-teal-100" id="tab-text"
          data-on:click="document.getElementById('query-text').style.display='block'; document.getElementById('query-builder').style.display='none'; this.className='text-xs px-3 py-1 rounded bg-teal-700 text-teal-100'; document.getElementById('tab-builder').className='text-xs px-3 py-1 rounded bg-gray-700 text-gray-300';">Text</button>
  <button class="text-xs px-3 py-1 rounded bg-gray-700 text-gray-300" id="tab-builder"
          data-on:click="document.getElementById('query-text').style.display='none'; document.getElementById('query-builder').style.display='block'; this.className='text-xs px-3 py-1 rounded bg-teal-700 text-teal-100'; document.getElementById('tab-text').className='text-xs px-3 py-1 rounded bg-gray-700 text-gray-300';">Builder</button>
  <div class="flex-1"></div>
  <button class="text-xs px-3 py-1 rounded bg-gray-700 text-gray-300 hover:bg-gray-600"
          data-on:click="@post('/api/explain')">Explain</button>
</div>

<!-- Text mode -->
<div id="query-text">
  <textarea id="query-textarea"
            class="w-full bg-gray-950 text-gray-200 border border-gray-700 rounded px-3 py-2 font-mono text-sm resize-y focus:outline-none focus:border-teal-500"
            rows="4"
            placeholder="?- sm.particles.Name.charge(Q), Q > (1, 3)."
            data-bind="queryText"></textarea>
  <div class="flex gap-2 mt-2">
    <button class="bg-teal-600 text-white px-4 py-1 rounded hover:bg-teal-500 text-sm font-bold"
            data-on:click="@post('/api/query')">Run ▶</button>
    <button class="bg-gray-700 text-gray-300 px-3 py-1 rounded hover:bg-gray-600 text-sm"
            data-on:click="document.getElementById('query-textarea').value='';">Clear</button>
  </div>
</div>

<!-- Builder mode -->
<div id="query-builder" style="display:none;"
     data-signals='{"builderGoals": [], "builderMount": "", "builderCollection": "", "builderField": "", "builderVar": "", "builderOp": "", "builderOpRight": ""}'>
  <div id="builder-goals" class="mb-2">
    <div class="text-gray-500 text-xs mb-1">No goals added yet.</div>
  </div>

  <div class="border border-gray-700 rounded p-3 mb-2">
    <div class="text-xs text-gray-400 mb-2">Add Goal</div>
    <div class="flex flex-wrap gap-2 items-center mb-2">
      <label class="text-xs text-gray-500">Mount:</label>
      <select class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
              data-bind="builderMount"
              data-on:change="@get('/api/builder/children?path=' + this.value)">
        <option value="">--</option>
        %(mount_options)s
      </select>

      <label class="text-xs text-gray-500">Path:</label>
      <select id="builder-collection" class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
              data-bind="builderCollection">
        <option value="">--</option>
      </select>

      <label class="text-xs text-gray-500">Var/Key:</label>
      <input class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 w-16"
             data-bind="builderVar" placeholder="X" />

      <label class="text-xs text-gray-500">Field:</label>
      <select id="builder-field" class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
              data-bind="builderField">
        <option value="">--</option>
      </select>

      <label class="text-xs text-gray-500">Leaf var:</label>
      <input class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 w-16"
             data-bind="builderLeafVar" placeholder="Q" />
    </div>

    <div class="flex gap-2 items-center mb-2">
      <label class="text-xs text-gray-500">Filter:</label>
      <select class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
              data-bind="builderOp">
        <option value="">none</option>
        <option value="==">==</option>
        <option value="!=">!=</option>
        <option value="<">&lt;</option>
        <option value="<=">&lt;=</option>
        <option value=">">&gt;</option>
        <option value=">=">&gt;=</option>
      </select>
      <input class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1 w-24"
             data-bind="builderOpRight" placeholder="(1, 3)" />
    </div>

    <button class="text-xs bg-gray-700 text-gray-300 px-3 py-1 rounded hover:bg-gray-600"
            data-on:click="@post('/api/builder/add-goal')">+ Add Goal</button>
  </div>

  <div class="flex gap-2">
    <button class="bg-teal-600 text-white px-4 py-1 rounded hover:bg-teal-500 text-sm font-bold"
            data-on:click="@post('/api/builder/run')">Run ▶</button>
    <button class="bg-gray-700 text-gray-300 px-3 py-1 rounded hover:bg-gray-600 text-sm"
            data-on:click="@post('/api/builder/to-plf')">To PLF</button>
  </div>
</div>
</div>""" % {"mount_options": mount_options}


def render_builder_children(element_id, children):
    """Render options for a builder dropdown."""
    options = '<option value="">--</option>'
    for child in children:
        options += '<option value="%s">%s</option>' % (esc(child), esc(child))
    return '<select id="%s" class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1" data-bind="%s">%s</select>' % (element_id, element_id.replace("-", ""), options)


def render_builder_goal_list(goals):
    """Render the list of goals in the builder."""
    if len(goals) == 0:
        return '<div id="builder-goals" class="mb-2"><div class="text-gray-500 text-xs">No goals added yet.</div></div>'

    parts = ['<div id="builder-goals" class="mb-2">']
    for i, goal in enumerate(goals):
        parts.append('<div class="flex items-center gap-2 py-1 px-2 bg-gray-800 rounded mb-1 text-xs">')
        parts.append('<span class="text-gray-500">%d.</span>' % (i + 1))
        parts.append('<span class="text-teal-300 font-mono">%s</span>' % esc(goal))
        parts.append('<button class="text-red-400 hover:text-red-300 ml-auto" data-on:click="@post(\'/api/builder/remove-goal?index=%d\')">×</button>' % i)
        parts.append('</div>')
    parts.append('</div>')
    return "\n".join(parts)


def render_explain_output(text):
    """Render explain command output."""
    return '<div id="result-panel"><pre class="text-sm text-gray-300 whitespace-pre-wrap font-mono">%s</pre></div>' % esc(text)
