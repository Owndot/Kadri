  // ---------- Oberfläche: ein schwebender "Player"-Button ----------
  const CSS = `
:host{all:initial;color-scheme:only light !important;--font:system-ui,-apple-system,"SamsungOne",Roboto,sans-serif}
*{color-scheme:only light !important;forced-color-adjust:none}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
.pill{position:fixed;top:0;left:0;display:flex;align-items:center;gap:2px;height:48px;padding:0 3px;border-radius:24px;
 background:rgba(28,30,40,.36);
 -webkit-backdrop-filter:var(--lens,blur(0px)) blur(var(--gb,12px)) saturate(1.4) brightness(1.1);backdrop-filter:var(--lens,blur(0px)) blur(var(--gb,12px)) saturate(1.4) brightness(1.1);
 color:#fff;box-shadow:0 6px 20px rgba(0,0,0,.28),0 1px 3px rgba(0,0,0,.18);
 opacity:0;transform:translateY(-4px) scale(.96);transform-origin:top right;transition:opacity .22s ease,transform .32s cubic-bezier(.34,1.56,.64,1);
 pointer-events:none;z-index:2147483647;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}
/* Weiße Glaskante rundum: oben links und unten rechts hell, mit leichtem Farbsaum – auch auf dunklen Seiten sichtbar */
/* Helle Glasteile werden dunkel gezeichnet und per invert(1) umgedreht: so bleiben sie weiß, auch wenn der Browser
   Webseiten zwangsweise abdunkelt (Vivaldi/Chrome "Dunkle Webseiten" dunkelt nur helle Farben ab, dunkle lässt er stehen) */
.pill::before{content:"";position:absolute;inset:0;z-index:1;border-radius:inherit;padding:.8px;filter:invert(1);background:linear-gradient(135deg,rgba(0,0,0,.66) 0%,rgba(0,0,0,.26) 12%,rgba(0,0,0,0) 30%,rgba(0,0,0,0) 68%,rgba(50,27,0,.10) 82%,rgba(0,0,0,.32) 100%);-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;pointer-events:none}
/* Glanz oben links + Lichtsaum unten rechts */
.pill::after{content:"";position:absolute;inset:0;border-radius:inherit;filter:invert(1);background:radial-gradient(85% 55% at 24% 0%,rgba(0,0,0,.15),rgba(0,0,0,0) 60%),radial-gradient(55% 45% at 80% 108%,rgba(0,0,0,.08),rgba(0,0,0,0) 65%),linear-gradient(180deg,rgba(0,0,0,.07),rgba(0,0,0,.02) 50%,rgba(0,0,0,.05));box-shadow:inset 0 1px 0 rgba(0,0,0,.22),inset 0 -1px 0 rgba(0,0,0,.06),inset 0 0 12px rgba(0,0,0,.05);pointer-events:none}
.pill.on{opacity:1;transform:none;pointer-events:auto;touch-action:none}
.pill.on.scrolling{opacity:0;transform:translateY(-4px) scale(.96);pointer-events:none;transition:opacity .12s ease,transform .12s ease}
.pill.snap{transition:left .24s cubic-bezier(.2,.8,.2,1),top .24s cubic-bezier(.2,.8,.2,1),opacity .2s ease,transform .3s cubic-bezier(.34,1.56,.64,1)}
.pill.drag{opacity:1 !important;transform:scale(1.06);box-shadow:0 16px 36px rgba(0,0,0,.40);transition:none}
.pill .pb{all:unset;position:relative;z-index:1;display:flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:21px;cursor:pointer;color:#fff;-webkit-touch-callout:none;transition:transform .28s cubic-bezier(.34,1.56,.64,1),background .15s ease}
.pill .pb:active{transform:scale(.86)}
.pill:active{-webkit-backdrop-filter:var(--lens,blur(0px)) blur(var(--gb,12px)) saturate(1.6) brightness(1.45);backdrop-filter:var(--lens,blur(0px)) blur(var(--gb,12px)) saturate(1.6) brightness(1.45)}
.pill .pb:focus-visible{outline:2px solid #fff;outline-offset:1px}
.pill svg{width:23px;height:23px;fill:currentColor;flex:none;filter:drop-shadow(0 1px 1.5px rgba(0,0,0,.55)) drop-shadow(0 0 3px rgba(0,0,0,.25))}
/* feine Trennlinie zwischen den zwei Symbolen */
.pill .dl::after{content:"";position:absolute;left:-1px;top:11px;bottom:11px;width:1px;background:linear-gradient(transparent,rgba(255,255,255,.28),transparent)}
/* HD gefunden: kleiner eisblauer Punkt */
.pill .hdot{position:absolute;top:8px;right:7px;width:7px;height:7px;border-radius:50%;background:#641800;box-shadow:0 0 8px rgba(100,24,0,.9);filter:invert(1);opacity:0;transform:scale(.4);transition:opacity .2s ease,transform .3s cubic-bezier(.34,1.56,.64,1)}
.pill.hd .hdot{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){.pill,.pill .pb,.pill .hdot{transition:opacity .15s ease !important}}
/* Download-Auswahl: Bottom-Sheet über abgedunkeltem Hintergrund (Größe/Lage per visualViewport, siehe 105). Dieselbe
   Sprache wie die Menüs im Player: dezentes Glas (wenig Weichzeichner), runde Ecken, Systemschrift, Unterzeilen gedämpft;
   Griff oben, Titel und „Schließen“ stehen fest, nur die Liste scrollt (alle Qualitäten erreichbar), Einträge ≥ 48 px */
.dlo{position:fixed;left:0;top:0;width:100vw;height:100vh;height:100dvh;z-index:2147483647;display:flex;align-items:flex-end;justify-content:center;
 background:rgba(0,0,0,.34);pointer-events:auto;touch-action:manipulation}
.dlm{position:relative;box-sizing:border-box;width:100%;max-width:560px;max-height:min(78%,calc(100% - 12px));display:flex;flex-direction:column;overflow:hidden;
 padding:6px 8px max(8px,env(safe-area-inset-bottom,0px));border-radius:22px 22px 0 0;background:rgba(30,32,42,.9);
 -webkit-backdrop-filter:blur(10px) saturate(1.3);backdrop-filter:blur(10px) saturate(1.3);color:#fff;
 box-shadow:0 -6px 24px rgba(0,0,0,.34),inset 0 1px 0 rgba(255,255,255,.1);font:500 15px/1.25 var(--font);touch-action:pan-y;overscroll-behavior:contain}
.dlm.used .dli{pointer-events:none}
.dlm .dlg{flex:none;width:36px;height:4px;border-radius:2px;margin:2px auto 6px;background:rgba(255,255,255,.34)}
.dlm .dlh{flex:none;padding:0 12px 6px;font:600 13px/1.3 var(--font);color:rgba(255,255,255,.66)}
.dlm .dll{flex:1 1 auto;min-height:0;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;display:flex;flex-direction:column;gap:2px;touch-action:pan-y}
.dlm .dli{all:unset;box-sizing:border-box;min-height:48px;display:flex;flex-direction:column;justify-content:center;gap:1px;padding:7px 14px;border-radius:14px;cursor:pointer;color:#fff;flex-shrink:0;font:500 15px/1.25 var(--font)}
.dlm .dli:active,.dlm .dli:focus-visible{background:rgba(255,255,255,.12)}
.dlm .dli small{font:400 12.5px/1.3 var(--font);color:rgba(255,255,255,.66)}
.dlm .dli.info{cursor:default;color:rgba(255,255,255,.86);font-size:14px}
.dlm .dlw{flex:none;padding:2px 14px 8px;font:500 13.5px/1.3 var(--font);color:rgba(255,255,255,.86)}
.dlm.wait .dli:not(.dlx){opacity:.45;pointer-events:none}
.dlm.wait .dlx{pointer-events:auto}
.dlm .dlx{flex:none;align-items:center;margin-top:4px;color:rgba(255,255,255,.74);font-size:14px}
/* Speichern-Blatt (src/096), gleich auf der Seite und im Player: Video, ein Knopf, höchstens drei Ziele; „Mehr“ als eigene Ansicht */
.dls{position:relative;z-index:1;padding:4px 10px 8px;color:#fff;font:400 14px/1.35 var(--font);text-align:left}
.dls .dsr,.dls.m .dsm{display:none}
.dls.m .dsr{display:block}
.dls .dsb{all:unset;box-sizing:border-box;cursor:pointer;color:#fff;-webkit-tap-highlight-color:transparent;display:flex;align-items:center;overflow-wrap:anywhere}
.dls .dsb:focus-visible{outline:2px solid #fff;outline-offset:2px}
.dls .dsb svg{flex:none;width:24px;height:24px;fill:currentColor;display:block}
.dls .dhd{display:flex;align-items:center;gap:14px;min-height:48px;margin:0 0 14px;padding-right:40px}
.vmenu .dls .dhd{padding-right:0}
.dls .dpic{flex:none;height:60px;width:auto;border-radius:10px;background:#000}
.dls .dht{min-width:0;display:flex;flex-direction:column;gap:3px}
.dls .dht b{font:600 16px/1.3 var(--font);display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}
.dls .dht span{font-size:13.5px;color:rgba(255,255,255,.76);font-variant-numeric:tabular-nums}
.dls .dnote{all:unset;box-sizing:border-box;display:flex;flex-direction:column;gap:2px;margin:0 0 14px;font:500 14px/1.35 var(--font);color:#fff}
.dls .dnote small{margin:0;font:400 13px/1.35 var(--font);color:rgba(255,255,255,.76);font-variant-numeric:tabular-nums}
.dls .dgo,.dls .dstop{width:fit-content;min-width:190px;max-width:100%;margin:0 auto;justify-content:center;gap:8px;min-height:48px;padding:4px 26px 4px 22px;border:2px solid transparent;border-radius:24px;background-clip:padding-box;font:600 15px/1.2 var(--font)}   /* sichtbar 44 px, Tippfläche 48 px */
.dls .dgo svg{width:20px;height:20px}
.dls .dsb.dgo{background-color:#fff;color:#1b1d22;text-shadow:none}
.dls .dsb.dgo:active,.dls .dsb.dgo:focus-visible{background-color:#dfe2e8}
.dls .dsb.dgo:disabled{opacity:.5;cursor:default}
.dls .dsb.dstop{padding:4px 24px;background-color:rgba(255,255,255,.16)}
.dls .dsb.dstop:active{background-color:rgba(255,255,255,.28)}
.dls .dhow{margin:4px 0 0;text-align:center;font-size:12.5px;color:rgba(255,255,255,.76)}
.dls .dhow.dlw{padding:0;color:#fff;font:500 13.5px/1.35 var(--font)}
.dls .dts{display:flex;justify-content:space-evenly;gap:8px;margin-top:18px}
.dls .dti{flex:0 1 104px;min-width:0;flex-direction:column;justify-content:flex-start;gap:7px;font:400 13px/1.25 var(--font);text-align:center;border-radius:14px}
.dls .dti i{flex:none;width:52px;height:52px;border-radius:26px;background:rgba(255,255,255,.14);display:grid;place-items:center}
.dls .dti:active i{background:rgba(255,255,255,.28)}
.dls .dsb.dti:active{background:transparent}
.dls .dbk{gap:12px;min-height:48px;padding:0 14px 0 0;border-radius:14px;font:600 17px/1.2 var(--font)}
.dls .dgr{margin:16px 0 4px;display:flex;flex-direction:column;gap:1px}
.dls .dbk+.dgr{margin-top:8px}
.dls .dgr b{font:600 13px/1.35 var(--font);color:rgba(255,255,255,.76)}
.dls .dgr small{font:400 13px/1.35 var(--font);color:rgba(255,255,255,.76)}
.dls .dro{width:100%;gap:16px;min-height:54px;padding:7px 0;border-radius:14px;font:500 16px/1.25 var(--font)}
.dls .dro>span{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.dls .dro small{margin:0;font:400 13px/1.35 var(--font);color:rgba(255,255,255,.76)}
.dls .dro svg:last-child:not(:first-child){width:22px;height:22px;opacity:.8}
.dls .dlx{position:absolute;right:0;top:0;margin:0;padding:0;width:48px;height:48px;justify-content:center;border-radius:24px;opacity:.8}
.diag{position:fixed;overflow:auto;left:10px;right:10px;top:10%;bottom:10%;display:flex;flex-direction:column;gap:8px;background:#161616;color:#eee;border-radius:18px;padding:12px;font:13px/1.35 var(--font);box-shadow:0 10px 40px rgba(0,0,0,.5);z-index:2147483647;pointer-events:auto}
.vp .diag{top:max(10%,calc(76px + var(--evp-st,env(safe-area-inset-top,0px))))}
.vp:not(.locked):has(> .diag) .vtop > .vb:first-child{visibility:visible;opacity:1;pointer-events:auto}
.diag button:disabled{opacity:.55;cursor:wait}
.diag [role=status]:empty{display:none}
.diag .dh{font-weight:700;font-size:15px}
.diag textarea{flex:1;min-height:48px;min-width:0;width:100%;-webkit-user-select:text;user-select:text;background:#000;color:#9f9;border:0;border-radius:10px;padding:8px;font:11px/1.35 monospace;resize:none}
.diag .db{display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end}
.diag button{all:unset;overflow-wrap:anywhere;background:#3478f6;color:#fff;border-radius:16px;padding:8px 16px;font:600 14px var(--font);cursor:pointer}
.diag button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.toast{position:fixed;left:50%;bottom:72px;transform:translate(-50%,10px);background:rgba(100,108,130,.44);-webkit-backdrop-filter:blur(18px) saturate(1.4) brightness(1.12);backdrop-filter:blur(18px) saturate(1.4) brightness(1.12);box-shadow:0 10px 28px rgba(0,0,0,.5);text-shadow:0 1px 2px rgba(0,0,0,.45);color:#fff;font:500 14px/1.3 var(--font);padding:11px 18px;border-radius:22px;opacity:0;transition:opacity .2s,transform .2s;pointer-events:none;max-width:86vw;text-align:center;z-index:2147483647}
.toast::before,.toast::after{content:"";position:absolute;inset:0;border-radius:inherit;z-index:-1;filter:invert(1);pointer-events:none}
.toast::before{border:1px solid rgba(0,0,0,.62);z-index:0}
.toast::after{background:linear-gradient(155deg,rgba(0,0,0,.34),rgba(0,0,0,.14) 45%,rgba(0,0,0,.2));box-shadow:0 0 24px rgba(0,0,0,.18),inset 0 1px 1px rgba(0,0,0,.7)}
.toast.on{opacity:1;transform:translate(-50%,0)}
/* Karte „Video wird im Browser gespeichert“ (src/095): fester dunkler Grund, auf hellen wie dunklen Seiten lesbar */
.bsc{position:fixed;left:50%;bottom:max(12px,env(safe-area-inset-bottom,0px));transform:translateX(-50%);width:min(420px,calc(100vw - 24px));box-sizing:border-box;display:none;flex-direction:column;gap:6px;
 padding:12px 14px;border-radius:18px;background:rgba(30,32,42,.96);color:#fff;box-shadow:0 8px 28px rgba(0,0,0,.4);font:500 14px/1.35 var(--font);z-index:2147483646;pointer-events:auto;text-align:left}
.bsc.on{display:flex}
.bsc .bst{display:flex;align-items:center;gap:8px}
.bsc b{flex:1;font:600 15px/1.3 var(--font)}
.bsc .bsl{font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.bsc small{font:400 12.5px/1.35 var(--font);color:rgba(255,255,255,.74)}
.bsc .bsp{height:5px;border-radius:3px;background:rgba(255,255,255,.2);overflow:hidden}
.bsc .bsp i{display:block;height:100%;width:2%;border-radius:3px;background:#6ea8ff;transition:width .3s}
.bsc[data-state=done] .bsp i{background:#5fd08a}
.bsc[data-state=fail] .bsp{display:none}
.bsc button{all:unset;cursor:pointer;-webkit-tap-highlight-color:transparent}
.bsc .bsr{display:flex;flex-flow:row-reverse wrap;gap:8px}
.bsc .bsb{min-height:36px;display:flex;align-items:center;padding:0 14px;border-radius:18px;background:rgba(255,255,255,.16);font:600 14px var(--font)}
.bsc .bsx{min-width:36px;min-height:36px;margin:-6px -8px -6px 0;display:flex;align-items:center;justify-content:center;font:500 16px var(--font)}
.bsc button:focus-visible{outline:2px solid #fff;outline-offset:1px}
:host(.saving) .toast:not(.g){bottom:176px}
/* Design „Schlicht“ (Einstellungen → Design): helles Milchglas wie Android One UI – keine Glaskante, kein Glanz,
   keine Lupe; das Bild dahinter scheint hell und farbig durch, Schrift/Symbole mit leichtem Schatten gut lesbar */
:host(.flat) .g,:host(.flat) .vb.g,:host(.flat) .pill,:host(.flat) .toast{background:rgba(255,255,255,.17)!important;
 -webkit-backdrop-filter:blur(22px) saturate(1.7) brightness(1.06)!important;backdrop-filter:blur(22px) saturate(1.7) brightness(1.06)!important;
 box-shadow:0 2px 14px rgba(0,0,0,.16)!important}
:host(.flat) .toast:not(.g){background:rgba(52,54,64,.92)!important}   /* auf der Seite: weiße Schrift bleibt auch auf Weiß lesbar */
:host(.flat) .g::before,:host(.flat) .g::after,:host(.flat) .pill::before,:host(.flat) .pill::after,:host(.flat) .toast::before,:host(.flat) .toast::after{display:none!important}

:host(.flat) .vb.g:active,:host(.flat) .vchip:active{background:rgba(255,255,255,.32)!important}
/* Play/±10 mitten im Bild: zurückhaltend – das Video scheint deutlich durch, das Symbol trägt */
:host(.flat) .vmid .g{background:rgba(255,255,255,.05)!important;-webkit-backdrop-filter:blur(2.5px) saturate(1.1)!important;backdrop-filter:blur(2.5px) saturate(1.1)!important;box-shadow:0 1px 6px rgba(0,0,0,.08)!important}
:host(.flat) .vmid .g svg{filter:drop-shadow(0 1px 3px rgba(0,0,0,.55))}
:host(.flat) .vmenu{background:rgba(72,74,84,.46)!important;-webkit-backdrop-filter:blur(30px) saturate(1.6) brightness(1.04)!important;backdrop-filter:blur(30px) saturate(1.6) brightness(1.04)!important}
:host(.flat) .vmenu:has(.dls){background:rgba(44,46,54,.72)!important}   /* kleine Texte des Blatts auch über hellen Bildern lesbar */
:host(.flat) .vmi,:host(.flat) .vmh,:host(.flat) .toast{text-shadow:0 1px 2px rgba(0,0,0,.4)}
:host(.flat) .vside{background:rgba(255,255,255,.17)!important}
/* Download-Auswahl im Design „Schlicht“: wie das Player-Menü, aber dichter (Text über der Seite gut lesbar) */
:host(.flat) .dlm{background:rgba(72,74,84,.78)!important;-webkit-backdrop-filter:blur(16px) saturate(1.5)!important;backdrop-filter:blur(16px) saturate(1.5)!important;box-shadow:0 -2px 14px rgba(0,0,0,.18)!important}
:host(.flat) .dlm .dli,:host(.flat) .dlm .dlh,:host(.flat) .dls{text-shadow:0 1px 2px rgba(0,0,0,.35)}
:host(.flat) .dls .dsb.dgo{text-shadow:none}`;

  function h(tag, props) {
    const el = document.createElement(tag);
    if (props) for (const k in props) {
      if (k === 'class') el.className = props[k];
      else el.setAttribute(k, k === 'aria-label' || k === 'title' ? tr(props[k]) : props[k]);
    }
    for (let i = 2; i < arguments.length; i++) { const c = arguments[i]; if (c != null) el.append(typeof c === 'string' ? tr(c) : c); }
    return el;
  }
  function icon(d) {
    const s = document.createElementNS(NS, 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', d);
    s.appendChild(p);
    return s;
  }

  let hostEl = null, root = null, pill = null, toastEl = null;
  let active = null, toastTimer = 0, pressTimer = 0, longPressed = false;

  // Position nur neu berechnen, wenn sich etwas bewegt hat (Scrollen, Drehen, Größe, Verschieben)
  // – höchstens einmal pro Bild, statt dauernd bei jedem Bild
  let placeQueued = false;
  function schedulePlace() {
    if (placeQueued) return;
    placeQueued = true;
    requestAnimationFrame(() => { placeQueued = false; place(); });
  }
  let resizeObs = null;
  function watchSize(v) {
    try {
      if (!resizeObs) resizeObs = new ResizeObserver(schedulePlace);
      resizeObs.disconnect();
      if (v) resizeObs.observe(v);
    } catch (e) {}
  }
  const onMove = () => { if (pill && pill.classList.contains('on')) schedulePlace(); };
  // Wie bei Samsung: beim Scrollen kurz weg, erscheint wieder, sobald nicht mehr gescrollt wird
  let scrollTimer = 0;
  const onScroll = () => {
    if (pill) pill.classList.add('scrolling');
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(() => { if (pill) { pill.classList.remove('scrolling'); schedulePlace(); } }, 380);
    onMove();
  };
  addEventListener('scroll', onScroll, { capture: true, passive: true });   // auch Scrollen in Unterbereichen (Feeds)
  addEventListener('resize', onMove, { passive: true });
  addEventListener('orientationchange', onMove, { passive: true });
  if (window.visualViewport) {
    visualViewport.addEventListener('resize', onMove, { passive: true });
    visualViewport.addEventListener('scroll', onMove, { passive: true });
  }
  // HD gefunden? Kleiner eisblauer Punkt am Player-Symbol (statt Text)
  function setLabel(t) {
    if (!pill) return;
    const hd = /HD/.test(t);
    if (pill.classList.contains('hd') !== hd) pill.classList.toggle('hd', hd);
    const b = pill.querySelector('button[aria-label^="Im Videoplayer"]');
    if (b) b.title = hd ? (/Full/.test(t) ? 'Im Player öffnen (Full HD)' : 'Im Player öffnen (HD)') : 'Im Player öffnen';
  }

  // ---------- Position merken (pro Webseite) ----------
  let drag = null, dragPos = null, suppressClick = false;
  const POS_KEY = 'evp:pos';
  function loadPos() {
    try {
      const p = JSON.parse(localStorage.getItem(POS_KEY) || 'null');
      if (!p || !isFinite(p.fy)) return null;
      if (p.side !== 'left' && p.side !== 'right') p.side = isFinite(p.fx) && p.fx < 0.5 ? 'left' : 'right';   // ältere Version
      return { side: p.side, fy: p.fy };
    } catch (e) { return null; }
  }
  let savedPos = loadPos();
  // Gespeichert wird: welche Seite (links/rechts) und die Höhe relativ zum Video (0 = oben, 1 = unten).
  // Beim Loslassen rastet der Button am näheren Rand ein – nie in der Mitte.
  function savePos() {
    if (!pill) return;
    const r = pillAnchor();
    if (!r || !r.width || !r.height) return;
    const left = parseFloat(pill.style.left) || 0, top = parseFloat(pill.style.top) || 0;
    const cx = left + pill.offsetWidth / 2, cy = top + pill.offsetHeight / 2;
    savedPos = {
      side: CONFIG.buttonAt === 'top' ? (cx < innerWidth / 2 ? 'left' : 'right') : (cx < r.left + r.width / 2 ? 'left' : 'right'),
      fy: Math.min(1, Math.max(0, (cy - r.top) / r.height)),
    };
    try { localStorage.setItem(POS_KEY, JSON.stringify(savedPos)); } catch (e) {}
    // sanft an den Rand gleiten lassen
    pill.classList.add('snap');
    setTimeout(() => { if (pill) pill.classList.remove('snap'); }, 260);
    toast('Position gespeichert (' + (savedPos.side === 'left' ? 'links' : 'rechts') + ')');
  }

  // ---------- Lupen-Glas (wie iOS 26 / macOS) ----------
  // Zu jeder Glasfläche (Größe + Rundung) eine Verschiebungskarte: am Rand wird das Bild dahinter nach innen
  // gebogen (wie dickes Glas), in der Mitte leicht vergrößert (Lupe). Läuft als SVG-Filter im Hintergrund-Filter
  // (backdrop-filter) – das kann nur Chrome/Chromium; sonst bleibt es beim Milchglas.
  // LENS_CAN = der Browser kann es (Chrome); ob es an ist, entscheidet die Einstellung – auch sofort umschaltbar
  const lensOn = () => LENS_CAN && CONFIG.lensGlass !== false;
  const LENS_CAN = /Chrome\//.test(navigator.userAgent) &&
    (() => { try { return window.CSS.supports('backdrop-filter', 'url(#a) blur(1px)'); } catch (e) { return false; } })();   // ("CSS" ist hier unser Stil-Text)
  const lensCache = new Map(), lensPre = 'l' + Math.random().toString(36).slice(2, 8);
  let lensSvg = null, lensDefs = null;
  // Wellen-Glas: die Mitte bleibt fast ruhig (zoom = nur ganz leichte Vergrößerung), zum Rand hin läuft das Bild in
  // sanften Wellen (waveA) und biegt sich am Rand stark nach innen (rimA). half = größte Verschiebung in Pixeln.
  function lensMap(w, h, r, rimA, waveA, zoom, half) {
    const R0 = Math.min(w, h) / 2;
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const ctx = c.getContext('2d');
    const img = ctx.createImageData(w, h), d = img.data;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = x + 0.5, py = y + 0.5;
        const cx = Math.min(Math.max(px, r), w - r), cy = Math.min(Math.max(py, r), h - r);
        let vx = px - cx, vy = py - cy, edge;
        const len = Math.hypot(vx, vy);
        if (len > 0) { edge = r - len; vx /= len; vy /= len; }
        else {
          const dl = px - r, dr = w - r - px, dt = py - r, db = h - r - py, m = Math.min(dl, dr, dt, db);
          edge = r + m;
          vx = m === dl ? -1 : m === dr ? 1 : 0;
          vy = vx ? 0 : (m === dt ? -1 : 1);
        }
        // u: 0 am Rand … 1 in der Mitte; Verschiebung nach innen = das Bild wird an dieser Stelle "herausgezogen"
        const u = Math.max(0, Math.min(1, edge / R0)), q = 1 - u;
        // (Steigung bleibt überall unter 1 – sonst überschlägt sich das Bild und Text erscheint gespiegelt)
        const off = rimA * q * q + waveA * Math.sin(2 * Math.PI * 1.25 * u) * q;
        const ox = (-(px - w / 2) * (1 - 1 / zoom) - vx * off) / half;
        const oy = (-(py - h / 2) * (1 - 1 / zoom) - vy * off) / half;
        const i = (y * w + x) * 4;
        d[i] = Math.round(128 + 127 * Math.max(-1, Math.min(1, ox)));
        d[i + 1] = Math.round(128 + 127 * Math.max(-1, Math.min(1, oy)));
        d[i + 2] = 128;
        d[i + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    return c.toDataURL();
  }
  function lensFor(w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    const key = w + 'x' + h + 'r' + Math.round(r);
    if (lensCache.has(key)) return lensCache.get(key);
    // Filter liegen im selben Shadow-DOM wie die Glasflächen – nur dort findet Chrome sie (url(#…) gilt je Baum)
    if (!lensSvg) {
      lensSvg = document.createElementNS(NS, 'svg');
      lensSvg.setAttribute('width', '0'); lensSvg.setAttribute('height', '0'); lensSvg.setAttribute('aria-hidden', 'true');
      lensSvg.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden';
      lensDefs = document.createElementNS(NS, 'defs');
      lensSvg.appendChild(lensDefs);
    }
    if (root && lensSvg.parentNode !== root) root.appendChild(lensSvg);
    const m = Math.min(w, h), big = Math.max(w, h);
    const zoom = 1.04, R0 = m / 2;
    const rimA = Math.min(14, R0 * 0.27), waveA = Math.min(4.5, R0 * 0.048);
    const half = Math.ceil(big / 2 * (1 - 1 / zoom) + rimA + waveA + 1), scale = half * 2;
    const id = lensPre + lensCache.size;
    const f = document.createElementNS(NS, 'filter');
    f.setAttribute('id', id);
    f.setAttribute('x', '0%'); f.setAttribute('y', '0%'); f.setAttribute('width', '100%'); f.setAttribute('height', '100%');
    f.setAttribute('color-interpolation-filters', 'sRGB');
    const fi = document.createElementNS(NS, 'feImage');
    const url = lensMap(w, h, r, rimA, waveA, zoom, half);
    fi.setAttribute('href', url);
    fi.setAttributeNS('http://www.w3.org/1999/xlink', 'xlink:href', url);   // ältere Chromium-Versionen kennen nur diese Form
    fi.setAttribute('x', '0'); fi.setAttribute('y', '0'); fi.setAttribute('width', String(w)); fi.setAttribute('height', String(h));
    fi.setAttribute('preserveAspectRatio', 'none'); fi.setAttribute('result', 'm');
    const dm = document.createElementNS(NS, 'feDisplacementMap');
    dm.setAttribute('in', 'SourceGraphic'); dm.setAttribute('in2', 'm'); dm.setAttribute('scale', String(Math.round(scale)));
    dm.setAttribute('xChannelSelector', 'R'); dm.setAttribute('yChannelSelector', 'G');
    f.append(fi, dm);
    lensDefs.appendChild(f);
    lensCache.set(key, id);
    return id;
  }
  function applyLens(el) {
    if (!lensOn() || !el || !el.isConnected) return;
    const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight);
    if (w < 16 || h < 16 || w * h > 420000) { el.style.removeProperty('--lens'); el.style.removeProperty('--gb'); return; }
    let r = 0;
    try { r = parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0; } catch (e) {}
    const id = lensFor(w, h, r), val = 'url(#' + id + ')';
    el.style.setProperty('--lens', val);
    el.style.setProperty('--gb', '2px');   // mit Wellen-Glas nur ein wenig Weichzeichner – sonst sieht man die Wellen nicht
    // Chrome lädt das Kartenbild erst beim ersten Zeichnen und rechnet ruhige Flächen danach nicht neu →
    // kurz danach einmal ab- und wieder anschalten (bei laufendem Video passiert das ohnehin ständig)
    if (!el.__lensSeen) el.__lensSeen = {};
    if (!el.__lensSeen[id]) {
      el.__lensSeen[id] = true;
      const again = () => {
        if (el.style.getPropertyValue('--lens') !== val) return;
        el.style.setProperty('--lens', 'blur(0px)');
        requestAnimationFrame(() => requestAnimationFrame(() => { if (el.style.getPropertyValue('--lens') === 'blur(0px)') el.style.setProperty('--lens', val); }));
      };
      setTimeout(again, 180);
      setTimeout(again, 900);
    }
  }
  const lensRO = LENS_CAN && window.ResizeObserver ? new ResizeObserver((es) => es.forEach((e) => applyLens(e.target))) : null;
  // Glas sofort umschalten: Wellen/Lupe ↔ Milchglas (ohne --lens greift der normale Weichzeichner)
  function applyDesign() { if (hostEl) hostEl.classList.toggle('flat', CONFIG.lensGlass === false); }
  function setLens(on) {
    setSetting('lensGlass', !!on);
    applyDesign();
    const all = root ? Array.from(root.querySelectorAll('.g')) : [];
    all.forEach((el) => {
      if (on) lensWatch(el);
      else { el.style.removeProperty('--lens'); el.style.removeProperty('--gb'); if (lensRO) lensRO.unobserve(el); }
    });
  }
  function lensWatch(el) {
    if (!lensOn() || !el) return;
    // Play, ±10 und das Menü ohne Lupen-Effekt – so gewünscht; die Regler auch: dort kostete er mitten im Wischen Bilder
    if (el.classList && (el.classList.contains('vside') || el.classList.contains('vplay') || el.classList.contains('vskip') || el.classList.contains('vmenu'))) return;
    // mit ResizeObserver: der meldet die Größe ohnehin gleich nach dem nächsten Aufbau – dann ohne erzwungenes
    // Vermessen mitten im Öffnen (das kostete auf großen Seiten spürbar Zeit)
    if (lensRO) lensRO.observe(el); else applyLens(el);
  }

  function ui() {
    if (root) return;
    // Zufälliger Name + Stile mit !important: manche Seiten blenden fremde Elemente aus (z. B. gegen Werbeblocker)
    hostEl = document.createElement('x-' + Math.random().toString(36).slice(2, 9));
    hostStyle();
    root = hostEl.attachShadow({ mode: 'closed' });
    applyDesign();
    const st = document.createElement('style');
    st.textContent = CSS;
    const btn = h('button', { class: 'pb', 'aria-label': 'Im Videoplayer öffnen' }, icon(I.player), h('span', { class: 'hdot', 'aria-hidden': 'true' }));
    // P4c: ⬇ neben ▶ – speichert das laufende Video der Seite über die Helfer-App (src/105-download-knopf.js), ohne den
    // Player zu öffnen; ohne Helfer-Kanal (Firefox/Userscript) wie bisher YTDLnis/Teilen. Lange drücken: Teilen.
    const dlBtn = h('button', { class: 'pb dl', 'aria-label': 'Video speichern' }, icon(I.download));
    // (Video in einem eingebetteten Fenster: der Tipp geht an genau dieses Fenster, src/035)
    dlBtn.addEventListener('click', () => { if (fuiTop.cur) fuiTopAct('dl'); else onPageDownload(); });
    dlBtn.addEventListener('contextmenu', (e) => { e.preventDefault(); if (fuiTop.cur) fuiTopAct('share'); else onDownload(null, { share: true }); });   // lange drücken: Teilen
    // Der eingebaute Player geht überall – auch auf "nur Download"-Seiten wie YouTube; ⬇ nur mit Helfer-Kanal oder
    // auf Seiten, die YTDLnis kann (sonst gäbe es dort nichts zu speichern)
    pill = pageDlShown() ? h('div', { class: 'pill' }, btn, dlBtn) : h('div', { class: 'pill' }, btn);   // [ ▶ ] [ ⬇ ]
    // Ein Tipp öffnet direkt (Verschieben zählt nicht als Tipp)
    pill.addEventListener('click', (e) => {
      if (suppressClick) {           // das war ein Verschieben, kein Tippen
        suppressClick = false;
        e.stopPropagation();
        e.preventDefault();
        return;
      }
    }, true);
    toastEl = h('div', { class: 'toast' });
    root.append(st, pill, toastEl);

    // Verschieben: Finger auf den Button legen und ziehen – die Stelle wird gespeichert
    pill.addEventListener('pointerdown', (e) => {
      drag = { x0: e.clientX, y0: e.clientY, left0: parseFloat(pill.style.left) || 0, top0: parseFloat(pill.style.top) || 0, moved: false };
    }, true);
    pill.addEventListener('pointermove', (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0;
      if (!drag.moved) {
        if (Math.abs(dx) + Math.abs(dy) < 10) return;   // kleine Zitterbewegung beim Tippen ignorieren
        drag.moved = true;
        clearTimeout(pressTimer);
        longPressed = false;
        try { pill.setPointerCapture(e.pointerId); } catch (err) {}
        pill.classList.add('drag');
      }
      dragPos = { left: drag.left0 + dx, top: drag.top0 + dy };
      schedulePlace();
      e.preventDefault();
    }, true);
    const endDrag = (save) => {
      if (drag && drag.moved) {
        if (save) savePos();
        suppressClick = true;
        setTimeout(() => { suppressClick = false; }, 400);
        pill.classList.remove('drag');
      }
      drag = null;
      dragPos = null;
      schedulePlace();   // an den Rand gleiten lassen
    };
    pill.addEventListener('pointerup', () => endDrag(true), true);
    pill.addEventListener('pointercancel', () => endDrag(true), true);

    // Kurz tippen = im Player öffnen · lange drücken = Diagnose kopieren
    btn.addEventListener('pointerdown', () => {
      longPressed = false;
      clearTimeout(pressTimer);
      pressTimer = setTimeout(() => { longPressed = true; toast('Loslassen, um die Diagnose zu kopieren'); }, 700);
    });
    btn.addEventListener('pointerup', () => {
      clearTimeout(pressTimer);
      // S4b: lange drücken kopiert immer die ANONYMISIERTE Diagnose (ohne Adressen, Titel, Kennungen); die vollständige gibt es
      // nur ausdrücklich im Diagnose-Fenster („Vollständige Diagnose kopieren (mit Adressen)“)
      if (longPressed) {
        if (fuiTop.cur) fuiTopAct('diag');
        else { copyText(diagAnon(), 'Anonymisierte Diagnose kopiert'); }
      }
    });
    btn.addEventListener('pointercancel', () => { clearTimeout(pressTimer); longPressed = false; });
    btn.addEventListener('contextmenu', (e) => e.preventDefault());
    // (H1 P3-1: nur ein vom Browser als echt gemeldeter Tipp – isTrusted – darf die angemeldete Typprobe freigeben;
    //  zweite Linie neben dem geschlossenen Shadow-DOM. Synthetische Klicks öffnen den Player höchstens ohne sie.)
    btn.addEventListener('click', (e) => {
      if (longPressed) { longPressed = false; return; }
      if (fuiTop.cur) fuiTopAct('player'); else onPlayerTap(!!e && e.isTrusted === true);
    });

    ['click', 'pointerdown', 'pointerup', 'touchstart', 'touchend', 'mousedown', 'mouseup'].forEach((t) =>
      hostEl.addEventListener(t, (e) => e.stopPropagation()));
    attachHost();
  }
  function hostStyle() {
    const s = hostEl.style, imp = (k, v) => s.setProperty(k, v, 'important');
    imp('all', 'initial');
    imp('display', 'block'); imp('position', 'fixed'); imp('top', '0'); imp('left', '0');
    imp('width', '0'); imp('height', '0'); imp('margin', '0'); imp('padding', '0');
    imp('visibility', 'visible'); imp('opacity', '1'); imp('z-index', '2147483647');
    imp('transform', 'none'); imp('filter', 'none'); imp('clip-path', 'none'); imp('contain', 'none');
    imp('overflow', 'visible'); imp('pointer-events', 'auto');
    // Vom erzwungenen Dunkelmodus des Browsers (Vivaldi/Chrome "Dunkle Webseiten") ausnehmen – sonst wird das Glas schwarz eingefärbt
    imp('color-scheme', 'only light');
  }
  let useBody = false;
  function attachHost() {
    if (!hostEl) return;
    const fs = document.fullscreenElement || document.webkitFullscreenElement;
    if (fs && (fs === hostEl || hostEl.contains(fs))) return;   // unser eigener Player ist im Vollbild
    const parent = fs && fs.tagName !== 'VIDEO' && fs.tagName !== 'IFRAME' && fs.tagName !== 'FRAME' ? fs : (useBody && document.body) || document.documentElement;
    if (parent && hostEl.parentNode !== parent) parent.appendChild(hostEl);
    // Hat die Seite unseren Stil verändert? Wiederherstellen.
    if (hostEl.style.getPropertyPriority('display') !== 'important') hostStyle();
    // Immer noch unsichtbar? Dann im <body> statt direkt in <html> versuchen.
    try {
      if (!useBody && getComputedStyle(hostEl).display === 'none' && document.body) { useBody = true; document.body.appendChild(hostEl); }
    } catch (e) {}
  }
  document.addEventListener('fullscreenchange', attachHost, true);
  document.addEventListener('webkitfullscreenchange', attachHost, true);

  function toast(msg, o) {
    // Knopf dieses eingebetteten Fensters steht im Hauptfenster: Hinweis dort zeigen (hier wäre er abgeschnitten)
    // (o: { rid, prog } – Kennung des Ablaufs, zu dem der Hinweis gehört, und ob es nur ein Fortschritt ist; src/105)
    if (IN_FRAME && fuiRelay()) { const rid = o && o.rid !== undefined ? o.rid : fui.rid, prog = !!(o && o.prog); fuiLog(rid, 'frame:toast-send', prog ? 'fortschritt' : ''); fuiSend('toast', { n: fui.n, rid: rid, prog: prog, text: tr(msg) }).then((r) => fuiLog(rid, 'frame:toast-reply', r ? (r.ok === true ? 'ok' : 'abgelehnt') : 'keine-antwort')); return; }
    ui();
    // im Player: eine feste Stelle für alle Hinweise (unter dem Bild) – die Gesten-Anzeige macht so lange Platz
    const pw = toastEl.closest('.vp');   // (im Direktmodus liegt dazwischen die Ebene über dem Original, src/165)
    toastEl.textContent = tr(msg);
    if (pw) {
      const ind = pw.querySelector('.vind'); if (ind) ind.classList.remove('on');
      if (vp && vp.notePos) vp.notePos(toastEl); else toastEl.style.top = '';
    } else toastEl.style.top = '';
    toastEl.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('on'), 2400);
  }

