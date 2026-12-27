  // ---------- Firefox auf dem Handy: Gibt der Browser Bilder eines Videos heraus? ----------
  // Android liefert Videobilder oft direkt an die Grafik; auf eine Zeichenfläche kopiert kommen sie dann leer an (src/040 FF_MOBILE).
  // Das hängt vom Gerät, vom Codec und von der Firefox-Fassung ab. Darum wird es nicht angenommen, sondern an jedem Video geprüft –
  // mit einem winzigen Bild, zwei Wege nacheinander:
  //   '2d'  gewöhnlich kopieren (drawImage)
  //   'gl'  über WebGL: Dort gibt die Grafik das Bild selbst weiter, auch wenn der erste Weg leer bleibt
  //   ''    es kommt nichts an (oder die Seite darf es nicht lesen): dann bleibt alles so, wie es ohne Kopien geht
  // Es zählt nur ein nachweislich vorhandenes Bild. Ganz schwarz sagt nichts (kann zum Film gehören) und wird später erneut geprüft.
  // Fremde Videos ohne Freigabe sperrt der Browser auf beiden Wegen – daran ändert sich nichts.
  const FF_PIC = Object.freeze({ W: 16, H: 9, AGAIN: 6000, TRIES: 5, IDLE: 12000 });
  const ffPic = { of: new WeakMap(), c: null, g: null, gl: null, tm: 0 };
  // Bildpunkte → 1: Bild da · 0: leer (durchsichtig) · -1: deckend, aber schwarz. Reine Rechnung
  function ffPicSay(d) {
    let solid = false;
    for (let i = 0; i + 3 < d.length; i += 4) {
      if (d[i + 3] < 200) continue;
      solid = true;
      if (d[i] > 12 || d[i + 1] > 12 || d[i + 2] > 12) return 1;
    }
    return solid ? -1 : 0;
  }
  function ffPicRead(draw) {
    if (!ffPic.g) {
      ffPic.c = document.createElement('canvas'); ffPic.c.width = FF_PIC.W; ffPic.c.height = FF_PIC.H;
      ffPic.g = ffPic.c.getContext('2d', { willReadFrequently: true });
    }
    const g = ffPic.g, read = () => g.getImageData(0, 0, FF_PIC.W, FF_PIC.H).data;
    g.clearRect(0, 0, FF_PIC.W, FF_PIC.H);
    if (ffPicSay(read()) !== 0) return 0;   // Gegenprobe: eine leere Fläche muss leer sein (manche Schutzeinstellung liefert Rauschen)
    draw(g);
    return ffPicSay(read());
  }
  // Ein Videobild über WebGL auf eine eigene Fläche (w × h) → Fläche oder null. Eine einzige, nach kurzer Ruhe wieder freigegeben
  function ffGl(v, w, h) {
    clearTimeout(ffPic.tm); ffPic.tm = setTimeout(ffGlEnd, FF_PIC.IDLE);
    try {
      if (!ffPic.gl || ffPic.gl.g.isContextLost()) {
        const c = document.createElement('canvas'), g = c.getContext('webgl', { alpha: true, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: true, powerPreference: 'low-power' });
        if (!g) return null;
        const p = g.createProgram(), part = (type, text) => { const s = g.createShader(type); g.shaderSource(s, text); g.compileShader(s); g.attachShader(p, s); };
        part(g.VERTEX_SHADER, 'attribute vec2 p;varying vec2 t;void main(){t=vec2(p.x*.5+.5,.5-p.y*.5);gl_Position=vec4(p,0.,1.);}');
        part(g.FRAGMENT_SHADER, 'precision mediump float;uniform sampler2D s;varying vec2 t;void main(){gl_FragColor=texture2D(s,t);}');
        g.bindAttribLocation(p, 0, 'p'); g.linkProgram(p);
        if (!g.getProgramParameter(p, g.LINK_STATUS)) return null;
        g.useProgram(p);
        g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW);
        g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
        g.bindTexture(g.TEXTURE_2D, g.createTexture());
        [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]].forEach((x) => g.texParameteri(g.TEXTURE_2D, x[0], x[1]));
        ffPic.gl = { c: c, g: g };
      }
      const c = ffPic.gl.c, g = ffPic.gl.g;
      if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
      g.viewport(0, 0, w, h); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT);
      g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, v);
      g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
      return c;
    } catch (e) { return null; }
  }
  function ffGlEnd() {
    clearTimeout(ffPic.tm);
    const x = ffPic.gl; ffPic.gl = null;
    try { const e = x && x.g.getExtension('WEBGL_lose_context'); if (e) e.loseContext(); } catch (e) {}
  }
  // Weg für genau dieses Video in seiner jetzigen Quelle und Größe: '2d' | 'gl' | '' (keiner oder noch nicht festgestellt)
  // must: ausdrücklich verlangt (Standbild) – ohne Wartezeit prüfen
  function ffPicHow(v, must) {
    if (!FF_MOBILE) return '2d';
    if (!v || v.tagName !== 'VIDEO' || v.mediaKeys) return '';
    const key = (v.currentSrc || (v.srcObject ? 'strom' : '')) + '|' + v.videoWidth + 'x' + v.videoHeight, now = performance.now();
    let r = ffPic.of.get(v);
    if (!r || r.key !== key) ffPic.of.set(v, r = { key: key, how: '', said: '', n: 0, at: -1e9 });
    if (r.how || r.said === 'gesperrt' || !must && (r.n >= FF_PIC.TRIES || now - r.at < (r.n ? FF_PIC.AGAIN : r.said ? 1500 : 0)) || v.readyState < 2 || v.seeking || !v.videoWidth) return r.how;
    r.at = now;
    const W = FF_PIC.W, H = FF_PIC.H;
    let a = 0, b = 0;
    try { a = ffPicRead((g) => g.drawImage(v, 0, 0, W, H)); } catch (e) { if (e && e.name === 'SecurityError') { ffPic.c = ffPic.g = null; r.said = 'gesperrt'; return ''; } }   // (die Fläche ist danach nicht mehr lesbar)
    if (a === 1) { r.how = '2d'; r.said = 'direkt'; return r.how; }
    try { b = ffPicRead((g) => { const c = ffGl(v, 4 * W, 4 * H); if (c) g.drawImage(c, 0, 0, W, H); }); } catch (e) { ffPic.c = ffPic.g = null; }
    if (b === 1) { r.how = 'gl'; r.said = 'WebGL'; return r.how; }
    if (a === 0 && b === 0) { r.n++; r.said = 'leer'; } else r.said = 'schwarz';
    return '';
  }
  // Wie g.drawImage(v, x, y, w, h), auf dem Weg, der bei diesem Video geht
  function vidDraw(g, v, x, y, w, h) {
    if (!FF_MOBILE || v.tagName !== 'VIDEO' || ffPicHow(v) !== 'gl') { g.drawImage(v, x, y, w, h); return; }
    // (erst groß genug, dann verkleinern: gleich ganz klein flimmerte das Bild)
    const k = Math.min(1, 4 * w / v.videoWidth), c = ffGl(v, Math.max(1, Math.round(v.videoWidth * k)), Math.max(1, Math.round(v.videoHeight * k)));
    if (!c) throw new Error('kein Bild');
    g.drawImage(c, x, y, w, h);
  }
  // Über 1080p kostet jede Kopie eines Videobilds auf dem Handy spürbar Zeit: dort nur, wenn es nicht anders geht
  const bigPic = (v) => FF_MOBILE && v.videoWidth * v.videoHeight > 2.2e6;
  const ffPicDark = (v) => (ffPic.of.get(v) || {}).said === 'schwarz';
  // (Diagnose)
  const ffPicWhy = (v) => { const r = v && ffPic.of.get(v); return r ? (r.how ? 'ja (' + r.said + ')' : 'nein (' + (r.said || 'noch nicht geprüft') + ')') : 'noch nicht geprüft'; };
