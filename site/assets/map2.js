// Zoomable statewide map (MapLibre + our own Maine map file in Cloudflare R2, see TODO/ops docs).
// Zoomed out it should look like the old drawn map: paper land, thin county lines, pins in SHADES
// (recency by shade only; hues belong to species). Zoomed in: roads, towns, boat launches, aerial photos.
// If the browser can't draw it (no WebGL), it falls back to the old drawn map (map.js).
import * as maplibregl from "/assets/vendor/maplibre-6.21.0/maplibre-gl.mjs";

var tag = document.getElementById("map2");
var $ = function (id) { return document.getElementById(id); };
var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var fmt = function (d) { return MONTHS[+d.slice(5, 7) - 1] + " " + (+d.slice(8)) + ", " + d.slice(0, 4); };
var num = function (n) { return n.toLocaleString("en-US"); };
var MAINE = [[-71.15, 42.95], [-66.9, 47.5]];
var INK = "#16201B", PAPER = "#F1EFE9", LINE = "#B9B4A8";

function webgl() {
  try { var c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch (e) { return false; }
}

function fallback() {  // old drawn map
  $("gl-box").hidden = true; $("svg-box").hidden = false; $("legend-card").hidden = false;
  var s = document.createElement("script");
  s.src = tag.dataset.fallback; s.dataset.src = tag.dataset.src;
  document.body.appendChild(s);
}

function style() {
  var f = Object.assign({}, basemaps.namedFlavor("light"), {
    background: "#E9E6DE", earth: PAPER, water: "#D3DBDD",
    park_a: "#E6E8DC", park_b: "#DCE2D2", wood_a: "#E8EADF", wood_b: "#DEE3D5", scrub_a: "#EBEBE1", scrub_b: "#E3E6DA",
    hospital: "#EDEAE2", industrial: "#E9E7E0", school: "#EDEAE2", pedestrian: "#EEEBE3", sand: "#EEEADF", beach: "#EFEBDD",
    aerodrome: "#E8E6E0", zoo: "#E8EADF", military: "#E8E6E0", glacier: "#F4F2EC", buildings: "#E2DFD7",
    ocean_label: "#6F8288", boundaries: "#A8A397", city_label: "#4F5752", subplace_label: "#7A817D", state_label: "#9A9F9B", country_label: "#9A9F9B",
    city_label_halo: PAPER, subplace_label_halo: PAPER, state_label_halo: PAPER,
    landcover: { grassland: "rgba(236,236,226,1)", barren: "rgba(241,238,230,1)", urban_area: "rgba(233,230,223,1)",
      farmland: "rgba(236,236,224,1)", glacier: "rgba(246,245,240,1)", scrub: "rgba(235,236,226,1)", forest: "rgba(228,232,220,1)" }
  });
  var layers = basemaps.layers("protomaps", f, { lang: "en" }).filter(function (l) {
    return ["roads_oneway", "roads_shields", "pois"].indexOf(l.id) < 0;  // no icon sprites
  }).map(function (l) {
    if (l.layout) Object.keys(l.layout).forEach(function (k) { if (k.indexOf("icon-") === 0) delete l.layout[k]; });
    if (l.id.indexOf("roads_") === 0 && l.id !== "roads_runway") l.minzoom = Math.max(l.minzoom || 0, 7);  // drawn look when zoomed out
    // (whole filters in expression syntax: the library's are the older syntax, and the two can't be mixed)
    if (l.id === "boundaries") l.filter = ["all", [">", ["get", "kind_detail"], 2], ["<=", ["get", "kind_detail"], 4]];  // state lines, no town lines
    if (l.id === "places_region") l.filter = ["all", ["==", ["get", "kind"], "region"], ["!=", ["get", "name"], "Maine"]];  // pins sit there
    return l;
  });
  return {
    version: 8,
    glyphs: location.origin + "/assets/vendor/fonts/{fontstack}/{range}.pbf",
    sources: {
      protomaps: { type: "vector", url: "pmtiles://" + tag.dataset.tiles, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · <a href="https://protomaps.com">Protomaps</a>' },
      aerial: { type: "raster", tileSize: 256, maxzoom: 16, attribution: "USGS The National Map: Orthoimagery",
        tiles: ["https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}"] }
    },
    layers: layers
  };
}

var D, G, map, S = { species: -1, county: "", sel: -1, aerial: false };

function ring(coords) { return coords; }
function geojson() {
  var pins = { type: "FeatureCollection", features: D.pins.map(function (p, i) {
    return { type: "Feature", id: i, geometry: { type: "Point", coordinates: [p[15], p[16]] },
      properties: { i: i, cat: p[5], county: p[2], sps: "," + p[12].join(",") + "," } };
  }) };
  var world = [[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]];
  var mask = { type: "Feature", geometry: { type: "Polygon", coordinates: [world].concat(G.maine.map(ring)) } };
  var lines = { type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: G.inner } };
  var picked = { type: "FeatureCollection", features: Object.keys(G.counties).map(function (c) {
    return { type: "Feature", properties: { county: c }, geometry: { type: "MultiLineString", coordinates: G.counties[c] } };
  }) };
  var outline = { type: "Feature", geometry: { type: "MultiLineString", coordinates: G.maine } };
  var labels = { type: "FeatureCollection", features: D.counties.map(function (c) {
    return { type: "Feature", properties: { name: c[0] }, geometry: { type: "Point", coordinates: [c[3], c[4]] } };
  }) };
  var launches = { type: "FeatureCollection", features: G.launches.map(function (L, i) {
    return { type: "Feature", properties: { i: i }, geometry: { type: "Point", coordinates: [L[0], L[1]] } };
  }) };
  return { pins: pins, mask: mask, lines: lines, picked: picked, outline: outline, labels: labels, launches: launches };
}

function addOverlays() {
  var g = geojson();
  map.addLayer({ id: "aerial", type: "raster", source: "aerial", layout: { visibility: "none" } }, "landuse_pedestrian");
  map.addSource("mask", { type: "geojson", data: g.mask });
  map.addLayer({ id: "mask", type: "fill", source: "mask", paint: { "fill-color": PAPER, "fill-opacity": 0.55 } });
  map.addSource("counties", { type: "geojson", data: g.lines });
  map.addLayer({ id: "county-lines", type: "line", source: "counties", maxzoom: 10,
    layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": "#BDB8AC", "line-width": ["interpolate", ["linear"], ["zoom"], 5, 0.9, 9, 1.3],
      "line-opacity": ["interpolate", ["linear"], ["zoom"], 8, 1, 10, 0] } });
  map.addSource("county-picked", { type: "geojson", data: g.picked });
  map.addLayer({ id: "county-picked", type: "line", source: "county-picked", filter: ["==", ["get", "county"], ""],
    layout: { "line-join": "round" }, paint: { "line-color": INK, "line-width": 1.8, "line-opacity": 0.7 } });
  map.addSource("outline", { type: "geojson", data: g.outline });
  map.addLayer({ id: "maine-line", type: "line", source: "outline",
    paint: { "line-color": LINE, "line-width": ["interpolate", ["linear"], ["zoom"], 5, 1.4, 10, 2.2] } });
  map.addSource("launches", { type: "geojson", data: g.launches });
  map.addImage("launch", diamond(), { pixelRatio: 2 });  // a diamond, so launches never read as round pins
  map.addLayer({ id: "launches", type: "symbol", source: "launches", minzoom: 9,
    layout: { "icon-image": "launch", "icon-size": ["interpolate", ["linear"], ["zoom"], 9, 0.8, 14, 1.25],
      "icon-allow-overlap": true, "icon-ignore-placement": true } });
  map.addSource("pins", { type: "geojson", data: g.pins });
  var c = D.cats;
  map.addLayer({ id: "pins", type: "circle", source: "pins",
    layout: { "circle-sort-key": ["-", 0, ["get", "cat"]] },
    paint: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 5, ["case", ["==", ["get", "cat"], 0], 4.5, 3.5], 12, ["case", ["==", ["get", "cat"], 0], 9, 7]],
      "circle-color": ["match", ["get", "cat"], 0, c[0][1], 1, c[1][1], c[2][1]],
      "circle-stroke-color": ["match", ["get", "cat"], 0, c[0][2], 1, c[1][2], c[2][2]],
      "circle-stroke-width": 1, "circle-opacity": 0.9, "circle-stroke-opacity": 0.9
    } });
  map.addLayer({ id: "pin-sel", type: "circle", source: "pins", filter: ["==", ["get", "i"], -1],
    paint: { "circle-radius": 9, "circle-color": ["match", ["get", "cat"], 0, c[0][1], 1, c[1][1], c[2][1]],
      "circle-stroke-color": "#FFFFFF", "circle-stroke-width": 3 } });
  map.addLayer({ id: "pin-sel-ring", type: "circle", source: "pins", filter: ["==", ["get", "i"], -1],
    paint: { "circle-radius": 12, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": INK, "circle-stroke-width": 2 } });
  map.addSource("county-labels", { type: "geojson", data: g.labels });
  map.addLayer({ id: "county-labels", type: "symbol", source: "county-labels", maxzoom: 8.5,
    // all 16 always shown (they're how the Friday email works); placed first, so town names give way to them
    layout: { "text-field": ["upcase", ["get", "name"]], "text-font": ["Noto Sans Medium"], "text-size": 11, "text-letter-spacing": 0.08,
      "text-allow-overlap": true, "symbol-sort-key": 0,
      // small neighbours in the southwest would print on top of each other; nudge them apart (ems)
      "text-offset": ["match", ["get", "name"], "Sagadahoc", ["literal", [1.4, 0.7]], "Cumberland", ["literal", [-1.2, -0.5]],
        "Androscoggin", ["literal", [-0.6, 0]], "Lincoln", ["literal", [0.9, 0]], ["literal", [0, 0]]] },
    paint: { "text-color": "#6F7672", "text-halo-color": "#FFFFFF", "text-halo-width": 2.2, "text-halo-blur": 0.3 } });

  ["pins", "launches", "county-labels"].forEach(function (id) {
    map.on("mouseenter", id, function () { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", id, function () { map.getCanvas().style.cursor = ""; });
  });
  map.on("click", function (e) {
    var hit = map.queryRenderedFeatures([[e.point.x - 6, e.point.y - 6], [e.point.x + 6, e.point.y + 6]], { layers: ["pins", "launches", "county-labels"] });
    var pin = hit.filter(function (f) { return f.layer.id === "pins"; })[0];
    var ln = hit.filter(function (f) { return f.layer.id === "launches"; })[0];
    var cl = hit.filter(function (f) { return f.layer.id === "county-labels"; })[0];
    if (pin) { S.sel = pin.properties.i; update(); pinPopup(S.sel); }
    else if (ln) { launchPopup(ln.properties.i); }
    else if (cl) { pickCounty(cl.properties.name); }
  });
}

function diamond() {
  var n = 22, c = document.createElement("canvas"); c.width = c.height = n;
  var x = c.getContext("2d");
  x.translate(n / 2, n / 2); x.rotate(Math.PI / 4);
  x.fillStyle = "#FFFFFF"; x.strokeStyle = INK; x.lineWidth = 3;
  x.fillRect(-6, -6, 12, 12); x.strokeRect(-6, -6, 12, 12);
  return x.getImageData(0, 0, n, n);
}

// Phones (and narrow windows): the details card is below the map, out of sight, so a tapped pin
// also gets a small popup. On wide screens the card sits beside the map and a popup would only cover pins.
var popup;
function besideMap() {
  var a = $("gl-box").getBoundingClientRect(), b = $("pick").parentNode.getBoundingClientRect();
  return b.left >= a.right - 4;
}
function pinPopup(i, moved) {
  if (popup) { popup.remove(); popup = null; }
  if (i < 0 || besideMap()) return;
  var p = D.pins[i], slug = p[14].split("/").filter(Boolean).pop();
  // Always slide the pond to just below the middle, with the popup opening above it, so it's never cut off.
  var pt = map.project([p[15], p[16]]), c = map.getContainer();
  var tx = c.clientWidth / 2, ty = c.clientHeight * 0.68;
  if (!moved && (Math.abs(pt.x - tx) > 8 || Math.abs(pt.y - ty) > 8)) {
    map.easeTo({ center: [p[15], p[16]], offset: [0, ty - c.clientHeight / 2], duration: 350 });
    map.once("moveend", function () { pinPopup(i, true); });
    return;
  }
  var alert = document.body.dataset.alerts === "open"
    ? '<button type="button" class="alert-btn pick" data-s="' + slug + '" data-n="' + esc(p[0]) + '"><span class="box" aria-hidden="true"></span><span class="lbl">Alert me</span></button>'
    : '<a class="btn btn-secondary" href="' + p[14] + '#alert">Alert me</a>';
  var room = map.project([p[15], p[16]]).y;  // the map can't always center (it stops at Maine's edges)
  popup = new maplibregl.Popup({ offset: 12, anchor: room < 190 ? "top" : "bottom", maxWidth: "280px", className: "pin-pop" }).setLngLat([p[15], p[16]])
    .setHTML('<strong class="pp-name">' + esc(p[0]) + '</strong><span class="pp-sub">' + esc(p[1]) + " · " + esc(p[2]) + " County</span>" +
      '<span class="pp-last">Last stocked ' + fmt(p[6]) + ": " + num(p[7]) + " " + D.species[p[8]][0].toLowerCase() + ", " + p[9] + "\u00a0in</span>" +
      '<span class="pp-btns"><a class="btn btn-primary" href="' + p[14] + '">Lake page</a>' + alert + "</span>")
    .addTo(map);
  if (window.SRPicks) window.SRPicks.sync();
}

function launchPopup(i) {
  var L = G.launches[i];
  var dir = "https://www.google.com/maps/dir/?api=1&destination=" + L[1].toFixed(5) + "," + L[0].toFixed(5);
  new maplibregl.Popup({ offset: 8, maxWidth: "260px" }).setLngLat([L[0], L[1]])
    .setHTML('<strong>' + esc(L[2]) + '</strong><br>' + esc(L[3]) + (L[4] ? ", " + esc(L[4]) : "") +
      (L[5] ? '<br><span class="faint">' + esc(L[5]) + "</span>" : "") + '<br><a href="' + dir + '" target="_blank" rel="noopener">Directions</a>')
    .addTo(map);
}

function bboxOf(rings) {
  var b = [[180, 90], [-180, -90]];
  rings.forEach(function (r) { r.forEach(function (p) {
    b[0][0] = Math.min(b[0][0], p[0]); b[0][1] = Math.min(b[0][1], p[1]); b[1][0] = Math.max(b[1][0], p[0]); b[1][1] = Math.max(b[1][1], p[1]);
  }); });
  return b;
}

window.__pick = function (n) { pickCounty(n); };  // test hook (ops/tools/map_shots.py)
window.__tap = function (i) { S.sel = i; update(); pinPopup(i); };  // test hook
function pickCounty(name) {
  S.county = S.county === name ? "" : name;
  if (S.county) map.fitBounds(bboxOf(G.counties[S.county]), { padding: 30, duration: 600 });
  update();
}

function update() {
  var counts = [0, 0, 0], visible = [];
  D.pins.forEach(function (p, i) {
    if (S.species >= 0 && p[12].indexOf(S.species) < 0) return;
    visible.push(i); counts[p[5]]++;
  });
  var spf = S.species < 0 ? true : ["in", "," + S.species + ",", ["get", "sps"]];
  map.setFilter("pins", S.species < 0 ? null : spf);
  var dim = S.county ? ["case", ["==", ["get", "county"], S.county], 0.95, 0.18] : 0.9;
  map.setPaintProperty("pins", "circle-opacity", dim);
  map.setPaintProperty("pins", "circle-stroke-opacity", dim);
  map.setPaintProperty("county-labels", "text-color", ["case", ["==", ["get", "name"], S.county], INK, "#6F7672"]);
  map.setFilter("county-picked", ["==", ["get", "county"], S.county]);
  var shown = S.sel >= 0 && visible.indexOf(S.sel) >= 0 ? S.sel : -1;
  map.setFilter("pin-sel", ["==", ["get", "i"], shown]);
  map.setFilter("pin-sel-ring", ["==", ["get", "i"], shown]);
  document.querySelectorAll("#map-species button").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.sp === S.species); });
  $("gl-legend").innerHTML = D.cats.map(function (c, i) {
    return '<span class="gl-key"><span class="swatch" style="background:' + c[1] + ";border-color:" + (c[2] === "#FFFFFF" ? c[1] : c[2]) + '"></span>' + esc(c[0]) + ' <span class="faint num">(' + num(counts[i]) + ")</span></span>";
  }).join("") + '<span class="gl-key"><span class="swatch launch-swatch"></span>' + esc(tag.dataset.launch || "Boat launch") + "</span>";
  $("legend").innerHTML = D.cats.map(function (c, i) {
    return '<div class="legend-row"><span><span class="swatch" style="background:' + c[1] + ";border-color:" + (c[2] === "#FFFFFF" ? c[1] : c[2]) + '"></span>' + esc(c[0]) + '</span><span class="faint num">' + num(counts[i]) + "</span></div>";
  }).join("");
  var latest = visible.slice().sort(function (a, b) { return D.pins[a][6] < D.pins[b][6] ? 1 : -1; }).slice(0, 6);
  $("latest").innerHTML = latest.map(function (i) {
    var p = D.pins[i];
    return '<a href="' + p[14] + '" data-i="' + i + '"><span><span class="water-link" style="color:var(--green)">' + esc(p[0]) + '</span><span class="sub">' + esc(p[1]) + '</span></span><span class="num">' + fmt(p[6]).replace(/, \d{4}$/, "") + "</span></a>";
  }).join("");
  var p = D.pins[shown], box = $("pick");
  if (p) {
    var c = D.cats[p[5]];
    box.hidden = false;
    box.innerHTML = '<span class="sp" style="font-size:13px;font-weight:600;color:var(--muted)"><span class="swatch" style="background:' + c[1] + ";border-color:" + (c[2] === "#FFFFFF" ? c[1] : c[2]) + '"></span>' + esc(c[0]) + "</span>" +
      '<h2 style="margin:8px 0 4px">' + esc(p[0]) + '</h2><p class="muted" style="margin:0">' + esc(p[1]) + " · " + esc(p[2]) + " County" + (p[13] ? " · " + num(p[13]) + " acres" : "") + "</p>" +
      '<p style="margin:12px 0 0;padding-top:12px;border-top:1px solid var(--line-2)"><span class="faint">Last stocked</span> <strong>' + fmt(p[6]) + "</strong><br>" + num(p[7]) + " " + D.species[p[8]][0].toLowerCase() + ", " + p[9] + ' in<br><span class="muted">' + num(p[10]) + " fish in " + p[11] + (p[11] === 1 ? " stocking" : " stockings") + " since " + D.since + "</span></p>" +
      '<p style="margin:14px 0 0;display:flex;flex-wrap:wrap;gap:8px"><a class="btn btn-primary" href="' + p[14] + '">View lake page</a>' + (document.body.dataset.alerts === "open"
        ? '<button type="button" class="alert-btn pick" style="min-height:44px" data-s="' + p[14].split("/").filter(Boolean).pop() + '" data-n="' + esc(p[0]) + '"><span class="box" aria-hidden="true"></span><span class="lbl">Alert me</span></button>'
        : '<a class="btn btn-secondary" href="' + p[14] + '#alert">Alert me</a>') + "</p>";
    if (window.SRPicks) window.SRPicks.sync();
  } else { box.hidden = true; }
  var sp = S.species < 0 ? "" : " with " + D.species[S.species][0].toLowerCase();
  $("map-summary").textContent = num(visible.length) + " lakes and ponds stocked since " + D.since + sp + "." +
    (S.county ? " Showing " + S.county + " County; click its name again for all of Maine." : " Click a pin for details, or a county name to zoom to it.");
}

function miles(a, b) {  // [lon, lat] pairs
  var R = 3958.8, r = Math.PI / 180, dLat = (b[1] - a[1]) * r, dLon = (b[0] - a[0]) * r;
  var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  return 2 * R * Math.asin(Math.sqrt(h));
}

var meMarker;
function nearMe() {
  var box = $("near"), btn = $("gl-near");
  if (!navigator.geolocation) { box.hidden = false; box.innerHTML = "<p>" + esc(COPY.denied) + "</p>"; return; }
  btn.disabled = true;
  navigator.geolocation.getCurrentPosition(function (pos) {
    btn.disabled = false;
    var me = [pos.coords.longitude, pos.coords.latitude];
    var near = D.pins.map(function (p, i) { return [miles(me, [p[15], p[16]]), i]; })
      .filter(function (x) { return S.species < 0 || D.pins[x[1]][12].indexOf(S.species) >= 0; })
      .sort(function (a, b) { return a[0] - b[0]; }).slice(0, 6);
    var el = document.createElement("div"); el.className = "me-dot";
    if (meMarker) meMarker.remove();
    meMarker = new maplibregl.Marker({ element: el }).setLngLat(me).addTo(map);
    var b = new maplibregl.LngLatBounds(me, me);
    near.forEach(function (x) { b.extend([D.pins[x[1]][15], D.pins[x[1]][16]]); });
    map.fitBounds(b, { padding: 50, maxZoom: 11, duration: 700 });
    box.hidden = false;
    box.innerHTML = '<h2 style="font-size:18px;margin-bottom:6px">' + esc(COPY.near) + '</h2><div class="list-rows">' + near.map(function (x) {
      var p = D.pins[x[1]];
      return '<a href="' + p[14] + '" data-i="' + x[1] + '"><span><span class="water-link" style="color:var(--green)">' + esc(p[0]) + '</span><span class="sub">' + esc(p[1]) + " · last stocked " + fmt(p[6]).replace(/, \d{4}$/, "") + '</span></span><span class="num">' + (x[0] < 10 ? x[0].toFixed(1) : Math.round(x[0])) + " mi</span></a>";
    }).join("") + '</div><p class="faint" style="font-size:13px;margin:8px 0 0">' + esc(COPY.privacy) + "</p>";
  }, function () {
    btn.disabled = false; box.hidden = false; box.innerHTML = "<p>" + esc(COPY.denied) + "</p>";
  }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
}

var COPY = { near: tag.dataset.near || "Stocked waters near you", privacy: tag.dataset.nearNote || "", denied: tag.dataset.denied || "" };

function start() {
  var protocol = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocol.tile);
  map = window.__map = new maplibregl.Map({
    container: "gl-map", style: style(), bounds: MAINE, fitBoundsOptions: { padding: 10 },
    maxBounds: [[-74.5, 41.8], [-63.8, 48.8]], minZoom: 4.5, maxZoom: 17,
    // Two fingers to move/zoom on phones and Ctrl+scroll on computers, so the page never gets stuck on the map (Daniel's call).
    cooperativeGestures: true,
    attributionControl: { compact: true }, dragRotate: false, pitchWithRotate: false, touchPitch: false
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  // Add our layers as soon as the style is ready, not on "load": "load" waits for the street map,
  // and if that can't be reached (blocked network) the pins would never draw.
  var ready = false;
  var init = function () {
    if (ready) return; ready = true;
    addOverlays();
    $("map-species").innerHTML = '<button class="pill" type="button" data-sp="-1"><span class="dot" style="background:#CFCBC0"></span>All species</button>' +
      D.species.map(function (s, i) { return '<button class="pill" type="button" data-sp="' + i + '"><span class="dot" style="background:' + s[1] + '"></span>' + s[0] + "</button>"; }).join("");
    $("map-species").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { S.species = +b.dataset.sp; update(); } });
    var go = function (e) {
      var a = e.target.closest("[data-i]"); if (!a) return;
      e.preventDefault(); S.sel = +a.dataset.i; var p = D.pins[S.sel];
      map.flyTo({ center: [p[15], p[16]], zoom: Math.max(map.getZoom(), 10), duration: 700 }); update();
      $("gl-map").scrollIntoView({ behavior: "smooth", block: "nearest" });
      map.once("moveend", function () { pinPopup(S.sel); });
    };
    $("latest").addEventListener("click", go);
    $("near").addEventListener("click", go);
    $("gl-aerial").addEventListener("click", function () {
      S.aerial = !S.aerial;
      map.setLayoutProperty("aerial", "visibility", S.aerial ? "visible" : "none");
      map.setPaintProperty("mask", "fill-opacity", S.aerial ? 0.35 : 0.55);
      this.setAttribute("aria-pressed", S.aerial);
    });
    $("gl-near").addEventListener("click", nearMe);
    $("gl-reset").addEventListener("click", function () { S.county = ""; map.fitBounds(MAINE, { padding: 10, duration: 600 }); update(); });
    S.sel = D.pins.reduce(function (best, p, i) { return best < 0 || p[6] > D.pins[best][6] ? i : best; }, -1);
    update();
  };
  map.on("style.load", init);
  map.on("load", init);
  var warned = false;
  map.on("error", function (e) {  // street map unreachable: say so once, keep pins and aerial photos
    if (e && e.sourceId !== "protomaps" && e.error) console.error("map:", e.error.message || e.error);
    if (warned || !e || e.sourceId !== "protomaps") return;
    warned = true;
    $("gl-note").textContent = tag.dataset.offline || "The street map couldn't load here. Pins and aerial photos still work.";
  });
}

if (!webgl()) {
  fallback();
} else {
  Promise.all([fetch(tag.dataset.src).then(function (r) { return r.json(); }), fetch(tag.dataset.geo).then(function (r) { return r.json(); })])
    .then(function (x) { D = x[0]; G = x[1]; start(); })
    .catch(function () { fallback(); });
}
