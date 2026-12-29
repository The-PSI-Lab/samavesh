(function () {
  "use strict";

  var KEY = "samavesh-theme";

  function getTheme() {
    return document.documentElement.getAttribute("data-theme") || "dark";
  }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(KEY, theme);
    } catch (e) {}
    updateIcon(theme);
  }

  function updateIcon(theme) {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    btn.setAttribute("aria-label", theme === "light" ? "Switch to dark mode" : "Switch to light mode");
  }

  function injectToggle() {
    if (document.getElementById("theme-toggle")) return;

    var btn = document.createElement("button");
    btn.id = "theme-toggle";
    btn.className = "theme-toggle";
    btn.type = "button";
    btn.innerHTML =
      '<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>' +
      '<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>';
    btn.addEventListener("click", function () {
      setTheme(getTheme() === "light" ? "dark" : "light");
    });
    document.body.appendChild(btn);
    updateIcon(getTheme());
  }

  function fmtMoney(v, sym) {
    if (v === null || v === undefined) return "N/A";
    return (sym || "$") + Math.round(v).toLocaleString();
  }

  function onEquipmentPages() {
    var p = location.pathname;
    return p === "/equipment" || p === "/combined-results" ||
      p.indexOf("/equipment-edit") === 0 ||
      p.indexOf("/analysis") === 0 || p.indexOf("/hx/") === 0 ||
      p.indexOf("/pump/") === 0 || p.indexOf("/valve/") === 0;
  }

  function injectDashboard() {
    if (document.getElementById("eq-dash")) return;
    if (!onEquipmentPages()) return;
    fetch("/equipment-list")
      .then(function (r) { return r.json(); })
      .then(function (items) {
        var aside = document.createElement("aside");
        aside.id = "eq-dash";
        var html = '<div class="dash-title">PROJECT EQUIPMENT</div>';
        if (!items.length) {
          html += '<div class="dash-empty">No equipment added yet.<br>Run TEA on any equipment to add it here.</div>';
        } else {
          items.forEach(function (e, idx) {
            var parts = [];
            if (e.tci > 0) parts.push("TCI " + fmtMoney(e.tci, e.symbol));
            if (e.npv != null) parts.push("NPV " + fmtMoney(e.npv, e.symbol));
            var sub = parts.length ? parts.join(" &middot; ") : "Pending &mdash; run TEA";
            html += '<a class="dash-item" href="/equipment-edit/' + idx + '">' +
              '<div class="dash-item-top"><span class="dash-tag">' + escapeHtml(e.tag) + '</span>' +
              '<span class="dash-name">' + escapeHtml(e.name) + '</span></div>' +
              '<div class="dash-item-sub">' + sub + '</div>' +
              '</a>';
          });
        }
        html += '<a class="dash-combined" href="/combined-results">Combined Results &rarr;</a>' +
          '<form method="POST" action="/equipment-list/clear" onsubmit="return confirm(\'Clear all added equipment?\')">' +
          '<button type="submit" class="dash-clear"' + (items.length ? "" : " disabled") + '>Clear All</button></form>';
        aside.innerHTML = html;
        document.body.appendChild(aside);
        document.body.classList.add("dash-open");
      })
      .catch(function () {});
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function boot() {
    injectToggle();
    injectDashboard();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
