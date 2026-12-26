# Facebook: Download über Kadri Helper, wenn die Seite über einen Datenstrom spielt (am Element steht nur „blob:“).
# Angeboten wird nur die fertige Datei mit derselben Video-Kennung wie die laufenden Stücke – nie ein vorgeladenes Nachbar-Reel,
# nie nach einem Wechsel des Videos. Nachgebaute Seite wie in test_fbown.py; echter Helfer-Kern, echte Kopplung.
src = open(__file__.replace('test_fb_download', 'test_fbown')).read().split('def vp9(data)')[0]
exec(src)
DLB = "button[aria-label='Video speichern']"
MENU = '() => Array.from(%s.querySelectorAll(".dlm .dli")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R
TOAST = '() => { const t = %s.querySelector(".toast"); return t ? t.textContent : ""; }' % R
def menu(pg, secs=9):
    end = time.time() + secs; seen = []
    while time.time() < end:
        t = pg.evaluate(TOAST)
        if t and t not in seen: seen.append(t)
        it = pg.evaluate(MENU)
        if it: return it, seen
        pg.wait_for_timeout(100)
    return [], seen
knob = lambda pg: pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector("%s"); }' % DLB, timeout=15000)
tap = lambda pg: pg.evaluate('() => %s.querySelector("%s").click()' % (R, DLB))
shut = lambda pg: pg.evaluate('() => { const b = %s.querySelector(".dlm .dlx"); if (b) b.click(); }' % R)
unmute = lambda pg: pg.evaluate('() => { document.getElementById("v").muted = false; }')
helper = ChannelHelper(); helper.cmd('downloads 8791'); helper.cmd('hls on')
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    ctx.route('https://m.facebook.com/**', fb); ctx.route('https://scontent-ber1-1.xx.fbcdn.net/**', cdn)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    # Mitzählen, was an Kadri Helper gehen soll (nur Zuhörer, ohne Antwort)
    sw.evaluate('() => { self.__dl = []; chrome.runtime.onMessage.addListener((m) => { if (m && m.t === "kadri-download") self.__dl.push([m.op, m.url || ""]); }); }')
    starts = lambda: [u for op, u in sw.evaluate('() => self.__dl') if op == 'start']
    go = lambda: pg.goto('https://m.facebook.com/reel/1874944457203372/')
    want = 'mit Kadri Helper'   # belegt über die Video-Kennung; ohne Beleg stünde „laut Seite, nicht geprüft“ dabei

    state['order'] = PLAYING; go(); pg.wait_for_function('window.__ready', timeout=25000); unmute(pg); knob(pg); tap(pg)
    it, _ = menu(pg); hit = [x for x in it if x[0] == 'Mit Kadri Helper herunterladen']
    check('Datenstrom: ⬇ am Video bietet genau eine Datei an, mit ehrlichem Beleg', len(hit) == 1 and hit[0][1] == want and pg.evaluate('() => %s.querySelector(".dlm .dht span").textContent' % R).startswith('720p'), it)
    pg.evaluate('() => { const b = Array.from(%s.querySelectorAll(".dlm .dli")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === "Mit Kadri Helper herunterladen"); if (b) b.click(); }' % R); pg.wait_for_timeout(1200)
    check('Datenstrom: an Kadri Helper geht genau die Datei des laufenden Reels', len(starts()) == 1 and starts()[0].split('?')[0].endswith('/' + A + '.mp4'), starts())
    shut(pg)
    pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
    pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && (v.srcObject || (v.currentSrc && v.readyState >= 1)); }' % R, timeout=15000)
    got = []
    for _ in range(25):
        pg.evaluate('() => { const l = %s.querySelector(".vmlist"); if (l && l.children.length) return; const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % (R, R)); pg.wait_for_timeout(200)
        got = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmlist .vmi")).map(b => b.getAttribute("aria-label") || b.textContent.slice(0, 160))' % R)
        if any('Mit Helper' in x for x in got): break
    check('Datenstrom: ⬇ im Player ebenso', sum('Mit Kadri Helper herunterladen' in x for x in got) == 1, got)

    # Tipp gleich nach dem Start: kurz warten statt „nichts erkannt“
    go(); pg.wait_for_function('() => { const v = document.getElementById("v"); return v && v.readyState >= 2; }', timeout=20000); unmute(pg); knob(pg); tap(pg)
    it, seen = menu(pg); hit = [x for x in it if x[0] == 'Mit Kadri Helper herunterladen']
    check('Tipp gleich nach dem Start: ohne zweiten Tipp angeboten', len(hit) == 1 and hit[0][1] == want, [it, seen])
    # Reel wechselt, während die Auswahl offen ist: das alte Angebot gilt nicht mehr
    n = len(starts())
    if hit:
        pg.evaluate('() => { const v = document.getElementById("v"); v.src = URL.createObjectURL(new MediaSource()); }'); pg.wait_for_timeout(300)
        pg.evaluate('() => { const b = Array.from(%s.querySelectorAll(".dlm .dli")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === "Mit Kadri Helper herunterladen"); if (b) b.click(); }' % R); pg.wait_for_timeout(900)
        check('Video gewechselt, Menü noch offen: nichts gestartet', len(starts()) == n, [starts(), pg.evaluate(TOAST)])
    else: invalid('Video gewechselt, Menü noch offen', 'kein Angebot zuvor')

    state['order'] = PRELOAD_ONLY; go(); pg.wait_for_function('window.__ready', timeout=25000); unmute(pg); knob(pg); tap(pg)
    it, seen = menu(pg)
    check('Nur Nachbar-Reels vorgeladen: kein Angebot, Grund genannt', it and not any('Mit Helper' in x[0] for x in it) and it[0][0].startswith('Quelle nicht sicher'), [it, seen])
    check('… und nichts gestartet', len(starts()) == n, starts())
    shut(pg)
    for co in ('', 'crossorigin=anonymous'):
        state['co'] = co; go(); pg.wait_for_function('document.getElementById("v").currentTime > 0.5', timeout=20000); unmute(pg); knob(pg); tap(pg)
        it, _ = menu(pg); hit = [x for x in it if x[0] == 'Mit Kadri Helper herunterladen']
        check('Reel als gewöhnliche Datei (%s): weiter angeboten' % (co or 'ohne Freigabe'), len(hit) == 1 and hit[0][1] == 'mit Kadri Helper', it); shut(pg)
    ctx.close()
helper.stop(); done()
