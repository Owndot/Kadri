"""H2-C – gemeinsame Bedienung und Zustandsablesung für die Produktprüfer des kontrollierten MP4-Wegs (geschlossenes
Shadow-DOM: Zustand über CDP DOM.getDocument pierce, Bedienung nur mit echten Mausklicks an CDP-ermittelten Lagen).
Genutzt von test_h2c_mp4_ext.py, test_h2c_guard_ext.py, test_h2c_no_native_ext.py."""
import json, os, time

from common import _cdp, _find, button_center, real_tap


def meas(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


MAINFN = ('function(){const b=this.buffered,r=[];for(let i=0;i<b.length;i++)r.push([+b.start(i).toFixed(2),+b.end(i).toFixed(2)]);'
          'return {src:(this.currentSrc||this.getAttribute("src")||"").split(":")[0],obj:!!this.srcObject,w:this.videoWidth,t:this.currentTime,'
          'paused:this.paused,d:this.duration,muted:this.muted,vol:this.volume,ab:this.webkitAudioDecodedByteCount||0,vb:this.webkitVideoDecodedByteCount||0,'
          'buf:r,rs:this.readyState,err:this.error?this.error.code:0}}')


def kadri(pg):
    """Zustand von Kadris Player über CDP: Hauptvideo, Bedienklasse, Hinweis, Anzeige, Zähler des kontrollierten Wegs."""
    for _ in range(5):
        try:
            s = _cdp(pg)
            root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
            out = {}
            for n in _find(root, lambda x: x.get('nodeName') in ('VIDEO', 'DIV'), []):
                a = n.get('attributes', [])
                at = dict(zip(a[::2], a[1::2]))
                cls = at.get('class', '').split()
                role = ('main' if 'vv' in cls and n['nodeName'] == 'VIDEO' else 'vp' if 'vp' in cls and n['nodeName'] == 'DIV' else
                        'toast' if 'toast' in cls else 'ind' if 'vind' in cls or 'ind' in cls else '')
                if not role or role in out:
                    continue
                obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
                fn = {'toast': 'function(){return {text:this.textContent||"",on:this.classList.contains("on")}}',
                      'ind': 'function(){return {text:this.textContent||"",on:this.classList.contains("on")}}',
                      'vp': 'function(){return {ctl:this.classList.contains("ctl"),c:this.dataset.ctl||"",d:this.dataset.direct||"",up:this.classList.contains("direct")}}', 'main': MAINFN}[role]
                out[role] = s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True, 'functionDeclaration': fn})['result']['value']
            return out
        except Exception:
            time.sleep(0.2)
    return {}


def ctlstats(k):
    c = ((k.get('vp') or {}).get('c') or '').split('|')
    if len(c) < 8:
        return {}
    return dict(state=c[0], path=c[1], requests=int(c[2]), read=int(c[3]), appended=int(c[4]), seeks=int(c[5]), firstMs=int(c[6]), why=c[7])


def orig(pg):
    return pg.evaluate('() => { const v = document.getElementById("v"); return {paused: v.paused, t: v.currentTime, rs: v.readyState}; }')


def show_ctl(pg):
    for _ in range(3):
        if (kadri(pg).get('vp') or {}).get('ctl'):
            return True
        pg.mouse.click(200, 110)
        time.sleep(0.6)
    return bool((kadri(pg).get('vp') or {}).get('ctl'))


def click(pg, label):
    show_ctl(pg)
    b = button_center(pg, label)
    if not b:
        return False
    pg.mouse.click(b[0], b[1])
    return True


def bar_box(pg):
    s = _cdp(pg)
    root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for n in _find(root, lambda x: x.get('nodeName') == 'INPUT' and 'vbar' in dict(zip((x.get('attributes') or [])[::2], (x.get('attributes') or [])[1::2])).get('class', ''), []):
        q = s.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['content']
        return min(q[0::2]), max(q[0::2]), sum(q[1::2]) / 4
    return None


