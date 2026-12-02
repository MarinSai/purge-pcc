<script>
  import { IMAGES, CADRE_IMAGE } from './imagerie.js';
  import { onMount } from 'svelte';
  import D from './data.json';
  import G from './globe.json';
  import { T } from './textes.js';

  /* ------------------------------------------------------------------
     Projection locale en mètres (identique au script de préparation)
     ------------------------------------------------------------------ */
  // Web Mercator en pixels du niveau 20, origine au centre de la prison (calé sur les tuiles d'imagerie)
  const W20 = 256 * 2 ** D.z;
  const P = (lon, lat) => [
    (lon + 180) / 360 * W20 - D.x0,
    (1 - Math.log(Math.tan((lat * Math.PI) / 180) + 1 / Math.cos((lat * Math.PI) / 180)) / Math.PI) / 2 * W20 - D.y0
  ];
  const boite = (lonO, lonE, latS, latN) => {
    const [x0, y1] = P(lonO, latS), [x1, y0] = P(lonE, latN);
    return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  };
  // cadre fixe : la prison, la caserne à l'ouest et les logements du personnel à l'est
  const CADRE_LARGE = boite(116.3783, 116.3893, 40.2386, 40.2452);
  const CADRE_ETROIT = boite(116.3788, 116.3880, 40.2384, 40.2454);

  /* ------------------------------------------------------------------
     Déroulé : quatre états, durées proportionnelles au calendrier
     ------------------------------------------------------------------ */
  // images Esri World Imagery Wayback : Maxar 7 mai 2016 ; Vantor 26 janvier 2026
  const VERSIONS = ['10768', '32246'];
  const ANNEES = ['2016', '2026'];
  const N = VERSIONS.length;
  // déroulé : 2016 seul, fondu vers 2026, puis les travaux achevés, puis les chantiers signalés
  const T_FONDU = 1.6, D_FONDU = 1.8, T_TRAITS = 3.7, T_CHANTIERS = 5.2, D_ANNOT = 0.6;
  const FIN = 6.4;
  const instant = (i) => (i === 0 ? 0 : FIN);

  const borne = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const sortie = (x) => 1 - Math.pow(1 - x, 3);

  let t = 0, lecture = false, lance = false, cw = 0, scene;
  let charges = [0, 0], visible = false, delai = false;
  const charge = (i) => { charges[i] = 1; charges = charges; };
  $: pret = delai || charges.every((n) => n > 0);
  $: if (visible && pret && !lance) { lance = true; jouer(); }

  $: etroit = cw > 0 && cw < 600;
  $: ratio = etroit ? 7 / 10 : 7 / 5;
  function cadrer(b, r) {
    let { x, y, w, h } = b;
    if (w / h < r) { const nw = h * r; x -= (nw - w) / 2; w = nw; }
    else { const nh = w / r; y -= (nh - h) / 2; h = nh; }
    return { x, y, w, h };
  }
  $: vb = cadrer(etroit ? CADRE_ETROIT : CADRE_LARGE, ratio);
  $: upp = cw > 0 ? vb.w / cw : 1; // mètres par pixel
  $: vbTxt = `${vb.x.toFixed(2)} ${vb.y.toFixed(2)} ${vb.w.toFixed(2)} ${vb.h.toFixed(2)}`;

  function etat(t) {
    const tt = borne(t, 0, FIN);
    const f = borne((tt - T_FONDU) / D_FONDU);
    const a = borne((tt - T_TRAITS) / D_ANNOT), b = borne((tt - T_CHANTIERS) / D_ANNOT);
    // opa : images 2016, 2026 ; annot : travaux achevés, chantiers 2026
    const o = { opa: [1 - f, f], annot: [a, b], pos: a + b, date: f < 0.5 ? 0 : 1, k: -1, onde: -1 };
    if (tt >= T_CHANTIERS && tt < T_CHANTIERS + 2) { o.k = 1; o.onde = tt - T_CHANTIERS; }
    else if (tt >= T_TRAITS && tt < T_TRAITS + 2) { o.k = 0; o.onde = tt - T_TRAITS; }
    return o;
  }
  $: E = etat(t);
  $: fini = t >= FIN;
  $: d = E.date;


  // ondes : là où les travaux apparaissent
  const ONDES = [
    [D.c.caserne, D.c.bande, D.c.renove],
    [D.c.cellules, D.c.est, D.c.admin]
  ];

  /* ------------------------------------------------------------------
     Étiquettes et encadrés (lon, lat)
     ------------------------------------------------------------------ */
  const PRISON = P(116.38375, 40.24025);
  const MONTS = { large: P(116.3803, 40.24475), etroit: P(116.3803, 40.24470) };
  const PEKIN = { large: P(116.3868, 40.23905), etroit: P(116.3831, 40.23845) };

  // texte (point d'ancrage), cible ; le filet part du milieu du bloc de texte
  const NOTES = {
    caserne: { xy: P(116.37845, 40.24425), xyE: P(116.37925, 40.23880), cible: P(116.37995, 40.24168), cibleE: P(116.38005, 40.23960), ancre: 'start', des: 1 },
    renove: { xy: P(116.38605, 40.24455), xyE: P(116.38755, 40.24455), cible: P(116.38473, 40.24332), ancre: 'start', ancreE: 'end', des: 1 },
    cellules: { xy: P(116.38285, 40.24478), xyE: P(116.38225, 40.24555), cible: P(116.38337, 40.24332), ancre: 'middle', des: 2 },
    est: { xy: P(116.38905, 40.23960), xyE: P(116.38790, 40.23960), cible: P(116.38745, 40.24258), ancre: 'end', des: 2 }
  };
  let boites = {};
  function mesure(node, opt) {
    let { cle, nom } = opt, prec = '';
    const lire = () => {
      try {
        const b = node.getBBox(); if (!b.width) return;
        const k = [b.x, b.y, b.width, b.height].map((v) => v.toFixed(2)).join();
        if (k !== prec) { prec = k; boites = { ...boites, [nom]: { x: b.x, y: b.y, width: b.width, height: b.height } }; }
      } catch (e) {}
    };
    requestAnimationFrame(lire); if (document.fonts) document.fonts.ready.then(lire);
    return { update(n) { if (n.cle !== cle) { cle = n.cle; requestAnimationFrame(lire); } } };
  }
  // filet coudé à angle droit : du milieu du bloc (haut ou bas selon la cible) jusqu'à la cible
  function filet(b, cible, upp) {
    if (!b) return '';
    const mx = b.x + b.width / 2;
    const dessous = cible[1] > b.y + b.height;
    const y0 = dessous ? b.y + b.height + 4 * upp : b.y - 4 * upp;
    return `${mx},${y0} ${mx},${cible[1]} ${cible[0]},${cible[1]}`;
  }
  const xyN = (n, etroit) => (etroit && n.xyE ? n.xyE : n.xy);
  const ancreN = (n, etroit) => (etroit && n.ancreE ? n.ancreE : n.ancre);
  const cibleN = (n, etroit) => (etroit && n.cibleE ? n.cibleE : n.cible);
  $: visN = (n) => borne((E.pos - n.des + 0.65) / 0.3);

  /* ------------------------------------------------------------------
     Images précalculées (fond et états), affichées en <img>
     ------------------------------------------------------------------ */
  let img = { etats: [] };
  function svgDoc(W, Hh, vb, defs, corps) {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${Hh}" viewBox="${vb}" preserveAspectRatio="xMidYMid slice"><defs>${defs}</defs>${corps}</svg>`;
  }
  const hachure = (id, u, rot, coul, ep) => `<pattern id="${id}" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="scale(${u.toFixed(4)}) rotate(${rot})"><line x1="0" y1="0" x2="0" y2="5" stroke="${coul}" stroke-width="${ep}"/></pattern>`;
  const NS = 'vector-effect="non-scaling-stroke" stroke-linejoin="round"';
  const cuire = (svg) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  // zone mise en avant : rouge 15 %, liseré net doublé de deux halos
  const zone = (d, plein = '.15') =>
    `<path d="${d}" fill="#dd203c" fill-opacity="${plein}"/>` +
    `<path d="${d}" fill="none" stroke="#dd203c" stroke-opacity=".06" stroke-width="9" ${NS}/>` +
    `<path d="${d}" fill="none" stroke="#dd203c" stroke-opacity=".12" stroke-width="5" ${NS}/>` +
    `<path d="${d}" fill="none" stroke="#dd203c" stroke-opacity=".9" stroke-width="1.2" ${NS}/>`;
  // contour net doublé de blanc, lisible sur l'image
  const trait = (d) => `<path d="${d}" fill="#dd203c" fill-opacity=".14"/>` +
    `<path d="${d}" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="3.6" ${NS}/>` +
    `<path d="${d}" fill="none" stroke="#dd203c" stroke-width="1.8" ${NS}/>`;
  const chantier = (d) => `<path d="${d}" fill="url(#hd)"/>` +
    `<path d="${d}" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="3.6" ${NS}/>` +
    `<path d="${d}" fill="none" stroke="#dd203c" stroke-width="1.8" stroke-dasharray="5 3" ${NS}/>`;

  let generation = 0;
  async function preparer(W, Hh, vb, u) {
    const vbS = `${vb.x.toFixed(2)} ${vb.y.toFixed(2)} ${vb.w.toFixed(2)} ${vb.h.toFixed(2)}`;
    const ma = ++generation;
    const defs = `<pattern id="hd" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="scale(${u.toFixed(4)}) rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#fff" stroke-opacity=".55" stroke-width="3.2"/><line x1="0" y1="0" x2="0" y2="6" stroke="#dd203c" stroke-width="1.5"/></pattern>`;
    const caserne = trait(D.caserneEnceinte) + trait(D.bandeEnceinte);
    const renove = trait(`${D.renove}${D.enclos}`);
    const couches = [caserne + renove, chantier(D.cellules) + chantier(D.est) + chantier(D.admin)];
    const etats = couches.map((c) => (c ? cuire(svgDoc(W, Hh, vbS, defs, c)) : null));
    await Promise.all(etats.filter(Boolean).map((src) => { const im = new Image(); im.src = src; return im.decode ? im.decode().catch(() => {}) : Promise.resolve(); }));
    if (ma === generation) img = { etats };
  }
  let minuteur = 0, cleImg = '';
  $: if (cw > 0) {
    const cle = cw + (etroit ? 'e' : 'l');
    if (cle !== cleImg) {
      cleImg = cle; clearTimeout(minuteur);
      const W = cw, Hh = Math.round(cw / ratio), v = vb, u = upp;
      minuteur = setTimeout(() => preparer(W, Hh, v, u), img.etats.length ? 180 : 0);
    }
  }

  /* ------------------------------------------------------------------
     Lecture
     ------------------------------------------------------------------ */
  let dernier = 0, raf = 0;
  function image(maint) {
    const dt = dernier ? Math.min(0.05, (maint - dernier) / 1000) : 0;
    dernier = maint;
    if (lecture) { t = Math.min(FIN, t + dt); if (t >= FIN) lecture = false; }
    raf = lecture ? requestAnimationFrame(image) : 0;
  }
  function jouer() { if (!lecture) { lecture = true; dernier = 0; if (!raf) raf = requestAnimationFrame(image); } }
  function bouton() {
    if (lecture) lecture = false;
    else { if (t >= FIN) t = 0; lance = true; jouer(); }
  }
  function aller(i) { lecture = false; lance = true; t = instant(i); }

  onMount(() => {
    const q = new URLSearchParams(location.search);
    const reduit = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (q.has('t')) { t = +q.get('t') || 0; lance = true; return; }
    if (reduit) { t = FIN; lance = true; return; }
    setTimeout(() => (delai = true), 3000);
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver((es) => {
        if (es[0].isIntersecting) { visible = true; io.disconnect(); }
      }, { threshold: 0.35 });
      io.observe(scene);
      return () => io.disconnect();
    }
    visible = true;
  });
