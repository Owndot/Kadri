"""Lokale Diagnose mit offenem Test-Shadow-DOM. Nur synthetische Medien und Angaben."""
from common import B, PORT, R, check, done, launch, open_player, shutdown, sync_playwright, trusted_tap


def open_dialog():
    sw.evaluate("""async () => {
        const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
        await chrome.tabs.sendMessage(tab.id, {t: 'kadri-menu'}, {frameId: 0});
    }""")
    pg.locator('.diag textarea').last.wait_for()


def controlled_clipboard():
    """Nur im isolierten Inhaltsskript. Die echten Dialogereignisse bleiben unverändert."""
    cdp = pg.context.new_cdp_session(pg)
    worlds = []
    cdp.on('Runtime.executionContextCreated', lambda event: worlds.append(event['context']))
    cdp.send('Runtime.enable')
    frame = cdp.send('Page.getFrameTree')['frameTree']['frame']['id']
    world, = [w['id'] for w in worlds if w.get('origin', '').startswith('chrome-extension://')
              and w['auxData']['frameId'] == frame and w['auxData']['type'] == 'isolated']

    def run(js):
        reply = cdp.send('Runtime.evaluate', {'contextId': world, 'expression': js, 'returnByValue': True})
        if 'exceptionDetails' in reply:
            raise RuntimeError('Clipboard-Prüfstand fehlgeschlagen')
        return reply['result'].get('value')

    run("""(() => {
        window.pending = [];
        window.writes = [];
        navigator.clipboard.writeText = text => new Promise((resolve, reject) => {
            writes.push(text.startsWith('Kadri 1.') ? 'full' :
                        text.startsWith('Kadri – anonymisierte Diagnose') ? 'anon' : '?');
            pending.push({resolve, reject});
        });
    })()""")
    return run


def pending_cases():
    run = controlled_clipboard()
    anon = pg.locator('.diag .danon')
    status = pg.locator('.diag [role=status]')
    pg.evaluate("const focusVideo = document.querySelector('video'); focusVideo.tabIndex=0; focusVideo.focus()")
    open_dialog()
    check('Benannter Dialog, beschriftetes Feld und Anfangsfokus',
          pg.get_by_role('dialog', name='Kadri · Diagnose').count() == 1 and
          field.evaluate("t => t.getRootNode().activeElement === t && !!t.getAttribute('aria-label')"))
    pg.keyboard.press('Tab')
    pg.keyboard.press('Tab')
    pg.keyboard.press('Enter')
    check('Tastatur startet genau eine Vollkopie', run('writes') == ['full'] and full.is_disabled())
    anon.click()
    check('Folgekopie wartet sichtbar, kein vorzeitiger Erfolg',
          run('pending.length') == 1 and anon.is_disabled() and full.is_disabled()
          and field.input_value().startswith('Kadri – anonymisierte Diagnose')
          and 'Noch nicht kopiert' in status.inner_text())
    run('pending.shift().resolve()')
    check('Erst nach Abschluss läuft die anonyme Kopie',
          run('writes') == ['full', 'anon'] and run('pending.length') == 1 and 'kopiert' not in status.inner_text())
    run('pending.shift().reject()')
    check('Ablehnung nach Vollkopie warnt, markiert und erlaubt neuen Versuch',
          'manuell' in status.inner_text() and 'Vollfassung' in status.inner_text() and full.is_enabled()
          and field.evaluate('t => t.selectionStart === 0 && t.selectionEnd === t.value.length'))
    full.click()
    anon.click()
    run('pending.shift().reject()')
    run('pending.shift().resolve()')
    check('Auch nach abgelehnter Vollkopie stimmt der bestätigte Folgestatus',
          run('writes.splice(0)') == ['full', 'anon', 'full', 'anon']
          and status.inner_text() == 'Anonymisierte Diagnose kopiert')
    # Gegenrichtung zu OWN-C3. Ein echter Klick auf den gesperrten Knopf darf
    # niemals eine spätere Vollkopie vormerken. Playwright soll hier nicht warten.
    anon.click()
    rect = full.bounding_box()
    pg.mouse.click(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] / 2)
    check('Laufende anonyme Kopie sperrt die Vollauswahl',
          full.is_disabled() and run('writes') == ['anon'] and run('pending.length') == 1
          and field.input_value().startswith('Kadri – anonymisierte Diagnose'))
    run('pending.shift().resolve()')
    check('Keine nachträgliche Vollkopie ohne erneute Auswahl',
          full.is_enabled() and run('writes.splice(0)') == ['anon'] and run('pending.length') == 0
          and status.inner_text() == 'Anonymisierte Diagnose kopiert')
    full.click()
    check('Erneuter echter Klick startet die Vollkopie', run('writes') == ['full'] and full.is_disabled())
    anon.click()
    pg.keyboard.press('Escape')
    check('Escape schließt und gibt Fokus zurück', field.count() == 0
          and pg.evaluate("document.activeElement === document.querySelector('video')"))
    open_dialog()
    check('Wiederöffnen zeigt laufende Kopie ohne alte Adressen',
          full.is_disabled() and 'läuft' in status.inner_text() and 'jetzt.html' not in field.input_value())
    run('pending.shift().resolve()')
    check('Keine Folgekopie oder fremde Erfolgsanzeige nach Schließen',
          run('writes.splice(0)') == ['full'] and full.is_enabled() and 'kopiert' not in status.inner_text())
    full.click()
    anon.click()
    pg.evaluate("history.pushState(null, '', '/anderes.html')")
    run('pending.shift().resolve()')
    check('Navigation verwirft die Vormerkung und den alten Bericht',
          run('writes.splice(0)') == ['full'] and field.input_value() == '' and 'gewechselt' in status.inner_text())
    for move, path in [(pg.go_back, '/anderes.html'), (pg.go_forward, '/jetzt.html')]:
        full.click()
        run('pending.shift().resolve()')
        check('Frische Vollfassung vor History-Wechsel ' + path, path in field.input_value())
        move()
        check('History-Wechsel leert das Feld', field.input_value() == '' and 'gewechselt' in status.inner_text())
    full.click()
    anon.click()
    pg.evaluate("document.querySelector('video').src = '/clip.webm?NurQuelle'")
    pg.wait_for_function('document.querySelector("video").currentSrc.includes("NurQuelle")')
    run('pending.shift().resolve()')
    check('Reiner Quellenwechsel beendet die Auswahl ohne spätes Schreiben',
          field.input_value() == '' and run('writes') == ['full', 'full', 'full'] and 'gewechselt' in status.inner_text())
    pg.wait_for_function('document.querySelector("video").readyState >= 2')
    full.click()
    anon.click()
    pg.evaluate('dispatchEvent(new PageTransitionEvent("pagehide", {persisted:true}))')
    run('pending.shift().resolve()')
    check('pagehide verwirft auch bei ausstehender Antwort jede Vormerkung',
          field.count() == 0 and run('writes.length') == 4 and run('pending.length') == 0)