def wait_play(pg, t_end, near=None):
    """Bis Kadris Hauptvideo Bild hat und die Zeit läuft (optional nahe `near`). → (Sekunden bis dahin oder None, Zustand)"""
    t0, prev = time.time(), None
    while time.time() < t_end:
        k = kadri(pg); m = k.get('main') or {}
        if os.environ.get('H2C_TRACE') and near is not None:
            print('TRACE', round(time.time() - t0, 2), {x: m.get(x) for x in ('t', 'paused', 'rs', 'buf', 'err')}, (k.get('vp') or {}).get('c'), flush=True)
        if m.get('w', 0) > 0 and not m.get('paused') and (near is None or abs(m.get('t', 0) - near) < 2.5):
            if prev is not None and m['t'] > prev + 0.05:
                return time.time() - t0, m
            prev = m['t']
        time.sleep(0.1)
    return None, kadri(pg).get('main') or {}


def buffered_at(m, x):
    return any(a <= x <= b for a, b in m.get('buf', []))


def functions(pg, k0, ref=None):
    """ref: {'dur': Referenzdauer aus der Datei, 'tc': Medium mit Zeitmarke} – ohne ref keine Sprungprüfung (seekBar None)."""
    m0 = k0.get('main') or {}
    if m0.get('obj'):
        return dict(cls='Spiegel')
    f = {}
    a = kadri(pg).get('main') or {}; time.sleep(1.2); b = kadri(pg).get('main') or {}
    f['progress'] = b.get('t', 0) > a.get('t', 0) + 0.5
    f['sound'] = b.get('ab', 0) > a.get('ab', 0) and not b.get('muted') and b.get('vol', 0) > 0
    # Sprünge über die Positionsleiste an zwei vorher nicht gepufferte Stellen (vorwärts, dann rückwärts) – gleich nach dem
    # Start, solange auch kleine Dateien vorn noch ungepuffert sind. Soll VOR der
    # Aktion aus Referenzdauer (Datei, nicht Player) und gerundeter Klicklage; Ist aus dem gezeigten Bild (seek_check).
    f['seeks'] = []
    dur = (ref or {}).get('dur')
    if dur and dur > 5:
        ab0 = (kadri(pg).get('main') or {}).get('ab', 0)
        for label, fracs in (('vor', (0.9, 0.85, 0.8, 0.7, 0.6)), ('zurück', (0.05, 0.1, 0.15, 0.2, 0.3))):
            m = kadri(pg).get('main') or {}
            frac = next((x for x in fracs if (lambda p: p and not buffered_at(m, p['target']) and not buffered_at(m, p['target'] + 1.0))(seek_plan(pg, x, dur))), fracs[0])
            sc = seek_check(pg, frac, dur, tc=(ref or {}).get('tc', False), label=label, kept=label == 'zurück')
            dt, b = wait_play(pg, time.time() + 12, near=sc.get('soll'))
            sc['laeuft'] = dt is not None
            sc['bufBefore'] = m.get('buf')
            f['seeks'].append(sc)
            time.sleep(0.8)
        time.sleep(0.6)
        b2 = kadri(pg).get('main') or {}
        f['seekBar'] = all(x.get('verdict') == 'ok' and x.get('laeuft') for x in f['seeks'])
        f['seekInvalid'] = [x['label'] + ': ' + x.get('why', '') for x in f['seeks'] if x.get('verdict') == 'INVALID']
        f['targetBufferedBefore'] = any(x.get('vorherGepuffert') for x in f['seeks'])
        f['seekMs'] = [x.get('ms') for x in f['seeks']]
        f['seekLanded'] = round(b2.get('t', 0), 2)
        f['soundAfterSeek'] = b2.get('ab', 0) > ab0
    else:
        f['seekBar'] = None
    f['pauseClick'] = click(pg, 'Wiedergabe'); time.sleep(0.8)
    p1 = kadri(pg).get('main') or {}; time.sleep(1.0); p2 = kadri(pg).get('main') or {}
    f['pause'] = bool(p1.get('paused')) and abs(p2.get('t', 0) - p1.get('t', 0)) < 0.05
    f['resumeClick'] = click(pg, 'Wiedergabe')
    dt, r = wait_play(pg, time.time() + 6)
    f['resume'] = dt is not None
    a = kadri(pg).get('main') or {}
    f['fwdClick'] = click(pg, '10 s vor')
    dt, b = wait_play(pg, time.time() + 8, near=a.get('t', 0) + 10)
    f['fwd'] = dt is not None
    f['fwdDelta'] = round(b.get('t', 0) - a.get('t', 0), 2)
    a = kadri(pg).get('main') or {}
    f['backClick'] = click(pg, '10 s zurück')
    dt, b = wait_play(pg, time.time() + 8, near=max(0, a.get('t', 0) - 10))
    f['back'] = dt is not None
    f['backDelta'] = round(b.get('t', 0) - a.get('t', 0), 2)
    return f


