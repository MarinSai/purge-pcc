// Carte de situation centrée sur la Chine (projection orthographique rapprochée), cadre de rayon 100.
import { geoOrthographic, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
import fs from 'fs';
const topo = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-110m.json'));
const pays = feature(topo, topo.objects.countries).features;
const chine = pays.filter((f) => f.id === '156');
const autres = { type: 'FeatureCollection', features: pays.filter((f) => f.id !== '156') };
const proj = geoOrthographic().rotate([-104, -36]).scale(205).translate([0, 0]).clipAngle(90)
  .clipExtent([[-104, -104], [104, 104]]).precision(0.3);
const path = geoPath(proj).digits(1);
const p = proj([116.384, 40.242]);
const out = { autres: path(autres), chine: path({ type: 'FeatureCollection', features: chine }), point: p.map((v) => +v.toFixed(1)) };
fs.writeFileSync('src/globe.json', JSON.stringify(out));
console.log(out.point, out.autres.length, out.chine.length);
