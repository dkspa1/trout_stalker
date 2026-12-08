// Small map on a lake page: the water, its boat launches (tap for directions) and an aerial-photo toggle.
// Loads nothing until the reader scrolls near it, so lake pages stay fast. Same look as the statewide map.
var box = document.getElementById("lake-map");
if (box) {
  var D = JSON.parse(document.getElementById("lake-map-data").textContent);
  var go = function () {
    var c = document.createElement("canvas");
    if (!(c.getContext("webgl2") || c.getContext("webgl"))) { box.closest(".lake-map-wrap").hidden = true; return; }
    var add = function (src) { return new Promise(function (ok, bad) { var s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = bad; document.head.appendChild(s); }); };
    var css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/assets/vendor/maplibre-6.21.0/maplibre-gl.css"; document.head.appendChild(css);
    Promise.all([add("/assets/vendor/pmtiles-4.5.0.js"), add("/assets/vendor/basemaps-5.7.2.js")])
      .then(function () { return Promise.all([import("/assets/vendor/maplibre-6.21.0/maplibre-gl.mjs"), import("/assets/mapstyle.js")]); })
      .then(function (m) { draw(m[0], m[1]); })
      .catch(function () { box.closest(".lake-map-wrap").hidden = true; });
  };
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { io.disconnect(); go(); } }, { rootMargin: "300px" });
    io.observe(box);
  } else { go(); }
}

function draw(maplibregl, M) {
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);
  // Frame: the lake (a circle as big as its acreage, so big lakes aren't over-zoomed) plus its launches.
  var pts = D.launches.map(function (L) { return [L[0], L[1]]; });
  if (D.lat) {
    var r = Math.max(400, Math.sqrt((D.acres || 40) * 4047 / Math.PI) * 1.3) / 111320;  // metres -> degrees
    var k = Math.cos(D.lat * Math.PI / 180);
    pts.push([D.lon - r / k, D.lat - r], [D.lon + r / k, D.lat + r]);
  }
  var b = new maplibregl.LngLatBounds(pts[0], pts[0]);
  pts.forEach(function (p) { b.extend(p); });
  var map = new maplibregl.Map({
    container: "lake-map", style: M.style(box.dataset.tiles), bounds: b, fitBoundsOptions: { padding: 36, maxZoom: 14 },
    cooperativeGestures: true, attributionControl: { compact: true }, dragRotate: false, pitchWithRotate: false, touchPitch: false
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  var ready = false;
  var init = function () {
    if (ready) return; ready = true;
    map.addLayer({ id: "aerial", type: "raster", source: "aerial", layout: { visibility: "none" } }, "landuse_pedestrian");
    if (D.lat) {
      map.addSource("lake", { type: "geojson", data: { type: "Feature", geometry: { type: "Point", coordinates: [D.lon, D.lat] }, properties: {} } });
      map.addLayer({ id: "lake", type: "circle", source: "lake",
        paint: { "circle-radius": 6, "circle-color": M.INK, "circle-stroke-color": "#FFFFFF", "circle-stroke-width": 2 } });
    }
    map.addImage("launch", M.diamond(), { pixelRatio: 2 });
    map.addSource("launches", { type: "geojson", data: { type: "FeatureCollection", features: D.launches.map(function (L, i) {
      return { type: "Feature", properties: { i: i }, geometry: { type: "Point", coordinates: [L[0], L[1]] } };
    }) } });
    map.addLayer({ id: "launches", type: "symbol", source: "launches",
      layout: { "icon-image": "launch", "icon-size": 1.2, "icon-allow-overlap": true, "icon-ignore-placement": true } });
    map.on("mouseenter", "launches", function () { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "launches", function () { map.getCanvas().style.cursor = ""; });
    map.on("click", "launches", function (e) {
      var L = D.launches[e.features[0].properties.i];
      new maplibregl.Popup({ offset: 10, maxWidth: "240px" }).setLngLat([L[0], L[1]])
        .setHTML("<strong>" + esc(L[2]) + "</strong>" + (L[4] ? "<br>" + esc(L[4]) : "") + (L[3] ? '<br><span class="faint">' + esc(L[3]) + "</span>" : "") +
          '<br><a href="' + esc(L[5]) + '" target="_blank" rel="noopener">Directions</a>')
        .addTo(map);
    });
    var btn = document.getElementById("lake-aerial"), on = false;
    btn.hidden = false;
    btn.addEventListener("click", function () {
      on = !on; map.setLayoutProperty("aerial", "visibility", on ? "visible" : "none"); btn.setAttribute("aria-pressed", on);
    });
  };
  map.on("style.load", init);
  map.on("load", init);
}