def player_case():
    open_player(pg, B + 'direct.html')
    run = controlled_clipboard()
    pg.evaluate('() => %s.querySelector(".vp").classList.add("ctl")' % R)
    pg.locator('.vp button[aria-label="Mehr"]').press('Enter')
    pg.locator('.vmenu.on .vmi').filter(has_text='Link teilen').press('Enter')
    run('pending.shift().reject()')
    field.wait_for(timeout=2000)
    check('Manuelle Linkauswahl bleibt im Vollbild und enthält nur den Seitenlink',
          pg.evaluate('!!document.fullscreenElement') and pg.locator('.vp > .diag').count() == 1
          and field.input_value() == B + 'direct.html' and not full.count() and run('writes.splice(0)') == ['?'])
    pg.keyboard.press('Escape')
    open_dialog()
    check('Diagnose im Vollbild-Player', pg.evaluate('!!document.fullscreenElement')
          and pg.locator('.vp > .diag').count() == 1)
    full.click()
    pg.locator('.diag .danon').click()
    check('Player lässt sich mit offenem Dialog per echtem Tipp schließen',
          trusted_tap(pg, 'Schließen', secs=4) == 'zugestellt')
    pg.locator('.vp').wait_for(state='detached', timeout=5000)
    check('Player-Abbau entfernt Dialog während der Kopie', field.count() == 0)
    open_dialog()
    run('pending.shift().resolve()')
    check('Keine ausstehende Folgekopie aus dem abgebauten Player',
          run('writes') == ['full'] and full.is_enabled() and 'kopiert' not in pg.locator('.diag [role=status]').inner_text())


def share_from_sheet():
    pg.locator('.pill.on button[aria-label="Video speichern"]').click(timeout=6000)
    share = pg.locator('.dli').filter(has_text='Teilen …')
    share.wait_for(state='attached', timeout=6000)
    if not share.is_visible(): pg.locator('.dlmore').click(timeout=6000)   # steht unter „Weitere Möglichkeiten …“
    share.click(timeout=6000)


