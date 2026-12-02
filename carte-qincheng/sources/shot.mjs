import puppeteer from 'puppeteer-core';
const [,, fichier, sortie, largeur = '1040', t = ''] = process.argv;
const b = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox', '--font-render-hinting=none'] });
const p = await b.newPage();
await p.setViewport({ width: +largeur, height: 900, deviceScaleFactor: 1 });
await p.goto('file://' + fichier + (t !== '' ? '?t=' + t : ''), { waitUntil: 'load' });
await new Promise((r) => setTimeout(r, 1500));
await p.screenshot({ path: sortie, fullPage: true });
await b.close();
