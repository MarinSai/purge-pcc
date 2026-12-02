// Globe de situation (projection orthographique), rayon 100, centré sur Pékin.
import { geoOrthographic, geoPath, geoGraticule } from 'd3-geo';
import { feature } from 'topojson-client';
import fs from 'fs';
const topo = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-110m.json'));
const land = feature(topo, topo.objects.land);
const proj = geoOrthographic().rotate([-112, -32]).scale(100).translate([0, 0]).clipAngle(90).precision(0.4);
const path = geoPath(proj).digits(1);
const p = proj([116.384, 40.242]);
const out = { land: path(land), grille: path(geoGraticule().step([15, 15])()), point: p.map((v) => +v.toFixed(1)) };
fs.writeFileSync('src/globe.json', JSON.stringify(out));
console.log(out.point, out.land.length);