def link_cases():
    pg.goto(B + 'direct.html')
    pg.wait_for_function('document.querySelector("video").currentTime > 0')
    pg.evaluate("document.querySelector('video').muted = false")
    run = controlled_clipboard()
    share_from_sheet()
    check('Linkkopie wartet ohne sichtbaren Text', run('pending.length') == 1 and not field.count())
    pg.locator('.pill.on button[aria-label="Im Videoplayer öffnen"]').hover(timeout=5000)
    pg.mouse.down()
    pg.wait_for_timeout(850)
    pg.mouse.up()
    note = pg.locator('.toast').inner_text()
    check('Laufende Linkkopie blockiert Langdruck ohne Verweis auf einen offenen Dialog',
          'laufende Kopie' in note and 'schließen' not in note and run('pending.length') == 1)
    run('pending.shift().reject()')
    field.wait_for(timeout=3000)
    check('Ablehnung bietet nur den Link manuell an', field.input_value() == B + 'clip.webm' and not full.count())
    old = field.element_handle()
    pg.evaluate("document.querySelector('video').src = '/clip.webm?wechsel'")
    field.wait_for(state='detached', timeout=1500)
    check('Medienwechsel entfernt die manuelle Auswahl', old.evaluate('t => !t.isConnected && !t.value'))
    pg.wait_for_function('document.querySelector("video").currentTime > 0')
    share_from_sheet()
    pg.evaluate("history.replaceState(null, '', '/spa.html')")
    run('pending.shift().reject()')
    check('Späte Ablehnung nach Wechsel öffnet keinen Dialog', field.count() == 0 and run('writes.length') == 2)
    share_from_sheet()
    open_dialog()
    run('pending.shift().resolve()')
    check('Vorherige Linkkopie wird als solche bestätigt', pg.locator('.diag [role=status]').inner_text() == 'Link kopiert – in YTDLnis einfügen'
          and field.input_value().startswith('Kadri – anonymisierte Diagnose'))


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

        pending_cases()
        player_case()
        link_cases()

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
        pg.evaluate("document.querySelector('video').muted = false")
        play = pg.locator('.pill.on button[aria-label="Im Videoplayer öffnen"]')
        play.wait_for(timeout=10000)
        play.hover()
        pg.mouse.down()
        pg.wait_for_timeout(850)
        pg.mouse.up()
        field.wait_for(timeout=4000)
        check('Langdruck ohne API bietet ausschließlich markierte anonyme Diagnose im Dialog',
              field.evaluate(r"""t => t.value.startsWith('Kadri – anonymisierte Diagnose') &&
                  !/diag\.test|direct\.html|clip\.webm/.test(t.value) &&
                  t.selectionStart === 0 && t.selectionEnd === t.value.length""")
              and full.count() == 0 and pg.evaluate('fields === 0'))
        check('Manueller Weg ohne Erfolgsmeldung',
              'Nicht automatisch kopiert' in pg.locator('.diag [role=status]').inner_text()
              and 'Diagnose kopiert' not in pg.locator('.toast').inner_text())
        old = field.element_handle()
        pg.keyboard.press('Escape')
        check('Manueller Text wird beim Schließen geleert', old.evaluate('t => !t.value && !t.isConnected'))
        share_from_sheet()
        field.wait_for(timeout=4000)
        link = field.input_value()
        check('Auf HTTP ist der echte Link markiert, ohne Vollbericht oder Seitenfeld',
              link == 'http://diag.test:%d/clip.webm' % PORT and full.count() == 0 and pg.evaluate('fields === 0')
              and field.evaluate('t => t.selectionStart === 0 && t.selectionEnd === t.value.length'))
        old = field.element_handle()
        pg.keyboard.press('Control+c')
        pg.evaluate("history.pushState(null, '', '/anderes.html')")
        field.wait_for(state='detached', timeout=1500)
        check('SPA-Wechsel entfernt den manuellen Link', old.evaluate('t => !t.value && !t.isConnected'))
        open_dialog()
        full.click()
        check('Manuelle Auswahl bleibt im Dialog', field.evaluate('t => t.value.startsWith("Kadri 1.") && t.selectionStart === 0 && t.selectionEnd === t.value.length'))
        check('Kein Ersatzfeld im Seitendokument', pg.evaluate('fields === 0'))
        check('Ehrlicher Kopierstatus', pg.evaluate('() => %s.querySelector(".diag").textContent.includes("manuell")' % R))
        pg.evaluate('dispatchEvent(new PageTransitionEvent("pagehide", {persisted:true}))')
        check('pagehide entfernt den Dialog', pg.locator('.diag').count() == 0)
        pg.goto(B + 'direct.html')
        check('Strg+C überträgt den markierten Link ins System', pg.evaluate('navigator.clipboard.readText()') == link)
    finally:
        ctx.close()
        shutdown()
done()
