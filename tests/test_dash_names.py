"""DASH-Auswahl (src/104): Namen der Tonspuren aus Manifest und Tonmenü der Seite, übliche Qualitätsnamen, zwei Schritte.
Echtes DOM in Chromium; die Funktionen kommen unverändert aus dem Quelltext. Alle Namen sind erfunden."""
import json, os, re, sys, threading, http.server
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent
src = lambda n: (ROOT / 'src' / n).read_text()
P96 = src('096-speichern-blatt.js')
SEEN = re.search(r'^  const dlSeen = .*$', P96, re.M).group(0) + '\n' + re.search(r'^  const DLS_USUAL = .*$', P96, re.M).group(0)
FMT = re.search(r'^  const dashFormat = .*$', src('105-download-knopf.js'), re.M).group(0)
BODY105 = src('105-download-knopf.js'); BODY105 = BODY105[BODY105.index('  function dashOptionItems('):BODY105.index('  // S3c-Fix / P0-B B2: Ist das geplante')]
JS = '() => { const tr = (x) => x, UI_EN = () => false;\n' + SEEN + '\n' + FMT + '\n' + src('104-dash-auswahl.js') + '\n' + BODY105 + '\nwindow.T = { dashSounds, dashPageSounds, dashSay, dashLangName, dashQ, dashChoose, dashOptionItems, dashSize }; }'
ok = [0, 0]
def check(name, c, info=None):
    ok[0 if c else 1] += 1; print(('PASS ' if c else 'FAIL ') + name + ('' if c else '  ' + json.dumps(info, ensure_ascii=False)[:900]), flush=True)
