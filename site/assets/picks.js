// "My alerts" picker: choose several waters (and whole counties), sign up once.
// Picks live in this browser (localStorage) until the form is submitted.
// A water pick is {s: slug, n: name} -> tag water:<slug>. A county pick is
// {s: "county:<county>", n: "<County> County", k: "" | "lakes" | "rivers"} -> tag
// county:<county>[:<k>], for the Friday county email (scraper/county_digest.py).
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  var picks = load();
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };
  var isC = function (p) { return p.s.indexOf("county:") === 0; };
  var cp = form && form.querySelector(".county-pick"), cpd = cp ? cp.dataset : {};

  // On a county's own page that county is included by default, the same way as a lake page's lake.
  var ownC = form && form.dataset.ownCounty ? { s: form.dataset.ownCounty, n: form.dataset.ownCountyName, k: "" } : null, ownCOn = !!ownC;

  // On a water's own page that water is included by default, for this page only: it isn't saved
  // to the list that follows the reader around, so browsing lake pages doesn't fill their list.
  var ownBtn = form && form.querySelector("button.pick"), ownOn = !!ownBtn;
  function list() {  // what the form will sign up for
    var l = picks.slice();
    if (ownOn && ownBtn && !has(ownBtn.dataset.s)) l.unshift({ s: ownBtn.dataset.s, n: ownBtn.dataset.n });
    if (ownCOn && ownC && !has(ownC.s)) l.unshift(ownC);
    return l;
  }

  function kindSelect(p) {
    var opt = function (v, t) { return '<option value="' + v + '"' + ((p.k || "") === v ? " selected" : "") + ">" + esc(t) + "</option>"; };
    return '<label class="sr-only" for="k-' + esc(p.s) + '">Which waters in ' + esc(p.n) + '</label><select id="k-' + esc(p.s) + '" data-kind="' + esc(p.s) + '">' +
      opt("", cpd.all || "All waters") + opt("lakes", cpd.lakes || "Lakes and ponds") + opt("rivers", cpd.rivers || "Rivers and streams") + "</select>";
  }
  function count(l) {
    var c = l.filter(isC).length;
    return { w: l.length - c, c: c };
  }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

  function renderForm() {
    if (!form) return;
    var l = list();
    var own = form.querySelector("button.pick"), ownS = own && own.dataset.s;
    form.querySelector(".chips").innerHTML = l.filter(function (p) { return p.s !== ownS; }).map(function (p) {
      var rm = '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button>';
      if (isC(p)) return '<span class="chip chip-county"><span>' + esc((cpd.chip || "{county}, every Friday").replace("{county}", p.n)) + "</span>" + kindSelect(p) + rm + "</span>";
      return '<span class="chip">' + esc(p.n) + rm + "</span>";
    }).join("");
    var one = form.querySelector(".cp-one");  // "Or get a Friday email for X County": hide once it's added
    if (one) one.hidden = l.some(function (p) { return p.s === one.querySelector("[data-add]").dataset.add; });
    renderTags();
  }

  function renderTags() {  // hidden tag inputs + the submit button's wording
    var l = list(), n = count(l), btn = form.querySelector("button[type=submit]");
    form.querySelector(".tags").innerHTML = l.map(function (p) {
      var t = isC(p) ? p.s + (p.k ? ":" + p.k : "") : "water:" + p.s;
      return '<input type="hidden" name="tag" value="' + esc(t) + '">';
    }).join("");
    var empty = form.querySelector(".empty");
    if (empty) empty.hidden = l.length > 0;
    btn.disabled = !l.length;
    btn.textContent = !l.length ? (cp ? "Pick a water or county first" : "Pick a water above first")
      : !n.c ? (n.w > 1 ? "Alert me for " + n.w + " waters" : "Alert me")
      : !n.w ? (n.c > 1 ? "Sign me up for " + n.c + " counties" : "Sign me up")
      : "Sign me up for " + plural(n.w, "water", "waters") + " and " + plural(n.c, "county", "counties");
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
    var n = picks.length, k = count(picks), boxVisible = boxOnScreen();
    var what = [k.w ? plural(k.w, "water", "waters") : "", k.c ? plural(k.c, "county", "counties") : ""].filter(Boolean).join(" and ");
    bar.href = box ? "#alert" : "/" + (document.body.dataset.state || "maine") + "/#alert";
    bar.innerHTML = '<span><strong>' + esc(what) + "</strong> picked for alerts</span><span>Enter your email →</span>";
    bar.hidden = !n || boxVisible || mode !== "open";
  }
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return; ticking = true;
    requestAnimationFrame(function () { ticking = false; renderBar(); });
  }, { passive: true });

  function all() { renderForm(); renderButtons(); renderBar(); }

  document.addEventListener("click", function (e) {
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
    var rm = e.target.closest("button[data-rm]");
    if (rm) {
      var s = rm.dataset.rm;
      if (ownC && s === ownC.s) ownCOn = false;
      picks = picks.filter(function (p) { return p.s !== s; });
      save(picks); all(); return;
    }
    var add = e.target.closest("button.cp-add");
    if (add && cp) {
      var sel = cp.querySelector("select"), v = add.dataset.add || (sel && sel.value);
      if (!v) { if (sel) sel.focus(); return; }
      var nm = add.dataset.name || sel.options[sel.selectedIndex].text;
      if (ownC && v === ownC.s) ownCOn = true;
      else if (!has(v)) picks.push({ s: v, n: nm, k: "" });
      if (sel) sel.value = "";
      save(picks); all();
    }
  });
  document.addEventListener("change", function (e) {  // a county chip's "which waters" choice
    var s = e.target.dataset && e.target.dataset.kind;
    if (!s) return;
    picks.concat(ownC ? [ownC] : []).forEach(function (p) { if (p.s === s) p.k = e.target.value; });
    save(picks); renderTags();
  });
  if (form) form.addEventListener("submit", function () {
    picks = []; save(picks);
    setTimeout(function () {  // after the browser has sent the form (it opens in a new tab)
      all();
      var email = form.querySelector("input[type=email]");
      var done = form.querySelector(".sent") || document.createElement("p");
      done.className = "note sent"; done.setAttribute("role", "status");
      done.textContent = "Almost done: check " + (email.value || "your inbox") + " and click the confirm link from Buttondown.";
      form.appendChild(done); email.value = "";
    }, 0);
  });

  window.SRPicks = { sync: renderButtons };
  all();
})();