def open_once(pg):
    t_tap = time.time()
    if not real_tap(pg):
        return 'Tipp nicht zugestellt', {}, None
    seen = {}
    dt, m = wait_play(pg, time.time() + 12)
    k = kadri(pg)
    for key in ('toast', 'ind'):
        x = k.get(key) or {}
        if x.get('text'):
            seen[key] = x['text']
    seen['main'] = k.get('main') or {}
    if dt is None:
        return ('Hinweis' if seen.get('toast') else 'keine Wiedergabe'), seen, None
    m = seen['main']
    cls = 'Spiegel' if m.get('obj') else 'eigener Player (blob/MediaSource)' if m.get('src') == 'blob' else 'eigener Player (nativ, Netzadresse)' if m.get('src') in ('http', 'https') else 'eigener Player (?)'
    return cls, seen, round(time.time() - t_tap, 2)


# ---------- Unabhängige Sprungprüfung (H2-C R1/Sprung) ----------
# Soll VOR der Aktion aus einer unabhängigen Referenz: Dauer aus der Datei (ffprobe, h2c_media.duration), Klicklage auf
# ganze Pixel gerundet, nutzbare Reglerbreite (Breite − 2 × 7 px Rand, wie die Abbildung Fingerlage → Zeit des Reglers).
# Ist-Wert aus dem tatsächlich gezeigten Bild: erstes nach 'seeked' vorgelegtes Bild (requestVideoFrameCallback), dessen
# Zeitmarke (Bildnummer im Bild, h2c_media.large_tc) oder – ohne Zeitmarke – dessen Präsentationszeit und Farbe.
BAR_PAD = 7

_ARM = ('function(tc){const v=this;v.__h2cF=null;v.__h2cS=0;'
        'const grab=(m)=>{const w=v.videoWidth,h=v.videoHeight,c=document.createElement("canvas");c.width=w;c.height=h;'
        'const x=c.getContext("2d",{willReadFrequently:true});x.drawImage(v,0,0,w,h);'
        'const px=(a,b)=>Array.from(x.getImageData(a,b,1,1).data.slice(0,3));let n=null;'
        'if(tc){n=0;for(let k=0;k<tc[0];k++){const p=px(k*tc[1]+(tc[1]>>1),tc[2]>>1);if(p[0]+p[1]+p[2]>384)n+=2**k;}}'
        'return {mt:+m.mediaTime.toFixed(3),ct:+v.currentTime.toFixed(3),rgb:px(w>>1,(h>>1)+(h>>2)),n:n,lag:+((performance.now()-v.__h2cS)/1000).toFixed(3)};};'
        'const once=()=>{v.removeEventListener("seeked",once);v.__h2cS=performance.now();'
        'v.requestVideoFrameCallback((now,m)=>{try{v.__h2cF=grab(m);}catch(e){v.__h2cF={err:String(e)};}});};'
        'v.addEventListener("seeked",once);return true;}')
_NOW = ('function(tc){const v=this;return new Promise(ok=>{const t=setTimeout(()=>ok(null),4000);v.requestVideoFrameCallback((now,m)=>{'
        'clearTimeout(t);const w=v.videoWidth,h=v.videoHeight,c=document.createElement("canvas");c.width=w;c.height=h;'
        'const x=c.getContext("2d",{willReadFrequently:true});x.drawImage(v,0,0,w,h);'
        'const px=(a,b)=>Array.from(x.getImageData(a,b,1,1).data.slice(0,3));let n=null;'
        'if(tc){n=0;for(let k=0;k<tc[0];k++){const p=px(k*tc[1]+(tc[1]>>1),tc[2]>>1);if(p[0]+p[1]+p[2]>384)n+=2**k;}}'
        'ok({mt:+m.mediaTime.toFixed(3),ct:+v.currentTime.toFixed(3),rgb:px(w>>1,(h>>1)+(h>>2)),n:n});});});}')


def _main_call(pg, fn, arg=None, await_promise=False):
    s = _cdp(pg)
    root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for n in _find(root, lambda x: x.get('nodeName') == 'VIDEO' and 'vv' in dict(zip((x.get('attributes') or [])[::2], (x.get('attributes') or [])[1::2])).get('class', '').split(), []):
        obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
        r = s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True, 'awaitPromise': await_promise,
                                              'functionDeclaration': fn, 'arguments': [{'value': arg}]})
        return r['result'].get('value')
    return None


