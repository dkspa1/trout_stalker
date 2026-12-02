// "My alerts" picker: choose several waters, sign up once.
// Picks live in this browser (localStorage) until the form is submitted.
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  var picks = load();
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var here = form && form.dataset.slug ? { s: form.dataset.slug, n: form.dataset.name } : null;
  var hereOff = false;
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };

  function list() {  // what the form will sign up for
    var l = picks.slice();
    if (here && !hereOff && !has(here.s)) l.unshift(here);
    return l;
  }

  var h2 = box && box.querySelector("h2"), h2Text = h2 && h2.textContent;
  function renderForm() {
    if (!form) return;
    var l = list();
    if (here && h2) h2.textContent = l.length > 1 ? "Get an email when your waters are stocked" : h2Text;
    form.querySelector(".chips").innerHTML = l.map(function (p) {
      return '<span class="chip">' + esc(p.n) + '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button></span>';
    }).join("");
    form.querySelector(".tags").innerHTML = l.map(function (p) { return '<input type="hidden" name="tag" value="water:' + esc(p.s) + '">'; }).join("");
    var empty = form.querySelector(".empty");
    if (empty) empty.hidden = l.length > 0;
    form.querySelector("button[type=submit]").disabled = !l.length;
    form.querySelector("button[type=submit]").textContent = l.length > 1 ? "Alert me for " + l.length + " waters" : "Alert me";
  }

  function renderButtons() {
    document.querySelectorAll("button.pick").forEach(function (b) {
      var on = has(b.dataset.s);
      b.setAttribute("aria-pressed", on);
      b.innerHTML = '<span class="box" aria-hidden="true"></span>' + (on ? "Added" : "Alert me");
    });
  }

  var bar = document.createElement("a");
  bar.className = "pick-bar"; bar.hidden = true;
  document.body.appendChild(bar);
  var boxVisible = false;
  function renderBar() {
    var n = picks.length;
    bar.href = box ? "#alert" : "/" + (document.body.dataset.state || "maine") + "/#alert";
    bar.innerHTML = '<span><strong>' + n + (n === 1 ? " water" : " waters") + "</strong> picked for alerts</span><span>Enter your email →</span>";
    bar.hidden = !n || boxVisible || mode !== "open";
  }
  if (box && "IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { boxVisible = es[0].isIntersecting; renderBar(); }).observe(box);
  }

  function all() { renderForm(); renderButtons(); renderBar(); }

  document.addEventListener("click", function (e) {
    var b = e.target.closest("button.pick");
    if (b) {
      if (has(b.dataset.s)) picks = picks.filter(function (p) { return p.s !== b.dataset.s; });
      else picks.push({ s: b.dataset.s, n: b.dataset.n });
      save(picks); all(); return;
    }
    var rm = e.target.closest("button[data-rm]");
    if (rm) {
      var s = rm.dataset.rm;
      if (here && s === here.s) hereOff = true;
      picks = picks.filter(function (p) { return p.s !== s; });
      save(picks); all();
    }
  });
  if (form) form.addEventListener("submit", function () { picks = []; save(picks); });

  window.SRPicks = { sync: renderButtons };
  all();
})();
