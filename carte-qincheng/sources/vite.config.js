import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { viteSingleFile } from 'vite-plugin-singlefile';
const L = process.env.VITE_LANGUE || 'fr';
const TITRES = { fr: 'La prison de Qincheng s’agrandit', es: 'La prisión de Qincheng se amplía', it: 'Il carcere di Qincheng si allarga' };
export default defineConfig({
  plugins: [svelte(), viteSingleFile(), {
    name: 'langue', transformIndexHtml: (h) => h.replace('<html lang="fr">', `<html lang="${L}">`).replace(/<title>.*<\/title>/, `<title>${TITRES[L]}</title>`)
  }],
  build: { outDir: 'dist-' + L, target: 'es2019', cssCodeSplit: false, assetsInlineLimit: 100000000 }
});
