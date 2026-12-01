(function () {
  "use strict";

  var dataEl = document.getElementById("tea-data");
  if (!dataEl) return;

  var D = JSON.parse(dataEl.textContent);
  var cur = D.currency || "";
  var grid = document.querySelector(".chart-grid");
  var status = document.getElementById("chart-status");
  var chartWidths = new WeakMap();

  function chartUnavailable() {
    grid.hidden = true;
    status.hidden = false;
    status.textContent = "Interactive charts are unavailable. The numerical results above are still available.";
  }

  function loadPlotly() {
    return new Promise(function (resolve, reject) {
      var script = document.createElement("script");
      var timeout = setTimeout(reject, 12000);
      script.src = "https://cdn.plot.ly/plotly-2.35.2.min.js";
      script.async = true;
      script.onload = function () {
        clearTimeout(timeout);
        if (window.Plotly) resolve(window.Plotly);
        else reject();
      };
      script.onerror = function () {
        clearTimeout(timeout);
        reject();
      };
      document.head.appendChild(script);
    });
  }

  var BLUE = "#1f6feb";
  var GREEN = "#1f9d6b";
  var RED = "#d1493f";
  var AMBER = "#c77f1a";
  var INK = "#1a2230";
  var GRID = "#e3e8ef";

  var FONT = { family: "ui-monospace, SFMono-Regular, Menlo, monospace", color: INK, size: 12 };

  var BASE_LAYOUT = {
    paper_bgcolor: "#ffffff",
    plot_bgcolor: "#ffffff",
    font: FONT,
    margin: { t: 44, r: 16, b: 44, l: 64 },
    title: { font: { family: "Inter, system-ui, sans-serif", size: 15, color: INK }, x: 0, xanchor: "left" }
  };

  var CONFIG = { displayModeBar: false };

  function layout(extra) {
    return Object.assign({}, BASE_LAYOUT, extra || {});
  }

  function renderCharts(plotly) {
    grid.hidden = false;
    var plots = [];
    function plot(id, traces, settings, config) {
      var chart = document.getElementById(id);
      settings.width = chart.clientWidth;
      chartWidths.set(chart, settings.width);
      plots.push(plotly.newPlot(chart, traces, settings, config));
    }

    // 1. CAPEX breakdown
    plot("chart-capex", [{
      type: "pie",
      labels: D.capex_breakdown.labels,
      values: D.capex_breakdown.values,
      hole: 0.5,
      sort: false,
      marker: { colors: [BLUE, "#7fb0f5", AMBER, GREEN] },
      textinfo: "percent",
      textposition: "inside",
      hovertemplate: "%{label}<br>" + cur + "%{value:,.0f}<extra></extra>"
    }], layout({ title: { text: "CAPEX breakdown" }, showlegend: false }), CONFIG);

    // 2. OPEX breakdown
    plot("chart-opex", [{
      type: "bar",
      x: D.opex_breakdown.labels,
      y: D.opex_breakdown.values,
      marker: { color: D.opex_breakdown.values.map(function (value) {
        return value < 0 ? RED : GREEN;
      }) },
      hovertemplate: "%{x}<br>" + cur + "%{y:,.2f}<extra></extra>"
    }], layout({
      title: { text: "Annual operating cash" },
      xaxis: {
        tickvals: D.opex_breakdown.labels,
        ticktext: ["Purchases", "Export revenue", "Maintenance"],
        tickangle: 0
      },
      yaxis: { title: cur + "/year", zerolinecolor: INK }
    }), CONFIG);

    if (!D.npv_sensitivity) return Promise.all(plots);

    // 3. Net cash flow
    var net = D.cashflow.net;
    var barColors = net.map(function (v) { return v < 0 ? RED : GREEN; });
    plot("chart-cashflow", [{
      type: "bar",
      x: D.cashflow.years,
      y: net,
      marker: { color: barColors },
      hovertemplate: "Year %{x}<br>" + cur + "%{y:,.0f}<extra></extra>"
    }], layout({
      title: { text: "Net cash flow vs year" },
      xaxis: { title: "Year", gridcolor: GRID, zeroline: false },
      yaxis: { title: cur, gridcolor: GRID, zerolinecolor: INK }
    }), CONFIG);

    // 4. Cumulative cash flow
    plot("chart-cumulative", [{
      type: "scatter",
      mode: "lines+markers",
      x: D.cashflow.years,
      y: D.cashflow.cumulative,
      line: { color: BLUE, width: 2 },
      marker: { color: BLUE, size: 5 },
      hovertemplate: "Year %{x}<br>" + cur + "%{y:,.0f}<extra></extra>"
    }], layout({
      title: { text: "Cumulative cash flow vs year" },
      xaxis: { title: "Year", gridcolor: GRID, zeroline: false },
      yaxis: { title: cur, gridcolor: GRID, zerolinecolor: INK },
      shapes: [{ type: "line", x0: D.cashflow.years[0], x1: D.cashflow.years[D.cashflow.years.length - 1],
                 y0: 0, y1: 0, line: { color: INK, width: 1, dash: "dot" } }]
    }), CONFIG);

    // 5. NPV sensitivity
    var s = D.npv_sensitivity;
    plot("chart-npv-sens", [
      {
        type: "scatter", mode: "lines+markers", name: "Purchase tariffs",
        x: s.pct_changes, y: s.utility,
        line: { color: GREEN, width: 2 },
        hovertemplate: "%{x:+d}% utility<br>NPV " + cur + "%{y:,.0f}<extra></extra>"
      },
      {
        type: "scatter", mode: "lines+markers", name: "Purchase cost",
        x: s.pct_changes, y: s.purchase,
        line: { color: BLUE, width: 2 },
        hovertemplate: "%{x:+d}% purchase<br>NPV " + cur + "%{y:,.0f}<extra></extra>"
      }
    ], layout({
      title: { text: "NPV sensitivity to drivers" },
      xaxis: { title: "Change in driver (%)", gridcolor: GRID, zeroline: true, zerolinecolor: INK },
      yaxis: { title: "NPV " + cur, gridcolor: GRID, zerolinecolor: INK },
      margin: { t: 44, r: 16, b: 74, l: 64 },
      legend: { orientation: "h", y: -0.36 }
    }), CONFIG);

    // 6. Discount-rate sensitivity
    var d = D.discount_sensitivity;
    var traces = [{
      type: "scatter", mode: "lines",
      x: d.rates, y: d.npv,
      line: { color: AMBER, width: 2 },
      hovertemplate: "%{x:.0f}% rate<br>NPV " + cur + "%{y:,.0f}<extra></extra>",
      name: "NPV"
    }];
    var shapes = [{ type: "line", x0: d.rates[0], x1: d.rates[d.rates.length - 1],
                    y0: 0, y1: 0, line: { color: INK, width: 1, dash: "dot" } }];
    if (D.irr !== null && D.irr !== undefined) {
      shapes.push({ type: "line", x0: D.irr * 100, x1: D.irr * 100,
                    yref: "paper", y0: 0, y1: 1,
                    line: { color: RED, width: 1.5, dash: "dash" } });
    }
    plot("chart-discount-sens", traces, layout({
      title: { text: "Discount-rate sensitivity" + (Number.isFinite(D.irr) ? "  (IRR " + (D.irr * 100).toFixed(1) + "%)" : "") },
      xaxis: { title: "Discount rate (%)", gridcolor: GRID, zeroline: false },
      yaxis: { title: "NPV " + cur, gridcolor: GRID, zerolinecolor: INK },
      shapes: shapes, showlegend: false
    }), CONFIG);

    return Promise.all(plots);
  }

  loadPlotly().then(function (plotly) {
    return renderCharts(plotly).then(function () {
      status.hidden = true;
      var resizing = new WeakSet();
      async function resizeChart(chart) {
        if (resizing.has(chart)) return;
        resizing.add(chart);
        try {
          var width = chart.clientWidth;
          while (width && width !== chartWidths.get(chart)) {
            await plotly.relayout(chart, { width: width });
            chartWidths.set(chart, width);
            width = chart.clientWidth;
          }
        } catch (error) {
          observer.disconnect();
          chartUnavailable();
        } finally {
          resizing.delete(chart);
        }
      }
      var observer = new ResizeObserver(function (entries) {
        entries.forEach(function (entry) { resizeChart(entry.target); });
      });
      grid.querySelectorAll(".chart-box > div").forEach(function (chart) { observer.observe(chart); });
    });
  }).catch(chartUnavailable);
})();
