// Click-to-sort for server-rendered tables (county, town and species pages).
(function () {
  document.addEventListener("click", function (e) {
    var b = e.target.closest("table.sortable button.expand"); if (!b) return;
    var row = b.closest("tr"), d = row.nextElementSibling, open = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", open);
    b.setAttribute("aria-label", b.getAttribute("aria-label").replace(open ? "Show" : "Hide", open ? "Hide" : "Show"));
    row.classList.toggle("open", open);
    if (d && d.classList.contains("detail")) d.hidden = !open;
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button.show-all"); if (!b) return;
    var box = b.closest(".table-box"), table = box.querySelector("table.capped"), note = b.parentNode.querySelector("[role=status]");
    var next = table.tBodies[0].rows[100];  // first water that was hidden: keyboard readers carry on from there
    table.classList.remove("capped");
    note.textContent = note.textContent.replace(/^Showing \d+ of /, "Showing all ");
    b.hidden = true;
    if (next) next.querySelector("button.expand").focus({ preventScroll: true });
  });
  document.querySelectorAll("table.sortable").forEach(function (table) {
    var tbody = table.tBodies[0];
    table.querySelectorAll("th button.sort").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var th = btn.parentNode, key = +btn.dataset.key, isNum = btn.hasAttribute("data-num");
        var cur = th.getAttribute("aria-sort");
        var dir = cur === "descending" ? "ascending" : cur === "ascending" ? "descending" : (isNum || key === 5 ? "descending" : "ascending");
        table.querySelectorAll("th[aria-sort]").forEach(function (h) { h.setAttribute("aria-sort", "none"); });
        th.setAttribute("aria-sort", dir);
        var rows = Array.prototype.slice.call(tbody.rows).filter(function (r) { return r.dataset.sort; });
        rows.sort(function (a, b) {
          var x = JSON.parse(a.dataset.sort)[key], y = JSON.parse(b.dataset.sort)[key];
          var c = x < y ? -1 : x > y ? 1 : 0;
          return dir === "ascending" ? c : -c;
        });
        rows.forEach(function (r) {
          var d = r.nextElementSibling && r.nextElementSibling.classList.contains("detail") ? r.nextElementSibling : null;
          tbody.appendChild(r); if (d) tbody.appendChild(d);
        });
      });
    });
  });
})();