DUB = ['Studio Nordlicht', 'Studio Hafen', 'Tonwerk [18+]', '2x2', 'Mehrstimmig', 'Verleih Süd', 'Studio Kiesel', 'Einzelstimme', 'Studio Birke (ukr)', 'Original']
opt = lambda names, sel: ''.join('<option value="%d"%s>%s</option>' % (i, ' selected' if i == sel else '', x) for i, x in enumerate(names))
VID = '<div id=player style="position:relative;width:360px;height:202px"><video id=v style="width:360px;height:202px;background:#000"></video>%s</div>'
OVER = '<select class="ctl" style="position:absolute;left:4px;top:4px">%s</select>'
FAR = '<div style="height:900px"></div>'
AUD = lambda n, lang='xx%d', label='': [dict(index=10 + i, set=1 + i, lang=(lang % i if '%' in lang else lang), label=label, bandwidth=64000, height=0, width=0, codecs='opus') for i in range(n)]
GATE = lambda a, **k: dict(video=[dict(index=0, width=1920, height=800, bandwidth=11600000), dict(index=1, width=1280, height=530, bandwidth=5000000), dict(index=2, width=854, height=356, bandwidth=1500000)], audio=a, sounds=[x['set'] for x in a], **k)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 400, 'height': 700}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    def sounds(html, gate, played=(), frame=False):
        doc = '<!doctype html><meta charset=utf-8><body style="margin:0">' + html
        if frame: pg.set_content('<!doctype html><iframe id=f style="width:380px;height:300px"></iframe>'); pg.evaluate('(h) => { const f = document.getElementById("f"); f.contentDocument.open(); f.contentDocument.write(h); f.contentDocument.close(); }', doc)
        else: pg.set_content(doc)
        pg.evaluate(JS)
        return pg.evaluate('([g, pl, fr]) => T.dashSounds((fr ? document.getElementById("f").contentDocument : document).getElementById("v"), g, pl)', [gate, list(played), frame])
    names = lambda r: [x['name'] for x in r]
    # ---------- Tonmenü der Seite ----------
    g = GATE(AUD(10))
    r = sounds(VID % (OVER % opt(DUB, 4)), g)
    check('Auswahlfeld über dem Video, zehn Einträge zu zehn Spuren: Namen in dieser Reihenfolge, als „von der Seite“ markiert', names(r) == DUB and all(x['page'] for x in r) and [x['n'] for x in r] == list(range(1, 11)), r)
    check('… der dort gewählte Eintrag ist markiert, „läuft gerade“ wird nicht behauptet', [x['picked'] for x in r] == [i == 4 for i in range(10)] and not any(x['now'] for x in r), r)
    r = sounds(VID % (OVER % opt(DUB, 4)), g, [0, 14]); check('gewählter Eintrag = nachweislich laufende Spur: Namen bestätigt, „läuft gerade“', names(r) == DUB and [x['now'] for x in r] == [i == 4 for i in range(10)], r)
    r = sounds(VID % (OVER % opt(DUB, 4)), g, [0, 12]); check('läuft eine andere Spur, als dort gewählt ist: keine Namen von der Seite', names(r) == [''] * 10 and not any(x['page'] for x in r) and r[2]['now'], r)
    r = sounds(VID % (OVER.replace('style="', 'style="display:none;') % opt(DUB, 0)), g); check('Auswahlfeld im Player ausgeblendet: wird trotzdem gefunden', names(r) == DUB, r)
    r = sounds(VID % (OVER % opt(DUB, 0)) + '<select class="audio-mobil">%s</select>' % opt(DUB, 0), g); check('dasselbe Menü doppelt (Handy und Rechner): zählt einmal', names(r) == DUB, r)
    r = sounds(VID % '' + FAR + '<select>%s</select>' % opt(DUB, 4), g, frame=True); check('eingebettetes Fenster: Auswahlfeld gehört zum Player', names(r) == DUB, r)
    r = sounds(VID % ('<div class="voice-menu"><ul>' + ''.join('<li class="%s">%s</li>' % ('item active' if i == 3 else 'item', x) for i, x in enumerate(DUB)) + '</ul></div>'), g)
    check('Tonmenü als Liste („voice“): Namen und gewählter Eintrag', names(r) == DUB and r[3]['picked'], r)
    r = sounds(VID % ('<div role=menu aria-label="Audio">' + ''.join('<div role=menuitemradio aria-checked=%s>%s</div>' % ('true' if i == 1 else 'false', x) for i, x in enumerate(DUB)) + '</div>'), g); check('Tonmenü mit ARIA-Rollen', names(r) == DUB and r[1]['picked'], r)
    # ---------- Gegenproben: nie ein falsches Menü ----------
    none = lambda r: names(r) == [''] * len(r) and not any(x['page'] or x['picked'] for x in r)
    for name, html in (
        ('neun Einträge zu zehn Spuren', VID % (OVER % opt(DUB[:9], 0))),
        ('Folgenliste („Folge 1“ … „Folge 10“)', VID % (OVER % opt(['Folge %d' % i for i in range(1, 11)], 0))),
        ('Qualitätsliste mit zehn Stufen', VID % (OVER % opt(['Auto', '144p', '240p', '360p', '480p', '720p', '1080p', '1440p', '2160p', '4K'], 0))),
        ('zwei verschiedene passende Felder', VID % (OVER % opt(DUB, 0)) + '<select style="position:absolute;top:60px;left:0">%s</select>' % opt([x + ' B' for x in DUB], 0)),
        ('Auswahlfeld weit weg vom Video ohne Hinweis auf Ton', VID % '' + FAR + '<select>%s</select>' % opt(DUB, 0)),
        ('Navigationsliste mit zehn Punkten', VID % ('<ul>' + ''.join('<li>%s</li>' % x for x in DUB) + '</ul>')),
        ('doppelte Namen', VID % (OVER % opt(DUB[:9] + DUB[:1], 0))),
        ('leerer Eintrag', VID % (OVER % opt(DUB[:9] + [' '], 0)))):
        r = sounds(html, g); check('Gegenprobe – ' + name + ': keine Namen', none(r), r)
    r = sounds(VID % '' + FAR + '<select name="site-language">%s</select>' % opt(['Deutsch', 'English'], 0), GATE(AUD(2))); check('Gegenprobe – Sprache der Webseite bei zwei Spuren: keine Namen', none(r), r)
    r = sounds(VID % (OVER % opt(['Folge\u202e 1', 'x'], 0)), GATE(AUD(2)))
    check('Steuerzeichen in fremden Texten werden entfernt', '\u202e' not in json.dumps(r, ensure_ascii=False), r)
    # ---------- Manifest ----------
    a = AUD(3, 'de'); a[1]['lang'] = 'en'; a[2]['lang'] = 'fr'
    r = sounds(VID % (OVER % opt(DUB[:3], 0)), GATE(a), [11]); check('echte Sprachen im Manifest: diese gelten, das Menü der Seite wird nicht gebraucht', names(r) == ['Deutsch', 'Englisch', 'Französisch'] and r[1]['now'], r)
    a = AUD(2, 'de'); a[0]['label'] = 'Studio Nordlicht'; a[1]['label'] = 'Hörfassung'
    r = sounds(VID % '', GATE(a)); check('Name im Manifest (Label) mit Sprache', names(r) == ['Studio Nordlicht (Deutsch)', 'Hörfassung (Deutsch)'], r)
    a = AUD(2, 'de'); r = sounds(VID % (OVER % opt(DUB[:2], 1)), GATE(a)); check('zweimal dieselbe Sprache: das Menü der Seite unterscheidet sie', names(r) == DUB[:2] and r[1]['picked'], r)
    a = AUD(3); r = sounds(VID % (OVER % opt(DUB[:4], 0)), dict(GATE(a), sounds=[1, 9, 2, 3])); check('nicht speicherbare Spur dazwischen: Zählung nach dem ganzen Manifest', names(r) == [DUB[0], DUB[2], DUB[3]] and [x['n'] for x in r] == [1, 3, 4], r)
    a = AUD(2) + [dict(AUD(2)[1], index=20, bandwidth=128000)]; r = sounds(VID % (OVER % opt(DUB[:2], 0)), dict(GATE(a), sounds=[1, 2])); check('zwei Bitraten derselben Spur sind eine Spur', names(r) == [DUB[0], DUB[1], DUB[1]], r)
    say = pg.evaluate('() => ["xx0", "ru", "audio 3", "Track_1", "default", "12", "", "Studio Hafen", "2x2", "Kommentar"].map(T.dashSay)'); check('nichtssagende Kennungen zählen nicht als Name', say == [''] * 7 + ['Studio Hafen', '2x2', 'Kommentar'], say)
    lang = pg.evaluate('() => ["de", "deu", "xx0", "und", "", "pt-BR"].map(T.dashLangName)'); check('nur echte Sprachkennungen werden zur Sprache', lang[:5] == ['Deutsch', 'Deutsch', '', '', ''] and 'Portugiesisch' in lang[5], lang)
    # ---------- Qualitätsnamen ----------
    q = pg.evaluate('() => [[1920,800],[1280,530],[854,356],[1920,1080],[1916,796],[1080,1920],[1440,810],[0,360],[0,0],[640,360]].map((x) => T.dashQ({ width: x[0], height: x[1] }))')
    check('Qualität heißt wie auf den Seiten, Pixel stehen dabei, wenn sie abweichen', [(x['q'], x['px']) for x in q] == [('1080p', '1920 × 800'), ('720p', '1280 × 530'), ('480p', '854 × 356'), ('1080p', ''), ('1080p', '1916 × 796'), ('1080p', ''), ('1440 × 810', ''), ('360p', ''), ('Qualität unbekannt', ''), ('360p', '')], q)
    check('Größe: ca. aus Datenrate und Länge', pg.evaluate('() => [T.dashSize(11664000, 6081), T.dashSize(464000, 24), T.dashSize(0, 5)]') == ['bis ca. 8,9 GB', 'bis ca. 1 MB', ''])
    # ---------- zwei Schritte ----------
    RUN = '''([g, pl, names]) => { const v = { videoWidth: 1920, videoHeight: 800 }, opts = []; g.video.forEach((x) => g.audio.forEach((a) => opts.push({ id: x.index + '-' + a.index, height: x.height, width: x.width, lang: a.lang, bandwidth: x.bandwidth + a.bandwidth, vr: x.index, ar: a.index, played: false, container: 'webm' })));
      const snd = g.audio.map((a, i) => ({ n: i + 1, name: names[i] || '', page: !!names[i], now: false, picked: !!names[i] && i === 4 })), items = T.dashOptionItems({ options: opts }, g, snd), log = []; let last = null, got = null;
      T.dashChoose(items, v, pl, 6081, (t, rows, back) => { last = { rows, back }; log.push([t, rows.map((r) => [r.label, r.sub]), !!back]); }, (it) => { got = [it.o.id, it.label]; });
      return (window.__go = (l) => { if (l === '<') last.back(); else last.rows.find((r) => r.label === l).fn(); return { log: log, got: got }; }), { log: log, n: items.length }; }'''
    r = pg.evaluate(RUN, [g, [], DUB])
    check('erst nur die Qualitäten: drei Zeilen statt dreißig, laufende markiert', r['n'] == 30 and r['log'] == [['Qualität wählen', [['1080p', 'läuft gerade · 1920 × 800 · bis ca. 8,9 GB · VP9 + Opus (WebM)'], ['720p', '1280 × 530 · bis ca. 3,8 GB · VP9 + Opus (WebM)'], ['480p', '854 × 356 · bis ca. 1,2 GB · VP9 + Opus (WebM)']], False]], r)
    r = pg.evaluate('() => __go("720p")')
    check('dann der Ton: gewählter Eintrag der Seite zuerst, danach in der Reihenfolge der Seite', r['log'][-1][0] == 'Ton wählen' and [x[0] for x in r['log'][-1][1]] == [DUB[4]] + DUB[:4] + DUB[5:] and r['log'][-1][1][0][1] == 'auf der Seite gewählt · Tonspur 5' and r['log'][-1][1][1][1] == 'laut Seite · Tonspur 1' and r['log'][-1][2], r['log'][-1])
    r = pg.evaluate('() => __go("<")'); check('zurück zur Qualität', r['log'][-1][0] == 'Qualität wählen' and not r['got'])
    pg.evaluate('() => __go("480p")'); r = pg.evaluate('(l) => __go(l)', DUB[8])
    check('gewählt wird genau diese Verbindung aus Qualität und Spur; die Rückfrage nennt Name, Herkunft und Nummer', r['got'] == ['2-18', '480p (854 × 356) · Ton: ' + DUB[8] + ' (laut Seite, Tonspur 9)'], r['got'])
    r = pg.evaluate(RUN, [g, [], []]); r = pg.evaluate('() => __go("1080p")')
    check('ohne Namen: „Tonspur n“ mit der Kennung des Manifests', [x[0] for x in r['log'][-1][1]][:2] == ['Tonspur 1 · xx0', 'Tonspur 2 · xx1'] and r['log'][-1][1][0][1] == '', r['log'][-1])
    one = GATE(AUD(1, 'de')); r = pg.evaluate(RUN, [one, [], []]); r2 = pg.evaluate('() => __go("1080p")')
    check('nur eine Tonspur: ein Schritt, der Ton steht dabei', 'Ton: ' in r['log'][0][1][0][1] and len(r2['log']) == 1 and r2['got'][0] == '0-10', [r, r2])
    solo = dict(g, video=g['video'][:1]); r = pg.evaluate(RUN, [solo, [], DUB]); check('nur eine Qualität: gleich zum Ton', len(r['log']) == 1 and r['log'][0][0] == 'Ton wählen' and not r['log'][0][2], r)
    check('keine Seitenfehler', not errs, errs)
    b.close()
print('RESULT dash-names %s %d/%d' % ('FAIL' if ok[1] else 'PASS', ok[0], sum(ok)))
sys.exit(1 if ok[1] else 0)
