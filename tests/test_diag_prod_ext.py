"""Vollfassung in der lokal gebauten Produktfassung. Kein Testzugang im Inhaltsskript."""
import os
import common
from common import B, HERE, check, done, launch, shutdown, sync_playwright

common.EXT = os.environ.get('KADRI_PROD_EXT') or os.path.join(HERE, '..', 'dist', 'chrome')
with sync_playwright() as p:
    ctx, sw, _ = launch(p)
    try:
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B.rstrip('/'))
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto(B + 'direct.html?TEST_QUERY#TEST_FRAGMENT')
        pg.wait_for_function('document.querySelector("video").currentTime > 0')
        pg.evaluate("document.querySelector('video').src = '/clip.webm?PRIVflag#PRIVmedia'")
        pg.wait_for_function('document.querySelector("video").currentSrc.includes("PRIVflag") && document.querySelector("video").readyState >= 2')
        pg.evaluate("navigator.clipboard.writeText('TEST_START')")
        sw.evaluate("""async () => {
            const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
            await chrome.tabs.sendMessage(tab.id, {t: 'kadri-menu'}, {frameId: 0});
        }""")
        # Nur der externe Prüfer ermittelt die Knopfmitte, im Dokument bleibt die Diagnose verborgen.
        cdp = ctx.new_cdp_session(pg)
        dom = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
        closed = common._find(dom, lambda n: n.get('shadowRootType') == 'closed', [])
        buttons = [el for root in closed for el in common._find(root, lambda n:
                   n.get('nodeName') == 'BUTTON' and 'dfull' in n.get('attributes', []), [])]
        check('Genau ein Volltextknopf im geschlossenen Shadow-DOM', len(buttons) == 1)
        check('Keine Testmarkierung oder Diagnose im Seitendokument',
              pg.evaluate('!document.querySelector("[data-kadri-test], .diag, textarea")'))
        check('Öffnen verändert die Zwischenablage nicht', pg.evaluate('navigator.clipboard.readText()') == 'TEST_START')
        # Anderer Pfad nach dem Öffnen, aber vor dem echten Klick. Die Basis filterte
        # bereits location.search, ließ jedoch Medienparameter und alte Pfade stehen.
        pg.evaluate("history.replaceState(null, '', '/neu/direct.html;PRIVparam?TEST_QUERY#TEST_FRAGMENT')")
        q = cdp.send('DOM.getBoxModel', {'nodeId': buttons[0]['nodeId']})['model']['border']
        pg.mouse.click(sum(q[::2]) / 4, sum(q[1::2]) / 4)
        pg.wait_for_function('async () => (await navigator.clipboard.readText()) !== "TEST_START"', timeout=5000)
        check('Echte Auswahl kopiert Seitenpfad ohne Abfrage und Fragment', pg.evaluate("""async () => {
            const t = await navigator.clipboard.readText();
            return t.startsWith('Kadri 1.') && t.includes('/direct.html') && !/TEST_QUERY|TEST_FRAGMENT/.test(t);
        }"""))
        check('Aktuelle Seite und Video, jede Zeile ohne synthetische Parameter',
              pg.evaluate(r"""async () => {
                  const lines = (await navigator.clipboard.readText()).split('\n');
                  return lines.some(l => l.startsWith('Seite: ') && l.endsWith('/neu/direct.html')) &&
                         lines.some(l => l.startsWith('Video-src: ') && l.endsWith('/clip.webm')) &&
                         lines.every(l => !/TEST_QUERY|TEST_FRAGMENT|PRIV/.test(l));
              }"""))
        check('Browserfamilie und Hauptversion statt roher Browserkennung', pg.evaluate(r'''async () => {
            const text = await navigator.clipboard.readText();
            return /^Browser: Chrome \d+( · Android)?$/m.test(text) && !text.includes('Mozilla/');
        }'''))
        field = common._find(closed[0], lambda n: n.get('nodeName') == 'TEXTAREA', [])[0]
        obj = cdp.send('DOM.resolveNode', {'backendNodeId': field['backendNodeId']})['object']['objectId']

        def inspect(expression):
            return cdp.send('Runtime.callFunctionOn', {'objectId': obj, 'returnByValue': True,
                            'functionDeclaration': 'function(){return ' + expression + '}'})['result']['value']

        check('Vollfassung im geschlossenen Dialog entspricht der Kopie',
              inspect('this.value') == pg.evaluate('navigator.clipboard.readText()'))
        pg.evaluate("history.pushState(null, '', '/spa.html')")
        pg.wait_for_timeout(850)  # auch zwei bestehende 400-ms-Sichtprüfungen zulassen
        check('SPA-Wechsel entfernt den alten Text und Kopierstatus im Produkt',
              inspect("this.isConnected && !this.value && this.closest('.diag').textContent.includes('gewechselt')"))
    finally:
        ctx.close()
        shutdown()
done()
