Third-party files for the zoomable map (site/assets/map2.js). Served by our own site, not a CDN.

maplibre-6.21.0/      MapLibre GL JS 6.21.0 (BSD-3-Clause, LICENSE.txt in the folder). Map engine.
pmtiles-4.5.0.js      PMTiles 4.5.0 (BSD-3-Clause, github.com/protomaps/PMTiles). Reads the map file in pieces.
basemaps-5.7.2.js     Protomaps basemaps 5.7.2 (BSD-3-Clause, github.com/protomaps/basemaps). Map style layers.
fonts/                Noto Sans label glyphs from github.com/protomaps/basemaps-assets (SIL Open Font License, OFL.txt).
                      Only the Latin ranges (0-255, 256-511, 8192-8447) are kept.

To upgrade one: npm install it in a scratch folder and copy the same files into a new versioned folder or name,
then update the paths in site/templates/map.html and site/assets/map2.js.
Map data: © OpenStreetMap contributors (ODbL), cut by .github/workflows/map-tiles.yml. Aerial photos: USGS (public domain).