</script>

<main class="bloc">
  <header class="tete">
    <h1>{T.titre}</h1>
    <p class="chapo">{T.chapo}</p>
  </header>

  <ul class="cle" aria-label="Clé de lecture">
    <li><svg width="18" height="14" viewBox="0 0 18 14" aria-hidden="true"><rect x="1.5" y="1.5" width="15" height="11" fill="rgba(221,32,60,.14)" stroke="#dd203c" stroke-width="1.6"/></svg>{T.cle[0]}</li>
    <li><svg width="18" height="14" viewBox="0 0 18 14" aria-hidden="true"><defs><pattern id="cleh1" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="4" stroke="#dd203c" stroke-width="1.4"/></pattern></defs><rect x="1.5" y="1.5" width="15" height="11" fill="url(#cleh1)" stroke="#dd203c" stroke-width="1.3" stroke-dasharray="3 2"/></svg>{T.cle[1]}</li>
  </ul>

  <div class="repere">
    <p class="quand"><span class="jour">{T.dates[d]}</span><span class="net" class:neutre={d === 0}>{T.phases[d]}</span></p>
    <div class="commandes">
    <div class="annees">
      {#each ANNEES as a, i}
        <button type="button" class:actif={d === i} on:click={() => aller(i)} aria-label={T.aller(T.courts[i])} aria-current={d === i ? 'true' : null}>{a}</button>
      {/each}
    </div>
    <button class="rejouer" type="button" on:click={bouton}>
      {#if lecture}
        <svg width="11" height="11" viewBox="0 0 14 14" aria-hidden="true"><rect x="2" y="1" width="3.6" height="12" fill="currentColor" /><rect x="8.4" y="1" width="3.6" height="12" fill="currentColor" /></svg>{T.pause}
      {:else if fini}
        <svg width="13" height="13" viewBox="0 0 16 16" aria-hidden="true"><path d="M13.2 8a5.2 5.2 0 1 1-1.6-3.75" fill="none" stroke="currentColor" stroke-width="1.6" /><path d="M12.9 1.2v3.6H9.3" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>{T.rejouer}
      {:else}
        <svg width="11" height="11" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 1 L13 7 L3 13 Z" fill="currentColor" /></svg>{T.lire}
      {/if}
    </button>
    </div>
  </div>

  <div class="scene" bind:this={scene} bind:clientWidth={cw} style="aspect-ratio:{etroit ? '7 / 10' : '7 / 5'}">
    {#if cw > 0}
    <!-- 1. images satellites intégrées (Esri Wayback), fondues l'une dans l'autre -->
    <div class="couche" role="img" aria-label={T.carte}>
      {#each VERSIONS as v, i}
        <svg class="couche anime image" viewBox={vbTxt} preserveAspectRatio="xMidYMid slice" aria-hidden="true"
             style="opacity:{E.opa[i].toFixed(3)};visibility:{E.opa[i] > 0.002 ? 'visible' : 'hidden'}">
          <image href={IMAGES[v]} x={CADRE_IMAGE.x} y={CADRE_IMAGE.y} width={CADRE_IMAGE.w} height={CADRE_IMAGE.h} preserveAspectRatio="none" on:load={() => charge(i)} on:error={() => charge(i)} />
        </svg>
      {/each}
      <!-- 2. annotations précalculées -->
      {#each img.etats as src, i}
        {#if src}<img class="couche anime" {src} alt="" style="opacity:{E.annot[i].toFixed(3)};visibility:{E.annot[i] > 0.002 ? 'visible' : 'hidden'}" />{/if}
      {/each}
    </div>
    <div class="voile"></div>

    <svg class="couche" viewBox={vbTxt} preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {#if E.k >= 0}
        {#each ONDES[E.k] as c}
          {#each [0, 0.45] as retard}
            {@const p = borne((E.onde - retard) / 1.25)}
            {#if p > 0 && p < 1}
              <circle cx={c[0]} cy={c[1]} r={((8 + 34 * sortie(p)) * upp).toFixed(2)} class="onde" opacity={(0.75 * (1 - p)).toFixed(3)} />
            {/if}
          {/each}
        {/each}
      {/if}
    </svg>

    <svg class="couche textes" viewBox={vbTxt} preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <text class="monts" font-size={(12 * upp).toFixed(3)} stroke-width={(3 * upp).toFixed(3)} text-anchor="middle">
        {#each T.monts as l, j}<tspan x={(etroit ? MONTS.etroit : MONTS.large)[0]} y={(etroit ? MONTS.etroit : MONTS.large)[1] + j * 14.5 * upp}>{l}</tspan>{/each}
      </text>
      <text class="lieu" x={PRISON[0]} y={PRISON[1]} font-size={((etroit ? 15 : 17) * upp).toFixed(3)} stroke-width={(3.6 * upp).toFixed(3)} text-anchor="middle">{T.prison}</text>
      <g class="pekin" transform="translate({(etroit ? PEKIN.etroit : PEKIN.large)[0]} {(etroit ? PEKIN.etroit : PEKIN.large)[1]})">
        <path d="M0,{-9 * upp} L0,{6 * upp} M{-3.5 * upp},{2.5 * upp} L0,{6.5 * upp} L{3.5 * upp},{2.5 * upp}" stroke-width={(1.2 * upp).toFixed(3)} />
        <text x={7 * upp} y={1.5 * upp} font-size={(12 * upp).toFixed(3)} stroke-width={(3.2 * upp).toFixed(3)}>{T.pekin}</text>
      </g>

      {#each Object.entries(NOTES) as [nom, n]}
        {@const o = visN(n)}
        {#if o > 0.002}
          {@const xy = xyN(n, etroit)}
          {@const an = ancreN(n, etroit)}
          {@const lignes = T[nom]}
          {@const ci = cibleN(n, etroit)}
          {@const pts = filet(boites[nom], ci, upp)}
          <g opacity={o.toFixed(3)}>
            {#if pts}<polyline class="filet fond" points={pts} /><polyline class="filet" points={pts} /><circle class="bout" cx={ci[0]} cy={ci[1]} r={2.3 * upp} />{/if}
            <g use:mesure={{ nom, cle: upp + '' + etroit }}>
              <text class="note-titre" text-anchor={an} x={xy[0]} y={xy[1]} font-size={(14 * upp).toFixed(3)} stroke-width={(3.4 * upp).toFixed(3)}>{lignes[0]}</text>
              {#if lignes.length === 3}
                <text class="note-chiffre" class:gris={nom === 'renove'} text-anchor={an} x={xy[0]} y={xy[1] + 18 * upp} font-size={(15 * upp).toFixed(3)} stroke-width={(3.4 * upp).toFixed(3)}>{lignes[1]}</text>
                {#if !etroit}<text class="note-texte" text-anchor={an} x={xy[0]} y={xy[1] + 33 * upp} font-size={(12 * upp).toFixed(3)} stroke-width={(3.2 * upp).toFixed(3)}>{lignes[2]}</text>{/if}
              {:else if !etroit}
                <text class="note-texte" text-anchor={an} x={xy[0]} y={xy[1] + 16 * upp} font-size={(12 * upp).toFixed(3)} stroke-width={(3.2 * upp).toFixed(3)}>{lignes[1]}</text>
              {/if}
            </g>
          </g>
        {/if}
      {/each}
    </svg>

    <div class="globe" aria-hidden="true"><svg viewBox="-102 -102 204 204">
      <circle r="100" class="g-mer" />
      <path d={G.land} class="g-terre" />
      <path d={G.grille} class="g-grille" />
      <circle cx={G.point[0]} cy={G.point[1]} r="13" class="g-halo" />
      <circle cx={G.point[0]} cy={G.point[1]} r="6.5" class="g-point" />
    </svg></div>

    <div class="echelle" aria-hidden="true"><span>100 m</span><i style="width:{(100 / D.mpu / upp).toFixed(1)}px"></i></div>
    {/if}
  </div>

  <p class="source">{T.source}</p>
</main>

<style>
  .bloc{max-width:1040px;margin:0 auto;padding:6px var(--marge) 10px;display:flex;flex-direction:column;gap:14px}
  .tete{display:flex;flex-direction:column;gap:6px}
  h1{font-family:var(--titre);font-weight:700;font-size:clamp(21px,3.3vw,28px);line-height:1.16;text-wrap:balance}
  .chapo{font-size:15px;line-height:1.4;color:var(--gris);max-width:70ch}

  .cle{list-style:none;display:flex;flex-wrap:wrap;gap:6px 18px;font-size:12.5px;line-height:1.3;color:#3b3b40}
  .cle li{display:flex;align-items:center;gap:6px;white-space:nowrap}
  .cle svg{flex:none;display:block}

  .repere{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:-4px;min-height:28px}
  .quand{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 14px}
  .jour{font-family:var(--titre);font-weight:700;font-size:22px;line-height:1.2}
  .net{font-size:14.5px;font-weight:600;color:var(--rouge)}
  .net.neutre{color:var(--gris);font-weight:500}
  .rejouer{flex:none;display:inline-flex;align-items:center;gap:6px;min-height:32px;padding:0 2px;border:0;background:none;font:inherit;font-size:13px;
           color:var(--gris);cursor:pointer;-webkit-tap-highlight-color:transparent}
  .rejouer:hover{color:var(--encre)}
  .rejouer svg{display:block}

  .scene{position:relative;line-height:0;overflow:hidden;background:#e4e1dc}
  .voile{position:absolute;inset:0;pointer-events:none;box-shadow:inset 0 0 14px 4px rgba(255,255,255,.85)}
  .couche{position:absolute;inset:0;display:block;width:100%;height:100%}
  img.couche{object-fit:fill;pointer-events:none;user-select:none}
  .anime{will-change:opacity;backface-visibility:hidden}

  .onde{fill:none;stroke:#dd203c;stroke-width:1.6;vector-effect:non-scaling-stroke}

  .textes text{font-family:var(--texte);fill:#fff}
  text.monts{font-style:italic;fill:#fff;paint-order:stroke;stroke:#1e2a1e;stroke-opacity:.55;stroke-linejoin:round}
  .textes text.lieu{font-family:var(--titre);font-weight:700;paint-order:stroke;stroke:#101010;stroke-opacity:.55;stroke-linejoin:round}
  .pekin path{fill:none;stroke:#fff}
  .pekin text{font-weight:500;paint-order:stroke;stroke:#101010;stroke-opacity:.6;stroke-linejoin:round}
  .filet{fill:none;stroke:#fff;stroke-width:1;vector-effect:non-scaling-stroke;stroke-linejoin:round}
  .filet.fond{stroke:#101010;stroke-opacity:.45;stroke-width:3}
  .bout{fill:#fff;stroke:#101010;stroke-opacity:.6;stroke-width:1.2;vector-effect:non-scaling-stroke}
  .textes text.note-titre{font-family:var(--titre);font-weight:700;paint-order:stroke;stroke:#101010;stroke-opacity:.6;stroke-linejoin:round}
  text.note-chiffre{font-weight:600;fill:#ff9aa8;paint-order:stroke;stroke:#101010;stroke-opacity:.6;stroke-linejoin:round;font-variant-numeric:lining-nums}
  text.note-chiffre.gris{fill:#fff}
  text.note-texte{font-weight:400;paint-order:stroke;stroke:#101010;stroke-opacity:.6;stroke-linejoin:round}
  svg.image{filter:brightness(1.07) saturate(.92)}

  .globe{position:absolute;top:12px;right:12px;width:86px;height:86px;border-radius:50%;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.22)}
  .globe svg{display:block;width:100%;height:100%}
  .g-mer{fill:#fff}
  .g-terre{fill:#d9d9d9}
  .g-grille{fill:none;stroke:#fff;stroke-width:1.1;stroke-opacity:.9}
  .g-point{fill:#dd203c;stroke:#fff;stroke-width:2}
  .g-halo{fill:#dd203c;fill-opacity:.18}
  .echelle{position:absolute;left:12px;bottom:12px;display:flex;flex-direction:column;gap:3px;font-size:11.5px;line-height:1;color:#fff;text-shadow:0 0 3px rgba(0,0,0,.8)}
  .echelle i{display:block;height:1.5px;background:#fff;box-shadow:0 0 2px rgba(0,0,0,.7)}

  .commandes{display:flex;align-items:center;gap:14px}
  .annees{display:flex;gap:2px}
  .annees button{border:0;background:none;font:inherit;font-size:13px;font-variant-numeric:tabular-nums;color:var(--gris);padding:6px 6px;min-height:32px;cursor:pointer;
                 border-bottom:2px solid transparent;-webkit-tap-highlight-color:transparent}
  .annees button:hover{color:var(--encre)}
  .annees button.actif{color:var(--encre);font-weight:600;border-bottom-color:var(--rouge)}
  button:focus-visible{outline:2px solid #1f4aa8;outline-offset:3px}
  .source{font-size:12px;line-height:1.45;color:var(--gris);border-top:1px solid var(--filet);padding-top:10px}

  @media (max-width:600px){
    .bloc{gap:12px}
    .chapo{font-size:14px}
    .cle{gap:5px 14px;font-size:12px}
    .quand{flex-direction:column;gap:1px;min-height:45px}
    .jour{font-size:20px}
    .net{font-size:13.5px}
    .globe{width:70px;height:70px;top:10px;right:10px}
    .repere{align-items:flex-start}
    .commandes{flex-direction:column;align-items:flex-end;gap:0}
    .annees button{padding:4px 4px;min-height:28px;font-size:12.5px}
  }
</style>
