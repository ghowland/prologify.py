# server/views/layout.py
# Main page HTML template with Datastar + Tailwind + ECharts.

from prologify.server.views.components import esc


def render_page(use_cdn=True):
    """Return the complete HTML document string."""
    if use_cdn:
        datastar_src = "https://cdn.jsdelivr.net/gh/starfederation/datastar@v1.0.5/bundles/datastar.js"
        echarts_src = "https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"
        tailwind_block = '<script src="https://cdn.tailwindcss.com"></script>\n<script>\ntailwind.config = { theme: { extend: { fontFamily: { mono: [\'\"JetBrains Mono\"\', \'\"Fira Code\"\', \'Consolas\', \'monospace\'] } } } }\n</script>'
    else:
        datastar_src = "/static/datastar.js"
        echarts_src = "/static/echarts.min.js"
        tailwind_block = '<link rel="stylesheet" href="/static/styles.css" />'

    return """<!DOCTYPE html>
<html lang="en" class="h-full">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>prologify</title>
<style>
/* Fallback base styles when Tailwind is unavailable */
html, body { margin: 0; padding: 0; }
body { font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; font-size: 14px; }
</style>
%(tailwind_block)s
<script type="module" src="%(datastar_src)s"></script>
<script src="%(echarts_src)s"></script>
</head>
<body class="h-full bg-gray-950 text-gray-200 font-mono text-sm"
      data-signals:navSection="'data'"
      data-signals:mountName="''"
      data-signals:mountPath="''"
      data-signals:editValue="''"
      data-signals:plfInput="''"
      data-signals:helpQuery="''">

<div class="h-full flex flex-col">

  <!-- Top bar -->
  <div id="top-bar" class="flex items-center justify-between px-4 py-2 bg-gray-900 border-b border-gray-800">
    <span class="text-teal-400 font-bold text-base tracking-wide">prologify</span>
    <div class="flex items-center gap-3">
      <span id="status-indicator" class="text-gray-500 text-xs">ready</span>
    </div>
  </div>

  <!-- Main layout -->
  <div class="flex flex-1 overflow-hidden">

    <!-- Left sidebar -->
    <div class="w-56 flex flex-col border-r border-gray-800 bg-gray-900">

      <!-- Navigation -->
      <div id="nav-panel" class="p-3 border-b border-gray-800">
        <div class="text-xs text-gray-500 font-bold uppercase tracking-wide mb-2">Navigation</div>
        <div class="flex flex-col gap-1">
          <button class="text-left text-sm px-2 py-1 rounded hover:bg-gray-800 text-teal-400"
                  data-on:click="@get('/api/nav?section=data')">Data</button>
          <button class="text-left text-sm px-2 py-1 rounded hover:bg-gray-800 text-gray-300"
                  data-on:click="@get('/api/nav?section=query')">Query</button>
          <button class="text-left text-sm px-2 py-1 rounded hover:bg-gray-800 text-gray-300"
                  data-on:click="@get('/api/nav?section=experiments')">Experiments</button>
          <button class="text-left text-sm px-2 py-1 rounded hover:bg-gray-800 text-gray-300"
                  data-on:click="@get('/api/nav?section=functions')">Functions</button>
          <button class="text-left text-sm px-2 py-1 rounded hover:bg-gray-800 text-gray-300"
                  data-on:click="@get('/api/nav?section=help')">Help</button>
        </div>
      </div>

      <!-- Mount list -->
      <div class="flex-1 p-3 overflow-y-auto">
        <div id="mount-list" class="text-sm text-gray-500">Loading...</div>
      </div>

    </div>

    <!-- Right content area -->
    <div class="flex-1 flex flex-col overflow-hidden">

      <!-- Main content -->
      <div class="flex-1 overflow-y-auto p-4">
        <div id="flash"></div>
        <div id="main-content">
          <div class="text-gray-500">Select a mount or section to get started.</div>
        </div>
      </div>

      <!-- Detail / output panel -->
      <div class="border-t border-gray-800 overflow-y-auto" style="max-height: 50vh;">
        <div class="p-4">
          <div id="detail-panel"></div>
          <div id="result-panel"></div>
          <div id="chart-container" style="width: 100%%; height: 300px; display: none;"></div>
        </div>
      </div>

    </div>
  </div>

  <!-- PLF input bar -->
  <div id="plf-bar" class="border-t border-gray-800 bg-gray-900 p-3">
    <div class="flex gap-2 items-start">
      <div class="flex-1">
        <textarea id="plf-input"
                  class="w-full bg-gray-950 text-gray-200 border border-gray-700 rounded px-3 py-2 font-mono text-sm resize-none focus:outline-none focus:border-teal-500"
                  rows="2"
                  placeholder="?- sm.particles.Name.charge(Q)."
                  data-bind="plfInput"
                  data-on-keydown="if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); document.getElementById('plf-run-btn').click(); }"></textarea>
      </div>
      <button id="plf-run-btn"
              class="bg-teal-600 text-white px-4 py-2 rounded hover:bg-teal-500 text-sm font-bold"
              data-on:click="@post('/api/query')">Run ▶</button>
    </div>
  </div>

</div>

<!-- Initial load: fetch mount list and discover available mounts -->
<div data-init="@get('/api/mounts')"></div>

</body>
</html>""" % {
        "tailwind_block": tailwind_block,
        "datastar_src": datastar_src,
        "echarts_src": echarts_src,
    }

