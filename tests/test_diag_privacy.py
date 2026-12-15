"""Lokale Diagnose mit offenem Test-Shadow-DOM. Nur synthetische Medien und Angaben."""
from common import B, PORT, R, check, done, launch, shutdown, sync_playwright


def open_dialog():
    sw.evaluate("""async () => {
        const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
        await chrome.tabs.sendMessage(tab.id, {t: 'kadri-menu'}, {frameId: 0});
    }""")
    pg.locator('.diag textarea').last.wait_for()


with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP diag.test 127.0.0.1', '--no-proxy-server'])
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        pg.goto(B + 'direct.html')
        pg.wait_for_function('document.querySelector("video").currentTime > 0')
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B.rstrip('/'))
        pg.evaluate("document.querySelector('video').src = '/clip.webm?ErsterWert#ErstesFragment'")
        pg.wait_for_function('document.querySelector("video").currentSrc.includes("ErsterWert")')
        open_dialog()
        field = pg.locator('.diag textarea').last
        full = pg.locator('.diag .dfull').last
        initial = field.input_value()
        check('Start anonym', initial.startswith('Kadri – anonymisierte Diagnose') and 'direct.html' not in initial)
        full.evaluate('button => button.click()')
        check('Synthetischer Klick zeigt keine Vollfassung', field.input_value() == initial)

        # Neuer Zustand im selben Dokument. Der Bericht muss den Zeitpunkt der Auswahl abbilden.
        pg.evaluate("""() => {
            history.replaceState(null, '', '/jetzt.html?Seitenwert#Fragmentwert');
            document.querySelector('video').src = '/clip.webm?Medienwert#Videowert';
        }""")
        pg.wait_for_function('document.querySelector("video").currentSrc.includes("Medienwert")')
        full.press('Enter')
        report = field.input_value()
        check('Tastatur öffnet aktuellen Bericht', report.startswith('Kadri 1.') and '/jetzt.html' in report
              and 'clip.webm' in report and 'direct.html' not in report)
        check('Weder Abfrage noch Fragment im Bericht', all(x not in report for x in
              ('ErsterWert', 'ErstesFragment', 'Seitenwert', 'Fragmentwert', 'Medienwert', 'Videowert')))
        pg.wait_for_function('async () => (await navigator.clipboard.readText()).startsWith("Kadri 1.")')
        check('Zwischenablage entspricht dem Feld', pg.evaluate('navigator.clipboard.readText()') == report)
        pg.locator('.diag .danon').click()
        check('Wechsel zu anonym entfernt Adressen', 'jetzt.html' not in field.input_value()
              and field.input_value().startswith('Kadri – anonymisierte Diagnose'))
        full.click()
        old = field.element_handle()
        open_dialog()
        check('Erneutes Öffnen ersetzt und leert alten Dialog', pg.locator('.diag').count() == 1
              and old.evaluate('t => !t.isConnected && t.value === ""') and field.input_value().startswith('Kadri – anonymisierte Diagnose'))
        full.click()
        current = field.element_handle()
        pg.locator('.diag button').last.click()
        check('Schließen leert Text vor Entfernen', current.evaluate('t => !t.isConnected && t.value === ""'))

        # HTTP auf synthetischem Host ohne Clipboard-API. Ein MutationObserver der Seite erkennt auch
        # ein synchron entferntes Ersatzfeld. Keine Inhalte im Protokoll.
        pg.goto('http://diag.test:%d/direct.html' % PORT)
        pg.wait_for_function('document.querySelector("video").currentTime > 0')
        check('Kontrolle ohne Clipboard-API', pg.evaluate('!navigator.clipboard'))
        pg.evaluate("""() => {
            window.fields = 0;
            new MutationObserver(records => {
                for (const r of records) for (const el of r.addedNodes) if (el.nodeName === 'TEXTAREA') fields++;
            }).observe(document.documentElement, {childList:true, subtree:true});
        }""")
        open_dialog()
        full.click()
        check('Manuelle Auswahl bleibt im Dialog', field.evaluate('t => t.value.startsWith("Kadri 1.") && t.selectionStart === 0 && t.selectionEnd === t.value.length'))
        check('Kein Ersatzfeld im Seitendokument', pg.evaluate('fields === 0'))
        check('Ehrlicher Kopierstatus', pg.evaluate('() => %s.querySelector(".diag").textContent.includes("manuell")' % R))
        pg.evaluate('dispatchEvent(new PageTransitionEvent("pagehide", {persisted:true}))')
        check('pagehide entfernt den Dialog', pg.locator('.diag').count() == 0)
    finally:
        ctx.close()
        shutdown()
done()
