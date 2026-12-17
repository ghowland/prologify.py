# server/ui.py
# Embedded HTML/CSS/JS for the prologify web UI.
# Single HTML page served from the root endpoint.
# No external JavaScript dependencies.


def get_ui_html():
    """Return the complete HTML page as a string."""
    return _UI_HTML


_UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>prologify</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: 'Courier New', monospace; background: #1a1a2e; color: #e0e0e0; }
.container { max-width: 1200px; margin: 0 auto; padding: 16px; }
h1 { color: #7fdbca; font-size: 20px; margin-bottom: 16px; }
.panel { background: #16213e; border: 1px solid #333; border-radius: 4px; padding: 12px; margin-bottom: 12px; }
.panel-title { color: #7fdbca; font-size: 14px; margin-bottom: 8px; }
textarea { width: 100%; height: 100px; background: #0f0f23; color: #e0e0e0; border: 1px solid #444;
  border-radius: 4px; padding: 8px; font-family: 'Courier New', monospace; font-size: 14px; resize: vertical; }
textarea:focus { outline: none; border-color: #7fdbca; }
button { background: #7fdbca; color: #1a1a2e; border: none; border-radius: 4px; padding: 8px 16px;
  font-family: 'Courier New', monospace; font-size: 14px; cursor: pointer; margin-right: 8px; margin-top: 8px; }
button:hover { background: #5fbfaa; }
button.secondary { background: #444; color: #e0e0e0; }
button.secondary:hover { background: #555; }
.result { background: #0f0f23; border: 1px solid #333; border-radius: 4px; padding: 12px;
  margin-top: 8px; white-space: pre-wrap; font-size: 13px; overflow-x: auto; max-height: 500px; overflow-y: auto; }
.result .header { color: #7fdbca; }
.result .sep { color: #444; }
.result .vdr { color: #c792ea; }
.result .num { color: #f78c6c; }
.result .atom { color: #c3e88d; }
.result .info { color: #666; }
.result .error { color: #ff5370; }
table.data { border-collapse: collapse; width: 100%; }
table.data th { text-align: left; padding: 4px 12px 4px 0; color: #7fdbca; border-bottom: 1px solid #444; font-weight: normal; }
table.data td { padding: 4px 12px 4px 0; border-bottom: 1px solid #222; }
.mount-list { list-style: none; }
.mount-list li { padding: 4px 0; display: flex; align-items: center; }
.mount-list li .name { color: #7fdbca; min-width: 120px; }
.mount-list li button { margin-left: 8px; padding: 2px 8px; font-size: 12px; }
.path-browser { margin-top: 8px; }
.path-browser .crumb { color: #7fdbca; cursor: pointer; }
.path-browser .crumb:hover { text-decoration: underline; }
.path-browser .sep { color: #444; }
.children-list { list-style: none; margin-top: 4px; }
.children-list li { padding: 2px 0; cursor: pointer; color: #c3e88d; }
.children-list li:hover { text-decoration: underline; }
.leaf-value { margin-top: 4px; padding: 8px; background: #0f0f23; border-radius: 4px; }
.history { list-style: none; }
.history li { padding: 2px 0; cursor: pointer; color: #888; font-size: 12px; }
.history li:hover { color: #e0e0e0; }
.row { display: flex; gap: 12px; }
.col { flex: 1; }
.col-narrow { flex: 0 0 300px; }
input.mount-input { background: #0f0f23; color: #e0e0e0; border: 1px solid #444; border-radius: 4px;
  padding: 4px 8px; font-family: 'Courier New', monospace; font-size: 13px; width: 100%; margin-bottom: 4px; }
input.mount-input:focus { outline: none; border-color: #7fdbca; }
</style>
</head>
<body>
<div class="container">
<h1>prologify</h1>

<div class="row">
<div class="col">

<div class="panel">
<div class="panel-title">Query (PLF syntax)</div>
<textarea id="query" placeholder="?- sm.particles.X.name(Name), sm.particles.X.charge(Charge)."></textarea>
<div>
<button onclick="runQuery()">Run</button>
<button class="secondary" onclick="clearResult()">Clear</button>
</div>
<div id="result" class="result" style="display:none"></div>
</div>

<div class="panel">
<div class="panel-title">History</div>
<ul id="history" class="history"></ul>
</div>

</div>
<div class="col-narrow">

<div class="panel">
<div class="panel-title">Mounts</div>
<ul id="mounts" class="mount-list"></ul>
<div style="margin-top: 8px;">
<input class="mount-input" id="mount-name" placeholder="mount name">
<input class="mount-input" id="mount-path" placeholder="path/to/data">
<button onclick="addMount()">Mount</button>
</div>
</div>

<div class="panel">
<div class="panel-title">Path Browser</div>
<div id="breadcrumb" class="path-browser"></div>
<ul id="children" class="children-list"></ul>
<div id="leaf" class="leaf-value" style="display:none"></div>
</div>

</div>
</div>
</div>

<script>
var history = [];
var currentPath = '';

function api(method, endpoint, body) {
  var opts = {method: method, headers: {'Content-Type': 'application/json'}};
  if (body) opts.body = JSON.stringify(body);
  return fetch(endpoint, opts).then(function(r) { return r.json(); });
}

function runQuery() {
  var q = document.getElementById('query').value.trim();
  if (!q) return;
  history.unshift(q);
  renderHistory();
  var el = document.getElementById('result');
  el.style.display = 'block';
  el.innerHTML = '<span class="info">running...</span>';
  api('POST', '/query', {query: q}).then(function(data) {
    if (data.error) {
      el.innerHTML = '<span class="error">' + esc(data.error) + '</span>';
      if (data.details) {
        data.details.forEach(function(d) { el.innerHTML += '\\n<span class="error">' + esc(d) + '</span>'; });
      }
      return;
    }
    var html = '';
    (data.results || []).forEach(function(r, ri) {
      if (ri > 0) html += '\\n';
      html += renderTable(r);
    });
    if (!data.results || data.results.length === 0) html = '<span class="info">No results.</span>';
    el.innerHTML = html;
  }).catch(function(e) {
    el.innerHTML = '<span class="error">' + esc(e.toString()) + '</span>';
  });
}

function renderTable(r) {
  if (!r.columns || r.columns.length === 0) return '<span class="info">(no columns)</span>';
  var html = '<span class="header">' + r.columns.map(esc).join('  ') + '</span>\\n';
  html += '<span class="sep">' + r.columns.map(function(c) { return '-'.repeat(Math.max(c.length, 8)); }).join('  ') + '</span>\\n';
  (r.rows || []).forEach(function(row) {
    var cells = r.columns.map(function(col) {
      var v = row[col];
      if (v === null || v === undefined) return '<span class="info">(unbound)</span>';
      if (typeof v === 'object' && v.display) return '<span class="vdr">' + esc(v.display) + '</span>';
      if (typeof v === 'number') return '<span class="num">' + v + '</span>';
      return '<span class="atom">' + esc(String(v)) + '</span>';
    });
    html += cells.join('  ') + '\\n';
  });
  html += '<span class="info">' + (r.row_count || 0) + ' rows</span>';
  return html;
}

function clearResult() { var el = document.getElementById('result'); el.style.display = 'none'; el.innerHTML = ''; }

function renderHistory() {
  var el = document.getElementById('history');
  el.innerHTML = '';
  history.slice(0, 20).forEach(function(q) {
    var li = document.createElement('li');
    li.textContent = q.length > 60 ? q.substring(0, 57) + '...' : q;
    li.onclick = function() { document.getElementById('query').value = q; };
    el.appendChild(li);
  });
}

function loadMounts() {
  api('GET', '/mounts').then(function(data) {
    var el = document.getElementById('mounts');
    el.innerHTML = '';
    (data.mounts || []).forEach(function(name) {
      var li = document.createElement('li');
      li.innerHTML = '<span class="name">' + esc(name) + '</span>';
      var btn = document.createElement('button');
      btn.className = 'secondary';
      btn.textContent = 'unmount';
      btn.onclick = function() { api('POST', '/unmount', {name: name}).then(loadMounts); };
      li.appendChild(btn);
      var browse = document.createElement('button');
      browse.className = 'secondary';
      browse.textContent = 'browse';
      browse.onclick = function() { browsePath(name); };
      li.appendChild(browse);
      el.appendChild(li);
    });
  });
}

function addMount() {
  var name = document.getElementById('mount-name').value.trim();
  var path = document.getElementById('mount-path').value.trim();
  if (!name || !path) return;
  api('POST', '/mount', {name: name, path: path}).then(function(data) {
    if (data.ok) {
      document.getElementById('mount-name').value = '';
      document.getElementById('mount-path').value = '';
      loadMounts();
    } else {
      alert(data.error || 'mount failed');
    }
  });
}

function browsePath(path) {
  currentPath = path || '';
  renderBreadcrumb();
  var leafEl = document.getElementById('leaf');
  leafEl.style.display = 'none';
  api('POST', '/list', {path: currentPath}).then(function(data) {
    var el = document.getElementById('children');
    el.innerHTML = '';
    (data.children || []).forEach(function(child) {
      var li = document.createElement('li');
      li.textContent = child;
      li.onclick = function() {
        var newPath = currentPath ? currentPath + '.' + child : child;
        browsePath(newPath);
      };
      el.appendChild(li);
    });
    if (!data.children || data.children.length === 0) {
      api('POST', '/inspect', {path: currentPath}).then(function(d) {
        if (!d.error) {
          leafEl.style.display = 'block';
          leafEl.textContent = d.display || JSON.stringify(d.value);
        }
      });
    }
  });
}

function renderBreadcrumb() {
  var el = document.getElementById('breadcrumb');
  if (!currentPath) { el.innerHTML = '<span class="info">(select a mount)</span>'; return; }
  var parts = currentPath.split('.');
  var html = '';
  for (var i = 0; i < parts.length; i++) {
    if (i > 0) html += '<span class="sep">.</span>';
    var partial = parts.slice(0, i + 1).join('.');
    html += '<span class="crumb" onclick="browsePath(\\''+partial+'\\')">'+esc(parts[i])+'</span>';
  }
  el.innerHTML = html;
}

function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

document.getElementById('query').addEventListener('keydown', function(e) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); runQuery(); }
});

loadMounts();
</script>
</body>
</html>
"""
