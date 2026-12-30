// Manage my alerts (/manage/#<subscriber id>). Reads the subscriber's waters and Friday counties
// from the Worker (worker/src/index.js), lets them untick, add and change, and saves the lot.
// Unticked rows stay on screen until saved, so a slip can be undone.
(function () {
  var root = document.getElementById("manage");
  if (!root) return;
  var $ = function (id) { return document.getElementById(id); };
  var d = root.dataset, api = d.api.replace(/\/$/, "");
  var id = (location.hash || "").replace(/^#/, "").trim();
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var KIND = { "": d.all, lakes: d.lakes, rivers: d.rivers };
  var waters = [], counties = [];        // [{s, on}] and [{c, k, on}]
  var info = {}, byLabel = {};            // slug -> {n, where}; datalist label -> slug
  var title = function (s) { return s.split("-").map(function (w) { return w.charAt(0).toUpperCase() + w.slice(1); }).join(" "); };
  // Ids name the state except Maine's: "washington" or "vermont:washington" (scraper/states.py).
  var stateOf = function (x) { return x.indexOf(":") > 0 ? ", " + title(x.split(":")[0]) : ""; };
  var cname = function (c) { return title(c.split(":").pop()) + " County" + stateOf(c); };

  function msg(el, text, bad) { el.textContent = text; el.hidden = !text; el.classList.toggle("bad", !!bad); }
  // The save result: a clear box under the button (ticks for success, plain text for problems).
  function done(title, detail, bad) {
    var el = $("m-saved");
    el.innerHTML = '<span class="m-done-mark" aria-hidden="true">' + (bad ? "!" : "✓") + "</span><span><strong>" + esc(title) + "</strong>" +
      (detail ? '<span class="m-done-sub">' + esc(detail) + "</span>" : "") + "</span>";
    el.classList.toggle("bad", !!bad); el.hidden = false;
    var r = el.getBoundingClientRect();
    if (r.bottom > window.innerHeight || r.top < 0) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  var SAVE = $("m-save").textContent;
  function fail(text) {
    $("m-form").hidden = true; $("m-who").textContent = "";
    msg($("m-msg"), text + (d.contact ? " Email " + d.contact + " and we'll sort it out." : ""), true);
  }

  function render() {
    $("m-waters").innerHTML = waters.map(function (w, i) {
      var x = info[w.s] || { n: w.s, where: "" };
      return '<li><label class="m-row"><input type="checkbox" data-w="' + i + '"' + (w.on ? " checked" : "") + ">" +
        '<span><span class="m-name">' + esc(x.n) + "</span>" + (x.where ? '<span class="sub">' + esc(x.where) + "</span>" : "") + "</span></label></li>";
    }).join("");
    $("m-waters-empty").hidden = waters.length > 0;
    $("m-counties").innerHTML = counties.map(function (c, i) {
      var opt = function (v) { return '<option value="' + v + '"' + (c.k === v ? " selected" : "") + ">" + esc(KIND[v]) + "</option>"; };
      return '<li class="m-crow"><label class="m-row"><input type="checkbox" data-c="' + i + '"' + (c.on ? " checked" : "") + '><span class="m-name">' + esc(cname(c.c)) + "</span></label>" +
        '<label class="sr-only" for="mk-' + i + '">Which waters in ' + esc(cname(c.c)) + "</label>" +
        '<select id="mk-' + i + '" data-k="' + i + '">' + opt("") + opt("lakes") + opt("rivers") + "</select></li>";
    }).join("");
    $("m-counties-empty").hidden = counties.length > 0;
  }

  function changed() { $("m-saved").hidden = true; $("m-save").textContent = SAVE; }

  function load() {
    if (!/^(sub_[A-Za-z0-9]{8,64}|[0-9a-f-]{36})$/i.test(id)) return fail("This link is missing its code. Use the Manage my alerts link at the bottom of any alert email.");
    Promise.all([
      fetch(api + "/v1/manage/" + id).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }),
    ].concat(d.waters.split(" ").map(function (u) {  // one waters.json per state
      return fetch(u).then(function (r) { return r.json(); }).catch(function () { return { waters: [] }; });
    }))).then(function (res) {
      var r = res[0];
      res.slice(1).reduce(function (all, x) { return all.concat(x.waters || []); }, []).forEach(function (w) {
        var s = window.SRPicks.id(w[5]), where = [w[1], w[2] ? w[2] + " County" : ""].filter(Boolean).join(", ") + stateOf(s);
        info[s] = { n: w[0], where: where };
      });
      var opts = Object.keys(info).sort(function (a, b) { return info[a].n.localeCompare(info[b].n); }).map(function (s) {
        var label = info[s].n + (info[s].where ? " (" + info[s].where + ")" : "");
        byLabel[label.toLowerCase()] = s;
        return '<option value="' + esc(label) + '">';
      });
      $("m-water-list").innerHTML = opts.join("");
      if (!r.ok) return fail(r.j && r.j.error === "bad_link" ? "We couldn't find alerts for this link." : "Something went wrong loading your alerts. Please try again in a minute.");
      show(r.j);
    }).catch(function () { fail("Something went wrong loading your alerts. Please try again in a minute."); });
  }

  function show(j) {
    waters = j.waters.map(function (s) { return { s: s, on: true }; })
      .sort(function (a, b) { return (info[a.s] ? info[a.s].n : a.s).localeCompare(info[b.s] ? info[b.s].n : b.s); });
    counties = j.counties.map(function (c) { return { c: c.county, k: c.kind, on: true }; });
    $("m-who").textContent = "Alerts for " + j.email_hint;
    msg($("m-msg"), j.status === "unsubscribed" ? "This address is unsubscribed, so it gets no emails right now. To start again, sign up on any lake page with the same email; the choices below come back with it." :
      j.status === "unconfirmed" ? "This address hasn't confirmed yet. Click Confirm in the email from Buttondown to start your alerts." : "");
    $("m-form").hidden = false;
    render();
  }

  document.addEventListener("change", function (e) {
    var t = e.target;
    if (t.dataset.w) waters[+t.dataset.w].on = t.checked;
    else if (t.dataset.c) counties[+t.dataset.c].on = t.checked;
    else if (t.dataset.k) counties[+t.dataset.k].k = t.value;
    else return;
    changed();
  });

  function addWater() {
    var input = $("m-water-in"), s = byLabel[input.value.trim().toLowerCase()];
    if (!s) { input.focus(); done("Pick a water from the list as you type.", "", true); return; }
    var w = waters.filter(function (x) { return x.s === s; })[0];
    if (w) w.on = true; else waters.push({ s: s, on: true });
    input.value = ""; render(); changed();
  }
  $("m-water-add").addEventListener("click", addWater);
  $("m-water-in").addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); addWater(); } });
  $("m-county-add").addEventListener("click", function () {
    var sel = $("m-county-in"), v = sel.value;
    if (!v) { sel.focus(); return; }
    var c = counties.filter(function (x) { return x.c === v; })[0];
    if (c) c.on = true; else counties.push({ c: v, k: "", on: true });
    sel.value = ""; render(); changed();
  });

  $("m-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var btn = $("m-save");
    btn.disabled = true; btn.textContent = "Saving…"; $("m-saved").hidden = true;
    fetch(api + "/v1/manage/" + id, {
      method: "PUT", headers: { "content-type": "application/json" },
      body: JSON.stringify({ waters: waters.filter(function (w) { return w.on; }).map(function (w) { return w.s; }),
                             counties: counties.filter(function (c) { return c.on; }).map(function (c) { return { county: c.c, kind: c.k }; }) }),
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }).then(function (r) {
      btn.disabled = false; btn.textContent = SAVE;
      if (!r.ok) return done("Your changes weren't saved.", "Please try again" + (d.contact ? ", or email " + d.contact : "") + ".", true);
      show(r.j);
      var n = r.j.waters.length, c = r.j.counties.length;
      btn.textContent = "Saved ✓";
      done("Your changes are saved.", "You now get alerts for " + n + (n === 1 ? " water" : " waters") + " and a Friday email for " +
        c + (c === 1 ? " county." : " counties.") + " Nothing else to do.");
    }).catch(function () {
      btn.disabled = false; btn.textContent = SAVE;
      done("Your changes weren't saved.", "Please check your connection and try again.", true);
    });
  });

  load();
})();
