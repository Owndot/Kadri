"""Gemeinsamer Treiber des Re-Audits (eigener Code; nutzt nur die Testbrücke kadriTestXhr der Testfassung, deren
background.js byte-identisch mit der Produktfassung ist – geprüft im Bericht)."""
import json, os, sys, time, tempfile, shutil, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import a2_server as S
from playwright.sync_api import sync_playwright
RES = {'OK': 0, 'FAIL': 0, 'INVALID': 0, 'INFO': 0}
def out(kind, name, info=''):
    RES[kind] += 1
    print('%s %s%s' % (kind, name, (' :: ' + json.dumps(info, ensure_ascii=False, sort_keys=True, default=str)) if info != '' else ''), flush=True)
def check(name, ok, info=''): out('OK' if ok else 'FAIL', name, info)
def invalid(name, info=''): out('INVALID', name, info)
def info(name, v=''): out('INFO', name, v)
def summary():
    print('SUMMARY %s' % json.dumps(RES), flush=True)
    return 1 if RES['FAIL'] else 2 if RES['INVALID'] else 0
BRIDGE = '''(o) => new Promise((res) => {
  const id = "a" + Math.random().toString(36).slice(2);
  const on = (e) => { const d = e.data; if (d && d.kadriTestRes && d.kadriTestRes.id === id) { removeEventListener("message", on); res(d.kadriTestRes); } };
  addEventListener("message", on);
  postMessage({ kadriTestXhr: Object.assign({ id }, o.req) }, "*");
  setTimeout(() => { removeEventListener("message", on); res({ error: "A2-PRUEFER-ZEITGRENZE" }); }, o.wait);
})'''
FIRE = '''(r) => { postMessage({ kadriTestXhr: r }, "*"); }'''
ABORT = '''(id) => { postMessage({ kadriTestAbort: id }, "*"); }'''
def launch(p, ext, rules='MAP * 127.0.0.1', extra=()):
    ud = tempfile.mkdtemp(prefix='a2ud-')
    ctx = p.chromium.launch_persistent_context(ud, headless=False, executable_path='/opt/pw-browsers/chromium',
        args=['--disable-extensions-except=' + ext, '--load-extension=' + ext, '--host-resolver-rules=' + rules,
              '--ignore-certificate-errors', '--no-proxy-server', '--autoplay-policy=no-user-gesture-required'] + list(extra))
    t0 = time.time()
    while not ctx.service_workers and time.time() - t0 < 15: time.sleep(0.2)
    return ctx, ud
def sw(ctx):
    return [w for w in ctx.service_workers if 'background.js' in w.url][-1]
EXTPG = {}
def rules(ctx):
    """Regeln über eine Erweiterungsseite lesen (weckt den Worker nicht; kein Hänger an gestoppten Workern)."""
    try:
        q = EXTPG.get(id(ctx))
        if q is None or q.is_closed():
            eid = [w for w in ctx.service_workers if 'background.js' in w.url][-1].url.split('/')[2] if ctx.service_workers else EXTPG['id']
            EXTPG['id'] = eid
            q = ctx.new_page(); q.goto('chrome-extension://%s/options.html' % eid, timeout=8000); EXTPG[id(ctx)] = q
        return q.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.map((x) => ({ id: x.id, prio: x.priority, type: x.action.type, cond: x.condition })))')
    except Exception as e:
        return 'ERR ' + str(e)[:80]
def nav(ctx, url, keep=False):
    q = ctx.new_page()
    try: q.goto(url, timeout=8000)
    except Exception: pass
    if not keep: q.close()
    return q
def send(fr, url, purpose='subtitle', anonymous=False, wait=12000, **kw):
    r = {'url': url, 'method': 'GET', 'kadriPurpose': purpose}
    if anonymous is not None: r['anonymous'] = anonymous
    r.update(kw)
    try: return fr.evaluate(BRIDGE, {'req': r, 'wait': wait})
    except Exception as e: return {'error': 'evaluate ' + str(e)[:60]}
def product_error(res):
    e = res.get('error') if isinstance(res, dict) else None
    return isinstance(e, str) and bool(e) and not e.startswith('A2-PRUEFER') and not e.startswith('evaluate')
def leak(res): s = json.dumps(res); return S.MARK in s or 'status' in res or 'finalUrl' in res
def open_page(ctx, origin):
    pg = ctx.new_page()
    pg.goto(origin + '/page', timeout=10000)
    t0 = time.time()
    while time.time() - t0 < 25:
        r = send(pg, origin + '/m?tag=ready' + str(time.time()), '', True, wait=2500)
        if 'A2-PRUEFER' not in str(r.get('error', '')) and 'evaluate' not in str(r.get('error', '')): return pg
        time.sleep(0.4)
    return None
SEQ = [0]
def tag(p='k'):
    SEQ[0] += 1; return '%s%d' % (p, SEQ[0])
def R(base, to, t, code=302): return base + '/r?' + urllib.parse.urlencode({'code': code, 'to': to, 'tag': t})
def M(base, t, path='/m'): return base + path + '?tag=' + t
def brief(t): return [(x['s'], x['host'], x['port'], x['m'], x['cookies'], x['auth']) for x in S.by(t)]
def reach(ctx, url):
    """Erreichbarkeitskontrolle: dieselbe Browserinstanz navigiert zum Ziel (eigenes tag)."""
    t = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get('tag', [''])[0]
    ctl = url.replace('tag=' + t, 'tag=' + t + 'ctl')
    nav(ctx, ctl); time.sleep(0.1)
    return len(S.by(t + 'ctl')) > 0
