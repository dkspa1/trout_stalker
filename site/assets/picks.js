// "My alerts" picker: choose several waters, sign up once.
// Water picks live in this browser (localStorage) until the form is submitted, so a reader can
// collect waters across pages. Each water -> tag water:<slug>.
// Friday county email (scraper/county_digest.py): counties are never ticked by default. A county the
// reader adds or ticks themselves is kept (sr_counties) and follows them like waters, with an x to
// remove it; it's cleared once the form is sent.
// Each county -> tag county:<county>[:lakes|:rivers].
// Social attribution: a link like ?src=fb-1207 is remembered here for 30 days (newest link wins)
// and sent as tag src:<value> with any sign-up, so ops/tools/social_results.py can count
// sign-ups per post. Only touches src: tags; alerts and the manage page ignore them.
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  // Old versions kept counties inside sr_picks; drop those (counties now live in sr_counties).
  var picks = load().filter(function (p) { return p && p.s && p.s.indexOf("county:") !== 0; });
  save(picks);
  var SRC_KEY = "sr_src", SRC_DAYS = 30;
  var src = (function () {
    var now = Date.now(), v = null;
    try {
      var u = new URL(location.href), q = (u.searchParams.get("src") || "").toLowerCase().trim();
      if (/^[a-z0-9][a-z0-9-]{0,39}$/.test(q)) localStorage.setItem(SRC_KEY, JSON.stringify({ s: q, t: now }));
      if (u.searchParams.has("src")) {  // keep shared and bookmarked addresses clean
        u.searchParams.delete("src");
        history.replaceState(history.state, "", u.pathname + u.search + u.hash);
      }
      var o = JSON.parse(localStorage.getItem(SRC_KEY) || "null");
      if (o && o.s && now - o.t < SRC_DAYS * 864e5) v = o.s; else localStorage.removeItem(SRC_KEY);
    } catch (e) {}
    return v;
  })();
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };
  // A water's id in alert tags, from its page address: /maine/x/ -> "x", /vermont/x/ -> "vermont:x".
  // Maine's have no state in them, because its first subscribers' tags don't (scraper/states.py has the rule).
  var idOf = function (path) { var p = String(path).split("/").filter(Boolean), s = p.pop(); return (p[0] && p[0] !== "maine" ? p[0] + ":" : "") + s; };
  var plural = function (n, one, many) { return n + " " + (n === 1 ? one : many); };

  // On a water's own page that water is included by default, for this page only: it isn't saved
  // to the list that follows the reader around, so browsing lake pages doesn't fill their list.
  var ownBtn = form && form.querySelector("button.pick"), ownOn = !!ownBtn;
  function list() {  // the waters the form will sign up for
    var l = picks.slice();
    if (ownOn && ownBtn && !has(ownBtn.dataset.s)) l.unshift({ s: ownBtn.dataset.s, n: ownBtn.dataset.n });
    return l;
  }

  // Counties on this page: [{s: "county:oxford", n: "Oxford County", k: "", on: bool, toggle: bool}]
  var cp = form && form.querySelector(".county-pick"), cpd = cp ? cp.dataset : {};
  var cToggle = cp && cp.querySelector("button.cpick");
  var counties = cToggle ? [{ s: cToggle.dataset.c, n: cToggle.dataset.n, k: "", on: false, toggle: true }] : [];
  var activeC = function () { return counties.filter(function (c) { return c.on; }); };
  var findC = function (s) { return counties.filter(function (c) { return c.s === s; })[0]; };
  var CKEY = "sr_counties";
  var saveC = function () { try { localStorage.setItem(CKEY, JSON.stringify(activeC().map(function (c) { return { s: c.s, n: c.n, k: c.k }; }))); } catch (e) {} };
  try { (JSON.parse(localStorage.getItem(CKEY)) || []).forEach(function (c) {
    if (!c || !/^county:/.test(c.s || "")) return;
    var x = findC(c.s);
    if (x) { x.on = true; x.k = c.k || ""; }
    else counties.push({ s: c.s, n: c.n, k: c.k || "", on: true, toggle: false });
  }); } catch (e) {}

  function kindSelect(c) {
    var opt = function (v, t) { return '<option value="' + v + '"' + (c.k === v ? " selected" : "") + ">" + esc(t) + "</option>"; };
    return '<label class="sr-only" for="k-' + esc(c.s) + '">' + esc(cpd.which || "Which waters") + " in " + esc(c.n) + "</label>" +
      '<select id="k-' + esc(c.s) + '" data-ckind="' + esc(c.s) + '">' +
      opt("", cpd.all || "All waters") + opt("lakes", cpd.lakes || "Lakes and ponds") + opt("rivers", cpd.rivers || "Rivers and streams") + "</select>";
  }

  var shownW = null, shownC = null;  // waters/counties drawn last time, so a newly added one can pop in
  function renderForm() {
    if (!form) return;
    var l = list();
    var ownS = ownBtn && ownBtn.dataset.s;
    var seen = shownW || {}, first = !shownW;
    shownW = {};
    form.querySelector(".chips").innerHTML = l.filter(function (p) { return p.s !== ownS; }).map(function (p) {
      shownW[p.s] = 1;
      return '<span class="chip chip-w' + (first || seen[p.s] ? "" : " chip-new") + '"><span class="ck" aria-hidden="true">✓</span>' + esc(p.n) +
        '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button></span>';
    }).join("");
    if (cp) {
      if (cToggle) {
        var on = counties[0].on;
        cToggle.setAttribute("aria-pressed", on);
      }
      // A ticked county shows "Which waters"; an added one is a chip with the same choice and a ×.
      var nowC = {};
      cp.querySelector(".cp-chips").innerHTML = activeC().map(function (c) {
        if (c.toggle) return '<div class="cp-kind"><span aria-hidden="true">' + esc(cpd.which || "Which waters") + ":</span>" + kindSelect(c) + "</div>";
        var isNew = shownC && !shownC[c.s]; nowC[c.s] = 1;
        return '<span class="chip chip-w chip-county' + (isNew ? " chip-new" : "") + '"><span class="ck" aria-hidden="true">✓</span><span class="cc-n">' + esc((cpd.chip || "{county}").replace("{county}", c.n)) + "</span>" + kindSelect(c) +
          '<button type="button" data-rm-c="' + esc(c.s) + '" aria-label="Remove ' + esc(c.n) + '">×</button></span>';
      }).join("");
      shownC = nowC;
    }
    renderTags();
  }

  function renderTags() {  // hidden tag inputs + the submit button's wording
    var l = list(), cs = activeC(), btn = form.querySelector("button[type=submit]");
    form.querySelector(".tags").innerHTML = l.map(function (p) { return "water:" + p.s; })
      .concat(cs.map(function (c) { return c.s + (c.k ? ":" + c.k : ""); }))
      .concat(src && (l.length || cs.length) ? ["src:" + src] : [])
      .map(function (t) { return '<input type="hidden" name="tag" value="' + esc(t) + '">'; }).join("");
    var empty = form.querySelector(".empty");
    if (empty) empty.hidden = l.length > 0;
    var w = l.length, c = cs.length;
    btn.disabled = !(w || c);
    btn.textContent = !(w || c) ? (cp ? "Pick a water or county first" : "Pick a water above first")
      : !c ? (w > 1 ? "Alert me for " + w + " waters" : "Alert me")
      : !w ? (c > 1 ? "Sign me up for " + c + " counties" : "Sign me up")
      : "Sign me up for " + plural(w, "water", "waters") + " and " + plural(c, "county", "counties");
  }

  function renderButtons() {
    document.querySelectorAll("button.pick").forEach(function (b) {
      var on = has(b.dataset.s) || (b === ownBtn && ownOn);
      b.setAttribute("aria-pressed", on);
      // The accessible name starts with the visible words ("Alert me: Bog Lake"), so voice control
      // ("click Alert me") and screen readers agree; aria-pressed says whether it's on.
      b.innerHTML = '<span class="box" aria-hidden="true"></span><span class="lbl">' + esc(on ? (b.dataset.on || "Added") : (b.dataset.off || "Alert me")) + '</span><span class="sr-only">: ' + esc(b.dataset.n) + "</span>";
      b.removeAttribute("aria-label");
    });
    // "Alert me for all 6" (map's Near me list): on when every water in its group is on.
    document.querySelectorAll("button.pick-all").forEach(function (b) {
      var on = groupOf(b).every(function (w) { return has(w.s); });
      b.setAttribute("aria-pressed", on);
      b.innerHTML = '<span class="box" aria-hidden="true"></span><span class="lbl">' + esc(on ? b.dataset.on : b.dataset.off) + "</span>";
    });
  }
  function groupOf(b) {
    return [].map.call(b.closest("[data-pick-group]").querySelectorAll("button.pick"), function (x) { return { s: x.dataset.s, n: x.dataset.n }; });
  }

  var bar = document.createElement("a");
  bar.className = "pick-bar"; bar.hidden = true; bar.setAttribute("aria-label", "Go to the alert sign-up");
  document.body.appendChild(bar);
  function boxOnScreen() {
    if (!box) return false;
    var r = box.getBoundingClientRect();
    return r.bottom > 0 && r.top < window.innerHeight;
  }
  function renderBar() {
    var n = picks.length, boxVisible = boxOnScreen();
    bar.href = box ? "#alert" : "/" + (document.body.dataset.state || "maine") + "/#alert";
    bar.innerHTML = '<span><strong>' + n + (n === 1 ? " water" : " waters") + "</strong> picked for alerts</span><span>Enter your email →</span>";
    bar.hidden = !n || boxVisible || mode !== "open";
  }
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return; ticking = true;
    requestAnimationFrame(function () { ticking = false; renderBar(); });
  }, { passive: true });

  function all() { renderForm(); renderButtons(); renderBar(); }

  document.addEventListener("click", function (e) {
    var ct = e.target.closest("button.cpick");
    if (ct && cp) {
      counties[0].on = !counties[0].on;
      saveC(); renderForm(); return;
    }
    var add = e.target.closest("button.cp-add");
    if (add && cp) {
      var sel = cp.querySelector("#cp-county"), v = sel && sel.value;
      if (!v) { if (sel) sel.focus(); return; }
      var c = findC(v);
      if (c) c.on = true;
      else counties.push({ s: v, n: sel.options[sel.selectedIndex].text, k: "", on: true, toggle: false });
      sel.value = "";
      saveC(); renderForm(); return;
    }
    var rmc = e.target.closest("button[data-rm-c]");
    if (rmc) {
      var x = findC(rmc.dataset.rmC);
      if (x) x.on = false;
      saveC(); renderForm(); return;
    }
    var b = e.target.closest("button.pick");
    if (b && b === ownBtn) {
      ownOn = !(ownOn || has(b.dataset.s));
      picks = picks.filter(function (p) { return p.s !== b.dataset.s; });
      save(picks); all(); return;
    }
    if (b) {
      if (has(b.dataset.s)) picks = picks.filter(function (p) { return p.s !== b.dataset.s; });
      else picks.push({ s: b.dataset.s, n: b.dataset.n });
      save(picks); all(); return;
    }
    var ga = e.target.closest("button.pick-all");
    if (ga) {
      var g = groupOf(ga), allOn = g.every(function (w) { return has(w.s); });
      if (allOn) picks = picks.filter(function (p) { return !g.some(function (w) { return w.s === p.s; }); });
      else g.forEach(function (w) { if (!has(w.s)) picks.push(w); });
      save(picks); all(); return;
    }
    var rm = e.target.closest("button[data-rm]");
    if (rm) {
      var s = rm.dataset.rm;
      picks = picks.filter(function (p) { return p.s !== s; });
      save(picks); all();
    }
  });
  document.addEventListener("change", function (e) {  // a county's "which waters" choice
    var c = e.target.dataset && e.target.dataset.ckind && findC(e.target.dataset.ckind);
    if (!c) return;
    c.k = e.target.value;
    saveC(); renderTags();
  });
  if (form) form.addEventListener("submit", function () {
    picks = []; save(picks);
    setTimeout(function () {  // after the browser has sent the form (it opens in a new tab)
      counties.forEach(function (c) { c.on = false; c.k = ""; });
      saveC(); all();
      var email = form.querySelector("input[type=email]");
      var done = form.querySelector(".sent") || document.createElement("p");
      done.className = "note sent"; done.setAttribute("role", "status");
      done.textContent = "Almost done: check " + (email.value || "your inbox") + " and click the confirm link from Buttondown.";
      form.appendChild(done); email.value = "";
    }, 0);
  });

  window.SRPicks = { sync: renderButtons, id: idOf };

  // Water search inside the alert box: type a water or town, pick a result, and it joins the
  // list like an Alert me tap. Loads the same waters.json the report uses, on first focus.
  var wp = form && form.querySelector(".wp");
  if (wp) {
    var wq = wp.querySelector("input"), wout = wp.querySelector(".wp-list"), wst = wp.querySelector("#wp-status");
    var norm = function (s) { return String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim(); };
    var rows = null, loading = null, hits = [];
    var loadW = function () {
      if (!loading) loading = fetch(wp.dataset.src).then(function (r) { return r.json(); }).then(function (d) {
        rows = d.waters.map(function (w) {
          return { n: w[0], where: w[1] + ", " + w[2] + " County", s: idOf(w[5]),
                   name: norm(w[0]), town: norm(w[9] || w[1]), fish: w[7].reduce(function (a, e) { return a + e[2]; }, 0) };
        });
      }).catch(function () { loading = null; });
      return loading;
    };
    var score = function (r, q) {  // name starts with it, a word in the name, the town, then anywhere
      if (r.name.indexOf(q) === 0) return 0;
      if (r.name.indexOf(" " + q) >= 0) return 1;
      if (r.town.indexOf(q) === 0 || r.town.indexOf(" " + q) >= 0) return 2;
      if (r.name.indexOf(q) >= 0 || r.town.indexOf(q) >= 0) return 3;
      return -1;
    };
    var renderW = function () {
      var q = norm(wq.value);
      if (!q) { wout.hidden = true; wout.innerHTML = ""; hits = []; return; }
      if (!rows) { loadW().then(renderW); return; }
      hits = [];
      rows.forEach(function (r) { var s = score(r, q); if (s >= 0) hits.push({ r: r, s: s }); });
      hits.sort(function (a, b) { return a.s - b.s || b.r.fish - a.r.fish; });
      hits = hits.slice(0, 6).map(function (h) { return h.r; });
      wout.innerHTML = hits.length ? hits.map(function (r, i) {
        var on = has(r.s) || (ownBtn && ownBtn.dataset.s === r.s && ownOn);
        return '<li><button type="button" class="wp-opt" data-i="' + i + '"' + (on ? " disabled" : "") + '><span class="wp-n">' + esc(r.n) +
          '</span><span class="wp-w">' + esc(r.where) + '</span><span class="wp-add">' + esc(on ? "✓ " + wp.dataset.added : "+ " + wp.dataset.add) + "</span></button></li>";
      }).join("") : '<li class="wp-none">' + esc(wp.dataset.none) + "</li>";
      wout.hidden = false;
    };
    var pickW = function (r) {
      if (!r) return;
      if (!has(r.s)) { picks.push({ s: r.s, n: r.n }); save(picks); }
      all();
      wq.value = ""; renderW(); wq.focus();
      wst.textContent = "✓ " + r.n + " added";
      clearTimeout(wst._t); wst._t = setTimeout(function () { wst.textContent = ""; }, 3500);
    };
    wq.addEventListener("focus", loadW, { once: true });
    wq.addEventListener("input", renderW);
    wq.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); pickW(hits.filter(function (r) { return !has(r.s); })[0]); }  // never submits the form
      if (e.key === "Escape") { wq.value = ""; renderW(); }
    });
    wout.addEventListener("click", function (e) {
      var b = e.target.closest("button.wp-opt");
      if (b && !b.disabled) pickW(hits[+b.dataset.i]);
    });
  }
  all();
})();