def tc_arg(tc):
    if not tc:
        return None
    import h2c_media
    return [h2c_media.TC_BITS, h2c_media.TC_W, h2c_media.TC_H]


def frame_now(pg, tc=False):
    """Nächstes vorgelegtes Bild von Kadris Hauptvideo: Präsentationszeit, Farbe (unteres Mittelfeld), ggf. Zeitmarke."""
    return _main_call(pg, _NOW, tc_arg(tc), True)


def color(rgb):
    if not rgb:
        return '?'
    r, g, b = rgb
    return 'rot' if r > 180 and b < 90 else 'blau' if b > 180 and r < 90 else '?'


def seek_plan(pg, frac, dur):
    """Klicklage und Sollzeit vor der Aktion: x auf ganze Pixel gerundet, Soll = (x − Rand) / nutzbare Breite × Referenzdauer."""
    show_ctl(pg)
    box = bar_box(pg)
    if not box or not dur:
        return None
    a, b, y = box
    w = max(60, (b - a) - 2 * BAR_PAD)
    x = round(a + BAR_PAD + frac * w)
    target = min(max(0.0, (x - a - BAR_PAD) / w * dur), max(0.0, dur - 0.2))
    return dict(x=x, y=y, target=round(target, 3), width=round(w, 1))


def seek_check(pg, frac, dur, tc=False, fps=25.0, tol=0.5, label='Sprung', kept=False):
    """Sprung über die Positionsleiste an frac der Länge. Soll vorab berechnet; Ist = erstes gezeigtes Bild nach dem Sprung.
    Ergebnis: dict mit soll, bild (Zeitmarke bzw. Präsentationszeit), abweichung, vorher gepuffert, Urteil:
      'ok' | 'FAIL' (Bild klar gelesen, liegt daneben – Playerfehler) | 'INVALID' (kein Bild/keine Zeitmarke lesbar oder
      Ziel war schon gepuffert – Messung trägt nicht; schwacher Prüfer ≠ Playerfehler).
    kept: Das Ziel darf noch gepuffert sein (seit 1.12.41 behält Kadri schon Geladenes) – das gezeigte Bild muss trotzdem stimmen."""
    plan = seek_plan(pg, frac, dur)
    if not plan:
        return dict(label=label, verdict='INVALID', why='Regler/Referenzdauer fehlt')
    m = kadri(pg).get('main') or {}
    pre = buffered_at(m, plan['target']) or buffered_at(m, plan['target'] + 1.0)
    _main_call(pg, _ARM, tc_arg(tc))
    t0 = time.time()
    pg.mouse.click(plan['x'], plan['y'])
    f = None
    while time.time() < t0 + 12:
        f = _main_call(pg, 'function(){return this.__h2cF}')
        if f:
            break
        time.sleep(0.05)
    out = dict(label=label, soll=plan['target'], x=plan['x'], breite=plan['width'], vorherGepuffert=pre, bild=f, ms=int((time.time() - t0) * 1000))
    if not f or f.get('err') is not None:
        out.update(verdict='INVALID', why='kein Bild nach dem Sprung gelesen')
        return out
    ist = (f['n'] / fps) if tc and f.get('n') is not None else f['mt']
    out['ist'] = round(ist, 3)
    out['abweichung'] = round(ist - plan['target'], 3)
    if tc and f.get('n') is not None:
        out['zeitmarkeVsPraesentation'] = round(ist - f['mt'], 3)
    slack = tol + max(0.0, f.get('lag') or 0)   # verstrichene Wiedergabezeit zwischen 'seeked' und gezeigtem Bild
    if pre and not kept:
        out.update(verdict='INVALID', why='Ziel war vorher gepuffert')
    elif tc and (f.get('n') is None or f['n'] <= 0 or f['n'] > 1e5):
        out.update(verdict='INVALID', why='Zeitmarke nicht lesbar')
    elif -tol <= ist - plan['target'] <= slack and (not tc or abs(out['zeitmarkeVsPraesentation']) < 0.1):
        out['verdict'] = 'ok'
    else:
        out.update(verdict='FAIL', why='gezeigtes Bild bei %.2f s statt Soll %.2f s' % (ist, plan['target']))
    return out
