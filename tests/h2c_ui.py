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
                      'vp': 'function(){return {ctl:this.classList.contains("ctl"),c:this.dataset.ctl||""}}', 'main': MAINFN}[role]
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


def functions(pg, k0):
    m0 = k0.get('main') or {}
    if m0.get('obj'):
        return dict(cls='Spiegel')
    f = {}
    a = kadri(pg).get('main') or {}; time.sleep(1.2); b = kadri(pg).get('main') or {}
    f['progress'] = b.get('t', 0) > a.get('t', 0) + 0.5
    f['sound'] = b.get('ab', 0) > a.get('ab', 0) and not b.get('muted') and b.get('vol', 0) > 0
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
    # Sprung über die Positionsleiste an eine vorher nicht gepufferte Stelle
    show_ctl(pg)
    m = kadri(pg).get('main') or {}
    d = m.get('d') or 0
    box = bar_box(pg)
    target = None
    if box and d and d > 5:
        # erste nicht gepufferte Stelle, bevorzugt weit vorn im Film; bei kleiner, schon ganz vorausgepufferter Datei
        # dahinter (der Puffer hält nur 12 s zurück)
        for frac in (0.9, 0.85, 0.8, 0.7, 0.6, 0.05, 0.1, 0.15, 0.2, 0.3):
            if not buffered_at(m, frac * d) and not buffered_at(m, frac * d + 1.5):
                target = frac; break
        if target is None:
            target = 0.9
        x = box[0] + target * (box[1] - box[0])
        tt = target * d
        ab0 = m.get('ab', 0)
        t_click = time.time()
        pg.mouse.click(x, box[2])
        # tatsächliches Ziel = die Zeit, auf die der Regler das Video gesetzt hat (die Abbildung Klicklage→Wert hängt an
        # der Daumenbreite); geprüft wird, ob GENAU dieses Ziel vor dem Klick ungepuffert war
        for _ in range(20):
            k = kadri(pg).get('main') or {}
            if abs(k.get('t', 0) - m.get('t', 0)) > 3:
                tt = k['t']; break
            time.sleep(0.05)
        f['seekAimed'] = round(target * d, 1); f['seekTarget'] = round(tt, 2); f['targetBufferedBefore'] = buffered_at(m, tt); f['bufBefore'] = m.get('buf')
        dt, b = wait_play(pg, time.time() + 12, near=tt)
        f['seekBar'] = dt is not None
        f['seekMs'] = int((time.time() - t_click) * 1000) if dt is not None else None
        time.sleep(1.0)
        b2 = kadri(pg).get('main') or {}
        f['seekLanded'] = round(b2.get('t', 0), 2)
        f['soundAfterSeek'] = b2.get('ab', 0) > ab0
    else:
        f['seekBar'] = None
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
