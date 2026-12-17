// The "Every stocked water" table: season views, filters, search, sorting and
// expandable stocking logs. Data comes from /<state>/waters.json (built daily).
(function () {
  var script = document.currentScript;
  var TWICE = script.dataset.twice || "";
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var fmt = function (d) { return MONTHS[+d.slice(5, 7) - 1] + " " + (+d.slice(8)) + ", " + d.slice(0, 4); };
  var num = function (n) { return n.toLocaleString("en-US"); };
  var DEFAULT_DIR = { name: "asc", town: "asc", fish: "desc", n: "desc", last: "desc" };
  // Rows shown at a time: 10 by default (Dec 7), or 25/50 from the "at a time" menu, remembered in this browser.
  var PER = [10, 25, 50], per = 10;
  try { var saved = +localStorage.getItem("sr_per"); if (PER.indexOf(saved) >= 0) per = saved; } catch (e) {}
  var D, S = { view: 0, species: -1, county: "", kind: "", q: "", limit: per, key: "last", dir: "desc", open: {} };

  // Species mark: a small fish in the species colour, same as the server-built pages (macros.html fish()).
  function dot(sp) { return '<svg class="fish" viewBox="0 0 18 9" aria-hidden="true"><path d="M1 4.5C4 .5 10 .5 13 4l4-3v7l-4-3c-3 3.5-9 3.5-12-.5z" fill="' + D.species[sp][1] + '"/></svg>'; }

  function compute() {
    var v = D.views[S.view], q = S.q.trim().toLowerCase(), out = [];
    D.waters.forEach(function (w, i) {
      // w = [name, towns, county, kind, acres, path, kids, [[sp, date, qty, size, season(, town)], ...], [counties stocked in], every town]
      if (S.county && (w[8] || [w[2]]).indexOf(S.county) < 0) return;
      if (S.kind && w[3] !== S.kind) return;
      if (q && w[0].toLowerCase().indexOf(q) < 0 && (w[9] || w[1]).toLowerCase().indexOf(q) < 0) return;
      var inView = w[7].filter(function (e) { return v.seasons.indexOf(e[4]) >= 0; });
      var ev = S.species < 0 ? inView : inView.filter(function (e) { return e[0] === S.species; });
      if (!ev.length) return;
      var fish = 0, sp = [];
      ev.forEach(function (e) { fish += e[2]; });
      inView.forEach(function (e) { if (sp.indexOf(e[0]) < 0) sp.push(e[0]); });
      out.push({ i: i, w: w, ev: ev, fish: fish, n: ev.length, last: ev[0][1], sp: sp });
    });
    var get = { name: function (m) { return m.w[0]; }, town: function (m) { return m.w[1]; }, fish: function (m) { return m.fish; }, n: function (m) { return m.n; }, last: function (m) { return m.last; } }[S.key];
    var d = S.dir === "asc" ? 1 : -1;
    out.sort(function (a, b) {
      var x = get(a), y = get(b);
      if (x < y) return -d; if (x > y) return d;
      return a.last < b.last ? 1 : a.last > b.last ? -1 : b.fish - a.fish;
    });
    return out;
  }

  function render() {
    var rows = compute(), v = D.views[S.view];
    var fish = 0, n = 0;
    rows.forEach(function (m) { fish += m.fish; n += m.n; });
    var sp = S.species < 0 ? "" : " stocked with " + D.species[S.species][0].toLowerCase();
    $("summary").textContent = v.summary + ": " + num(rows.length) + " waters" + sp + ", " + num(n) + " stockings, " + num(fish) + " fish";
    // "Total fish" (or "Total brook trout"): the column adds up every stocking in the view, not just the last one.
    $("fish-head").textContent = S.species < 0 ? $("fish-head").dataset.label : "Total " + D.species[S.species][0].toLowerCase();
    // The label over Species, Total fish and Stockings follows the season view.
    document.querySelectorAll("#waters .grp-label").forEach(function (el) { el.textContent = v.label; });
    $("rows").classList.remove("ssr");  // the page's own built-in rows (crawlers, first paint) give way to the live table
    var html = "";
    rows.slice(0, S.limit).forEach(function (m) {
      var w = m.w, open = !!S.open[m.i], e0 = m.ev[0];
      var cs = w[8] && w[8].length > 1 ? w[8] : [w[2]];
      // The town sits under the name (no Town column): "T10 SD · Hancock County".
      var sub = (w[1] ? esc(w[1]) + " · " : "") + (cs.length > 1 ? esc(cs.join(" and ")) + " counties" : esc(cs[0]) + " County");
      var label = (open ? "Hide" : "Show") + " stockings for " + esc(w[0]);
      html += '<tr class="' + (open ? "open" : "") + '">' +
        '<td><button class="expand" type="button" data-i="' + m.i + '" aria-expanded="' + open + '" aria-label="' + label + '"><svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg></button></td>' +
        '<td><a class="water-link" href="' + w[5] + '">' + esc(w[0]) + "</a>" + (w[6] ? ' <span class="kids">Under 16 only</span>' : "") + '<span class="sub">' + sub + "</span></td>" +
        '<td class="c-sp"><span class="sp-list">' + m.sp.map(function (s) { return '<span class="sp">' + dot(s) + D.species[s][0] + "</span>"; }).join("") + "</span></td>" +
        '<td class="r num c-fish">' + num(m.fish) + "</td>" +
        '<td class="c-last"><span class="num">' + fmt(m.last) + '</span><span class="sub">' + num(e0[2]) + " " + D.species[e0[0]][0].toLowerCase() + ", " + e0[3] + "\u00a0in" + (e0[5] ? ", at\u00a0" + esc(e0[5]) : "") + "</span></td>" +
        '<td class="c-alert">' + (document.body.dataset.alerts === "open"
          ? '<button type="button" class="alert-btn pick" data-s="' + w[5].split("/").filter(Boolean).pop() + '" data-n="' + esc(w[0]) + '"><span class="box" aria-hidden="true"></span><span class="lbl">Alert me</span></button>'
          : '<a class="alert-btn" href="' + w[5] + '#alert">Alert me</a>') + "</td></tr>";
      if (open) {
        // The state's report sometimes lists the exact same stocking twice; mark them (we count both, as the state does).
        var twice = {}, hasTwice = false;
        m.ev.forEach(function (e) { var k = JSON.stringify(e); twice[k] = (twice[k] || 0) + 1; if (twice[k] > 1) hasTwice = true; });
        var sizes = m.ev.map(function (e) { return e[3]; }), lo = Math.min.apply(null, sizes), hi = Math.max.apply(null, sizes);
        html += '<tr class="detail"><td></td><td colspan="5"><div class="log"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;font-size:14px;color:var(--muted);margin-bottom:6px"><span>' +
          m.n + (m.n === 1 ? " stocking" : " stockings") + " · " + num(m.fish) + " fish · " + (lo === hi ? lo : lo + "–" + hi) + " in · " + esc(v.summary) +
          '</span><a href="' + w[5] + '">Open lake page</a></div><table><thead><tr><th>Date</th><th class="c-season">Season</th><th>Species</th><th class="r">Length</th><th class="r">Fish</th>' + (e0[5] ? "<th>Town</th>" : "") + '</tr></thead><tbody>' +
          m.ev.map(function (e) { return '<tr><td class="num">' + fmt(e[1]) + (twice[JSON.stringify(e)] > 1 ? '<span class="twice">*</span>' : "") + '</td><td class="faint c-season">' + D.seasons[e[4]] + '</td><td><span class="sp">' + dot(e[0]) + D.species[e[0]][0] + '</span></td><td class="r num">' + e[3] + ' in</td><td class="r num c-qty">' + num(e[2]) + "</td>" + (e[5] ? '<td class="muted">' + esc(e[5]) + "</td>" : "") + "</tr>"; }).join("") +
          "</tbody></table>" + (hasTwice ? '<p class="twice-note">' + esc(TWICE) + "</p>" : "") + "</div></td></tr>";
      }
    });
    $("rows").innerHTML = html || '<tr><td colspan="6" class="muted">No waters match. Try another species, county or search.</td></tr>';
    $("shown").textContent = "Showing " + Math.min(S.limit, rows.length) + " of " + num(rows.length);
    $("more").hidden = rows.length <= S.limit;
    $("more").textContent = "Show " + Math.min(per, rows.length - S.limit) + " more";
    $("per-box").hidden = rows.length <= PER[0];
    document.querySelectorAll("#waters th[data-key]").forEach(function (th) {
      th.setAttribute("aria-sort", th.dataset.key === S.key ? (S.dir === "asc" ? "ascending" : "descending") : "none");
    });
    if (window.SRPicks) window.SRPicks.sync();
    document.querySelectorAll("#seasons button").forEach(function (b, i) { b.setAttribute("aria-pressed", i === S.view); });
    document.querySelectorAll("#species button").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.sp === S.species); });
    document.querySelectorAll("#kinds button").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.kind === S.kind); });
    var nf = (S.view ? 1 : 0) + (S.county ? 1 : 0) + (S.kind ? 1 : 0) + (S.species >= 0 ? 1 : 0);
    if ($("filters-btn")) $("filters-btn").textContent = nf ? "Filters (" + nf + ")" : "Filters";
    if ($("sort-m")) $("sort-m").value = S.key;
  }

  function setup() {
    $("seasons").innerHTML = D.views.map(function (v, i) { return '<button type="button" data-v="' + i + '">' + esc(v.label) + "</button>"; }).join("");
    $("species").innerHTML = '<button class="pill" type="button" data-sp="-1"><span class="dot" style="background:#CFCBC0"></span>All species</button>' +
      D.species.map(function (s, i) { return '<button class="pill" type="button" data-sp="' + i + '"><span class="dot" style="background:' + s[1] + '"></span>' + s[0] + "</button>"; }).join("");
    var reset = function (o) { for (var k in o) S[k] = o[k]; S.limit = per; render(); };
    $("seasons").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) reset({ view: +b.dataset.v }); });
    $("species").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) reset({ species: +b.dataset.sp }); });
    $("kinds").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) reset({ kind: b.dataset.kind }); });
    $("county").addEventListener("change", function (e) { reset({ county: e.target.value }); });
    $("q").addEventListener("input", function (e) { reset({ q: e.target.value }); });
    try { var q0 = new URLSearchParams(location.search).get("q"); if (q0) { $("q").value = q0; S.q = q0; } } catch (e) {}
    $("more").addEventListener("click", function () { S.limit += per; render(); });
    $("per").value = String(per);
    $("per").addEventListener("change", function (e) {
      per = +e.target.value; S.limit = per;
      try { localStorage.setItem("sr_per", per); } catch (x) {}
      render();
    });
    // Phones: filters fold away behind one button; sorting is a dropdown (the column headers are hidden).
    $("filters-btn").addEventListener("click", function () {
      var open = $("table").classList.toggle("show-filters");
      this.setAttribute("aria-expanded", open);
    });
    $("sort-m").addEventListener("change", function (e) { reset({ key: e.target.value, dir: DEFAULT_DIR[e.target.value] }); });
    $("rows").addEventListener("click", function (e) {
      var b = e.target.closest("button.expand"); if (!b) return;
      var i = b.dataset.i; if (S.open[i]) delete S.open[i]; else S.open[i] = 1; render();
    });
    document.querySelectorAll("#waters th[data-key] button").forEach(function (b) {
      b.addEventListener("click", function () {
        var k = b.parentNode.dataset.key;
        S.dir = S.key === k ? (S.dir === "asc" ? "desc" : "asc") : DEFAULT_DIR[k];
        S.key = k; S.limit = per; render();
      });
    });
    render();
  }

  // If the data can't load, show every built-in row instead (no search, filters or sorting).
  fetch(script.dataset.src).then(function (r) { return r.json(); }).then(function (d) { D = d; setup(); }).catch(function () {
    $("rows").classList.remove("ssr");
    $("shown").textContent = "Search and filters couldn't load; showing every water, newest stocking first.";
  });
})();
