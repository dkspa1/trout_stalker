// Shared by the statewide map (map2.js) and the small lake-page maps (lakemap.js), so they always look alike.
// Uses the global `basemaps` (assets/vendor/basemaps-5.7.2.js). Recency by shade only; hues belong to species.
export var INK = "#16201B", PAPER = "#F1EFE9", LINE = "#B9B4A8";

export function style(tiles) {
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
      protomaps: { type: "vector", url: "pmtiles://" + tiles, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · <a href="https://protomaps.com">Protomaps</a>' },
      aerial: { type: "raster", tileSize: 256, maxzoom: 16, attribution: "USGS The National Map: Orthoimagery",
        tiles: ["https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}"] }
    },
    layers: layers
  };
}


export function diamond() {
  var n = 22, c = document.createElement("canvas"); c.width = c.height = n;
  var x = c.getContext("2d");
  x.translate(n / 2, n / 2); x.rotate(Math.PI / 4);
  x.fillStyle = "#FFFFFF"; x.strokeStyle = INK; x.lineWidth = 3;
  x.fillRect(-6, -6, 12, 12); x.strokeRect(-6, -6, 12, 12);
  return x.getImageData(0, 0, n, n);
}
