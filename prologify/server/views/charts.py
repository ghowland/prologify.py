# server/views/charts.py
# Chart configuration and ECharts option generation.

import json
from prologify.server.views.components import esc
from prologify.core.enums import TermType


def render_chart_config(columns, query_id):
    """Render the chart configuration panel.
    X defaults to first column, Y defaults to second column."""
    x_options = ""
    y_options = ""
    default_x = columns[0] if len(columns) > 0 else ""
    default_y = columns[1] if len(columns) > 1 else default_x
    for c in columns:
        x_sel = " selected" if c == default_x else ""
        y_sel = " selected" if c == default_y else ""
        x_options += '<option value="%s"%s>%s</option>' % (esc(c), x_sel, esc(c))
        y_options += '<option value="%s"%s>%s</option>' % (esc(c), y_sel, esc(c))

    return """<div id="chart-config" class="border border-gray-700 rounded p-3 mb-2"
     data-signals:chartType="'bar'"
     data-signals:chartX="'%(default_x)s'"
     data-signals:chartY="'%(default_y)s'">
  <div class="text-xs text-gray-400 mb-2">Chart</div>
  <div class="flex gap-2 items-center flex-wrap">
    <label class="text-xs text-gray-500">Type:</label>
    <select class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
            data-bind:chartType>
      <option value="bar">Bar</option>
      <option value="line">Line</option>
      <option value="scatter">Scatter</option>
      <option value="pie">Pie</option>
    </select>
    <label class="text-xs text-gray-500">X:</label>
    <select class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
            data-bind:chartX>%(x_options)s</select>
    <label class="text-xs text-gray-500">Y:</label>
    <select class="bg-gray-900 text-gray-300 text-xs border border-gray-700 rounded px-2 py-1"
            data-bind:chartY>%(y_options)s</select>
    <button class="text-xs bg-teal-700 text-teal-100 px-3 py-1 rounded hover:bg-teal-600"
            data-on:click="@get('/api/chart?query_id=%(query_id)d')">Draw ▶</button>
  </div>
</div>""" % {"x_options": x_options, "y_options": y_options,
             "default_x": esc(default_x), "default_y": esc(default_y),
             "query_id": query_id}


def build_echarts_bar(labels, values, title):
    """Build an ECharts bar chart option dict."""
    return {
        "backgroundColor": "transparent",
        "title": {"text": title, "textStyle": {"color": "#9ca3af", "fontSize": 13}},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "category", "data": labels, "axisLabel": {"color": "#9ca3af", "fontSize": 10, "rotate": 30}},
        "yAxis": {"type": "value", "axisLabel": {"color": "#9ca3af"}},
        "series": [{"type": "bar", "data": values, "itemStyle": {"color": "#2dd4bf"}}],
        "grid": {"left": "10%", "right": "5%", "bottom": "20%"},
    }


def build_echarts_line(labels, values, title):
    """Build an ECharts line chart option dict."""
    return {
        "backgroundColor": "transparent",
        "title": {"text": title, "textStyle": {"color": "#9ca3af", "fontSize": 13}},
        "tooltip": {"trigger": "axis"},
        "xAxis": {"type": "category", "data": labels, "axisLabel": {"color": "#9ca3af", "fontSize": 10}},
        "yAxis": {"type": "value", "axisLabel": {"color": "#9ca3af"}},
        "series": [{"type": "line", "data": values, "lineStyle": {"color": "#2dd4bf"}, "itemStyle": {"color": "#2dd4bf"}}],
        "grid": {"left": "10%", "right": "5%", "bottom": "15%"},
    }


def build_echarts_scatter(x_values, y_values, title, x_label, y_label):
    """Build an ECharts scatter chart option dict."""
    data = []
    for i in range(min(len(x_values), len(y_values))):
        data.append([x_values[i], y_values[i]])
    return {
        "backgroundColor": "transparent",
        "title": {"text": title, "textStyle": {"color": "#9ca3af", "fontSize": 13}},
        "tooltip": {"trigger": "item"},
        "xAxis": {"type": "value", "name": x_label, "nameTextStyle": {"color": "#9ca3af"}, "axisLabel": {"color": "#9ca3af"}},
        "yAxis": {"type": "value", "name": y_label, "nameTextStyle": {"color": "#9ca3af"}, "axisLabel": {"color": "#9ca3af"}},
        "series": [{"type": "scatter", "data": data, "itemStyle": {"color": "#2dd4bf"}}],
        "grid": {"left": "12%", "right": "5%", "bottom": "15%"},
    }


def build_echarts_pie(labels, values, title):
    """Build an ECharts pie chart option dict."""
    data = []
    for i in range(len(labels)):
        data.append({"name": labels[i], "value": values[i]})
    return {
        "backgroundColor": "transparent",
        "title": {"text": title, "textStyle": {"color": "#9ca3af", "fontSize": 13}},
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
        "series": [{"type": "pie", "data": data, "radius": "60%",
                     "label": {"color": "#9ca3af"},
                     "itemStyle": {"borderColor": "#1f2937", "borderWidth": 1}}],
    }


def extract_chart_data(qr, x_col, y_col):
    """Extract labels and values from a QueryResult for charting.
    Returns (labels, values, x_values, y_values)."""
    x_idx = None
    y_idx = None
    for ci in range(len(qr.columns)):
        if qr.columns[ci] == x_col:
            x_idx = ci
        if qr.columns[ci] == y_col:
            y_idx = ci

    labels = []
    values = []
    x_values = []
    y_values = []

    for row in qr.rows:
        # X axis: use as label (string) or numeric
        if x_idx is not None and x_idx < len(row.cols):
            term = row.cols[x_idx]
            labels.append(_term_to_label(term))
            x_values.append(_term_to_float(term))

        # Y axis: use as numeric value
        if y_idx is not None and y_idx < len(row.cols):
            term = row.cols[y_idx]
            values.append(_term_to_float(term))
            y_values.append(_term_to_float(term))

    return labels, values, x_values, y_values


def _term_to_label(term):
    """Convert a Term to a chart label string."""
    if term.term_type == TermType.Atom:
        return term.atom_str
    if term.term_type == TermType.Number:
        iv = int(term.number_value)
        if float(iv) == term.number_value:
            return str(iv)
        return str(term.number_value)
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return str(term.vdr_value.to_float())
    return str(term.to_text())


def _term_to_float(term):
    """Convert a Term to a float for charting. Returns 0.0 on failure."""
    if term.term_type == TermType.Number:
        return term.number_value
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return term.vdr_value.to_float()
    return 0.0


def render_chart_script(option_dict):
    """Return JS code to render an ECharts chart.
    Reuses the existing ECharts instance if one exists on the container.
    Disposes and recreates only when needed."""
    option_json = json.dumps(option_dict)
    return """
(function() {
  var container = document.getElementById('chart-container');
  if (!container) return;
  container.style.display = 'block';
  var chart = echarts.getInstanceByDom(container);
  if (!chart) {
    chart = echarts.init(container, 'dark');
    window.addEventListener('resize', function() { chart.resize(); });
  }
  chart.setOption(%s, true);
})();
""" % option_json

