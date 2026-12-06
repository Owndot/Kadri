"""P0-B Mutationsprüfer (NO-GO §10): 38 bisherige Mutationen – 30 Entwicklermutationen (22 Re-Audit M*/MA*/MB* aus fee02fc,
8 eigene N1–N8) und 8 unabhängige Auditmutationen (OM1–OM6, OM2b, OM3b aus dem P0-B-Audit, x_own_mutations.py) – plus
gezielte neue Mutationen P1–P9 für die NO-GO-Befunde. OM2s rekonstruiert die semantische Schwächung von OM2, deren Originaltext
seit F-B2-1 fail-closed wirkt. Alle gegen einen festen Endstand dieses Branches.

Bewertung (§10): je Mutation sind im Voraus Zusicherungen benannt (Prüfer + Namenspräfix). ERKANNT nur, wenn mindestens eine
benannte Zusicherung im unmutierten Kontrolllauf (CTRL) OK ist und im aktivierten Mutanten als FAIL erscheint. Absturz,
Zeitgrenze, fremde FAILs, geänderte Nenner oder schon in der Kontrolle bestehende FAILs zählen NICHT.

Je Mutation: Wegwerf-Worktree des Endstands, exakte Textersetzung (jede genau 1×), Diff + SHA-256, Aktivierungsnachweis
(mutierter Text im Worktree UND im gebauten content.js/background.js der Testfassung), Prüfer, danach Worktree und Bauten
entfernt (Aufräumnachweis). Keine Mutation gelangt in einen Commit. Ersetzungstexte, die sich durch die NO-GO-Korrekturen
geändert haben (N4, N5, OM1, OM3, OM3b, OM4, OM5), sind semantisch gleich auf den neuen Code portiert (PORT im Eintrag).

Aufruf (aus dem Repository; e2e-Prüfer benutzen feste Ports – parallele Läufe nur in getrennten Netz-Namespaces):
  AUDIT_DIR=<dir> P0B_END=<commit> python3 tests/p0b_mutation_check.py CTRL | <ID> [<ID> …] | ALL | EVAL
AUDIT_DIR enthält harness/ (Desktop-Helper-Harness mit classes/), auditchecks/ (x_bridge_audit.js, x_audit_ext.py, nur als
zusätzliche Prüfer der Re-Audit-Mutationen) und erhält logs/mut/<ID>/ (diff.patch, result.json, je Prüfer ein Protokoll).
EVAL wertet die vorhandenen Protokolle erneut gegen CTRL aus (ohne neuen Lauf) und schreibt logs/mut/summary.json."""
import hashlib, json, os, shutil, subprocess, sys

S = os.environ.get('AUDIT_DIR', '/tmp/kadri-audit')
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
END = os.environ.get('P0B_END', '')
BG, C040, C170, C125, C130 = 'chrome/background.js', 'src/040-quellen-netzwerk.js', 'src/170-player-laden.js', 'src/125-player-hls.js', 'src/130-player-aufbau.js'
C038, C039, C046, C060, C105, C180 = ('src/038-dash-manifest.js', 'src/039-dash-fingerprint.js', 'src/046-dash-ebenen.js',
                                     'src/060-quellen-zuordnung.js', 'src/105-download-knopf.js', 'src/180-player-bedienung.js')

# Prüfer: Kurzname → Aufruf. node: node <wt>/<skript> <wt>/<arg>; nodewt: node <wt>/<skript> <wt>; audnode: Auditprüfer;
# comp: Komponententest aus <wt>/tests; e2e: echte Erweiterung (Testfassung, prod=True: Produktfassung)
TESTERS = {
    'probe': ('node', 'tests/type_probe_bridge_check.js', BG),
    'audb': ('audnode', 'x_bridge_audit.js', BG),
    'fresh': ('nodewt', 'tests/dash_fresh_check.js'),
    'b3dev': ('nodewt', 'tests/dash_epoch_b3_check.js'),
    'epoch': ('nodewt', 'tests/dash_epoch_check.js'),
    'bind': ('nodewt', 'tests/dash_bind_check.js'),
    'contract': ('nodewt', 'tests/dash_evidence_contract_check.js'),
    'planhelper': ('helper', 'dash_plan_helper_check.py'),
    'nocors': ('comp', 'test_p0a_nocors_type.py'),
    'atp': ('comp', 'test_p0a_auth_type_probe.py'),
    'apb': ('comp', 'test_p0a_auth_probe_binding.py'),
    'planwin': ('comp', 'test_dash_plan_window.py'),
    'fp': ('comp', 'test_dash_fp.py'),
    'alt': ('comp', 'test_dash_alt.py'),
    'mpd': ('comp', 'test_dash_mpd.py'),
    'atpe': ('e2e', 'test_p0a_auth_type_probe_ext.py', False),
    'nogo': ('e2e', 'test_p0a_auth_nogo_ext.py', False),
    'dnr': ('e2e', 'test_p0a_auth_dnr_ext.py', False),
    'm9': ('e2e', 'test_p0b_m9_header_lifetime_ext.py', False),
    'prodext': ('e2e', 'test_p0a_auth_prod_ext.py', True),
    'xaud_b2': ('e2e', 'x_audit_ext.py', False, 'b2'),
    'xaud_b3p': ('e2e', 'x_audit_ext.py', True, 'b3'),
}


def X(edits, testers, expect, desc='', port=''):
    return {'edits': edits, 'testers': testers, 'expect': expect, 'desc': desc, 'port': port}


NODE = ('node', 'tests/type_probe_bridge_check.js', BG)
AUD = ('audnode', 'x_bridge_audit.js', BG)
def comp(t): return ('comp', t)
def e2e(t, *a, prod=False): return ('e2e', t, prod) + a
def nodewt(t): return ('nodewt', t)


# Ersetzungen je Mutation (Re-Audit-Texte unverändert). Der zweite Eintrag (frühere Prüferliste) ist nur noch Historie;
# maßgeblich sind PLAN (Prüfer) und die benannten Zusicherungen.
M = {
    # ---------- Re-Audit (fee02fc mutate.py, Texte unverändert; Prüferlisten um die P0-B-Testkorrekturen ergänzt) ----------
    'M1': ([(C170, "if (type !== 'file') { tryNext(); return; }", "if (type !== 'file' && type !== 'claimed-file') { tryNext(); return; }"),
            (C125, "return type === 'file';", "return type === 'file' || type === 'claimed-file';")], [comp('test_p0a_nocors_type.py')]),
    'M2': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
            (C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return u.protocol === location.protocol;")],
           [NODE, e2e('test_p0a_auth_type_probe_ext.py')]),
    'M3': ([(BG, "    while (n < TYPE_PROBE_BYTES) {", "    for (;;) {"), (BG, "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n);\n      buf.set(value.subarray(0, k), n); n += k;",
            "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n); if (k > 0) { buf.set(value.subarray(0, k), n); n += k; }")], [NODE]),
    'M4': ([(BG, "redirect: probe ? 'error' : 'follow'", "redirect: 'follow'")], [NODE]),
    'M6': ([(BG, "    if (hit) return { ok: false, type: hit.t === 'hls' || hit.t === 'dash' ? hit.t : 'unknown' };\n    if (Object.keys(t).length >= TYPE_PROBE_SLOTS) return { ok: false, type: 'unknown' };", "")],
           [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
    'M7': ([(C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return true;")], [comp('test_p0a_auth_type_probe.py')]),
    'M8': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
            (BG, "credentials: m.anonymous ? 'omit' : 'include'", "credentials: (m.anonymous && !probe) ? 'omit' : 'include'")], [NODE]),
    'M9': ([(BG, "      await resetHeaders();   // fetch resolved at final headers, before consuming the response body\n", ""),
            (BG, "      if (probe) { const type = await typeProbeRead(res, ac); typeProbeNote", "      if (probe) { const type = await typeProbeRead(res, ac); await resetHeaders(); typeProbeNote")], [NODE, AUD]),
    'M10': ([(BG, "  if (a.protocol !== b.protocol || (b.protocol !== 'https:' && b.protocol !== 'http:')) return 'anderes Schema';", ""),
             (C040, "return u.protocol === location.protocol && baseDomain", "return baseDomain")], [NODE]),
    'MB1a': ([(BG, "if (!key || (type !== 'hls' && type !== 'dash')) return Promise.resolve();", "if (!key || (type !== 'hls' && type !== 'dash' && type !== 'file')) return Promise.resolve();"),
              (BG, "if (hit) return { ok: false, type: hit.t === 'hls' || hit.t === 'dash' ? hit.t : 'unknown' };", "if (hit) return { ok: false, type: hit.t || 'unknown' };")],
             [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
    'MB1b': ([(C040, "if (type === 'hls' || type === 'dash') noteMediaType(u, type);   // einschränkend: dokumentweit", "if (type) noteMediaType(u, type);")],
             [comp('test_p0a_auth_probe_binding.py')]),
    'MB2': ([(BG, "function firstPartyContext(sender, from) {\n", "function firstPartyContext(sender, from) {\n  return true;\n")],
            [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
    'MB3a': ([(C170, "          ap.left = 0;\n", "")], [comp('test_p0a_auth_probe_binding.py')]),
    'MB3b': ([(C170, "          if (t || !current() || !ap || ap.left < 1 || !ap.key || mediaEvidenceKey(u) !== ap.key) return t;\n          ap.left = 0;\n",
               "          const os = srcOf(orig);\n          if (t || !current() || !ap || !os || dashUrlKey(os) !== dashUrlKey(u)) return t;\n")], [comp('test_p0a_auth_probe_binding.py')]),
    'MB4': ([(BG, "  const store = api.storage && api.storage.session;", "  const store = globalThis.__mem || (globalThis.__mem = { _m: {}, get: async (k) => ({ [k]: globalThis.__mem._m[k] }), set: async (o) => Object.assign(globalThis.__mem._m, o) });")],
            [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
    'M9b': ([(BG, "        credSites.clear();\n        await stripUpdate();\n        unlock(true);", "        unlock(true);")], [NODE]),
    'MA1': ([(C040, "    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile",
              "    if (st && st.authFile && st.authFile === mediaEvidenceKey(u)) return 'file';\n    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile")],
            [comp('test_p0a_auth_type_probe.py'), comp('test_p0a_auth_probe_binding.py')]),
    'MA2': ([(C130, "    st.authProbe = opts && opts.userTap", "    st.authFile = (typeof __lastAuth !== 'undefined' && __lastAuth.f) || '';\n    st.authProbe = opts && opts.userTap"),
             (C170, "if (r === 'file' && current()) st.authFile = mediaEvidenceKey(u);", "if (r === 'file' && current()) { st.authFile = mediaEvidenceKey(u); globalThis.__lastAuth = { f: st.authFile }; }")],
            [comp('test_p0a_auth_type_probe.py'), comp('test_p0a_auth_probe_binding.py'), e2e('test_p0a_auth_nogo_ext.py')]),
    'MA3': ([(BG, "  if (sender.origin === 'null') return false;\n", "")], [NODE, AUD, e2e('x_audit_ext.py', 'b2')]),
    'MA4': ([], [e2e('test_p0a_auth_prod_ext.py', prod=True), e2e('x_audit_ext.py', 'b3', prod=True)]),   # Produktfassung mit offenem Shadow-DOM (nach dem Bau)
    'MA5': ([(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP);", "    const want = NET_RULES.map((r) => r.id);"),
             (BG, "        addRules: NET_RULES.concat(stripRule()),\n", "        addRules: NET_RULES,\n"),
             (BG, "          NET_RULES.concat(stripRule()).every(", "          NET_RULES.every(")],
            [NODE, AUD, e2e('test_p0a_auth_dnr_ext.py')]),
    'MA6': ([(BG, "function typeProbeSerial(fn) { const p = typeProbeChain.then(fn, fn); typeProbeChain = p.catch(() => {}); return p; }",
              "function typeProbeSerial(fn) { return Promise.resolve().then(fn); }")], [NODE, AUD]),
    # ---------- P0-B: neue Mutationen ----------
    # N1 veralteter eigener Kandidat akzeptiert (aktuelle Entscheidung muss das eigene MPD binden)
    'N1': ([(C105, "      if (!r || r.state !== 'bound' || (r.alt || '') !== (d.offer.alt || '')) return false;", "      if (!r || (r.alt || '') !== (d.offer.alt || '')) return false;")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N2 Nachprüfung nach der Planantwort fehlt (Webseitenknopf und Player)
    'N2': ([(C105, "    if (!dashOfferStill(d, sel.bind, scope)) { fuiLog(rid, 'plan:ende', 'nicht-mehr-aktuell'); toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n", ""),
            (C180, "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n", "")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N3 Fremdkandidat ersetzt eigene Frische (irgendein gebundenes MPD genügt)
    'N3': ([(C105, "      const own = mine ? b.list.filter((e) => e.p === mine) : [];\n      if (own.length !== 1) return false;\n      const r = b.res[own[0].key];\n"
             "      if (!r || r.state !== 'bound' || (r.alt || '') !== (d.offer.alt || '')) return false;\n"
             "      if (b.list.some((e) => e.p !== mine && b.res[e.key] && (b.res[e.key].state === 'bound' || b.res[e.key].reason === 'konkurrenz'))) return false;",
             "      if (!b.list.some((e) => b.res[e.key] && b.res[e.key].state === 'bound')) return false;")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N4 500-ms-Rückdatierung wieder eingeführt
    # PORT: Epochenbeginn wird in dashEpochNew gesetzt (früher dashEpochOf) – Rückdatierung um 500 ms für loadstart
    'N4': ([(C060, "const broken0 = dashClockBroken, t = dashNow();",
             "const broken0 = dashClockBroken, t = dashNow() - (by === 'loadstart' || by === 'seite-loadstart' ? 500 : 0);")],
           [nodewt('tests/dash_epoch_b3_check.js'), nodewt('tests/dash_epoch_check.js')]),
    # N5 Anfragebeginn ignoriert (Ankunftszeit statt Anfragebeginn)
    # PORT: Zugehörigkeit jetzt über dashHitAdmit – Mutant zählt nach Ankunftszeit statt Anfragebeginn
    'N5': ([(C038, "const hs = fromOk ? valid.filter((h) => dashHitAdmit(h, from, now)) : [];", "const hs = fromOk ? valid.filter((h) => h.t > from && h.t <= now) : [];")],
           [nodewt('tests/dash_epoch_b3_check.js'), nodewt('tests/dash_bind_check.js')]),
    # N6 obere Segmentplangrenze fehlt
    'N6': ([(C038, "n >= r.lo && n < r.hi;", "n >= r.lo;")], [comp('test_dash_plan_window.py'), comp('test_dash_fp.py')]),
    # N7 falsche Periodenposition akzeptiert (untere Grenze des Periodenfensters fehlt)
    'N7': ([(C038, "n >= r.lo && n < r.hi;", "n >= 0 && n < r.hi;")], [comp('test_dash_plan_window.py')]),
    # N8 mehrdeutige Alternative als eindeutig behandelt
    'N8': ([(C038, "      if (mixed) { r.reason = 'alt-mixed'; return; }\n", "")], [comp('test_dash_plan_window.py'), comp('test_dash_alt.py')]),
    # ---------- unabhängige Auditmutationen (P0-B-Audit x_own_mutations.py; jetzt mit regulären Entwicklerprüfern) ----------
    # PORT OM1: Vergleich jetzt mit Generation/safe – Mutant entfernt den gesamten Epochenvergleich
    'OM1': ([(C105, "    if (!ep || ep.safe === false || ep.gen !== d.epochGen || !(ep.at === d.epoch) || ep.by !== d.epochBy) return false;", "    if (!ep) return false;")], []),
    # OM2 (Originaltext des Audits): ohne Scope. Seit F-B2-1 ist ein fehlender Scope fail-closed – die beabsichtigte Schwächung
    # (Abbruch bei offener Auswahl unbemerkt) entsteht dadurch nicht mehr; der Mutant verliert stattdessen jeden gültigen Start
    # (erkannt über die Positivkontrolle). OM2s rekonstruiert die ursprüngliche semantische Schwächung: ein Scope, der den
    # Ablaufabbruch nie sieht.
    'OM2': ([(C105, "!dashOfferStill(d, bind, () => pageDlFlowOk(planRid))", "!dashOfferStill(d, bind)")], []),
    'OM2s': ([(C105, "!dashOfferStill(d, bind, () => pageDlFlowOk(planRid))", "!dashOfferStill(d, bind, () => true)")], []),
    'OM2b': ([(C180, "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n"
                     "        if (p.job && hdlActive(p.job)) { st.hdl.url = d.offer.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }\n",
               "        if (p.job && hdlActive(p.job)) { st.hdl.url = d.offer.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }\n"
               "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n")], []),
    # PORT OM3: Grenze jetzt im gemeinsamen Vertrag dashHitAdmit – s >= from
    'OM3': ([(C038, "&& s > from && s <= t && t <= now;", "&& s >= from && s <= t && t <= now;")], []),
    # PORT OM3b: ein Verbraucher (Ebenen-Klassifikation src/046) zählt 1 s vor der Grenze mit
    'OM3b': ([(C046, "if (!dashHitAdmit(x, from, now)) return;", "if (!dashHitAdmit(x, from - 1000, now)) return;")], []),
    # PORT OM4: loadstart am bereits sicher beobachteten Element erzeugt keine neue Epoche (alte wird wiederverwendet)
    'OM4': ([(C060, "    else dashEpochNew(v, e.type, true, dashSrcOf(v));", "    else if (!dashEpoch.get(v) || !dashEpoch.get(v).safe) dashEpochNew(v, e.type, true, dashSrcOf(v));")], []),
    # PORT OM5: Fenster der ersten Darstellung für alle (Plan-Schlüssel mit Darstellung 0)
    'OM5': ([(C038, "const w = admit ? admit.get(g + '|' + alt.sel.join(';')) : null;", "const w = admit ? admit.get(0 + '|' + alt.sel.join(';')) : null;")], []),
    'OM6': ([(C038, "(r.alt ? Object.assign(x, { alt: r.alt }) : x)", "x")], []),
    # ---------- NO-GO §10: gezielte neue Mutationen ----------
    # P1 Wiederverwendung einer alten Epochenidentität (Generation wird nicht erneuert)
    'P1': ([(C060, "const r = { gen: ++dashGenSeq, t: t,", "const r = { gen: dashGenSeq || ++dashGenSeq, t: t,")], []),
    # P2 seitengesteuerte Rückdatierung: kadri-ls (page.js, Date.now der Seite) setzt den Epochenbeginn früher
    'P2': ([(C060, "    dashEpochLs.set(v, d);   // nur Diagnose (Anzahl der Seitenmeldungen), nie für die Epoche\n",
             "    dashEpochLs.set(v, d);   // nur Diagnose (Anzahl der Seitenmeldungen), nie für die Epoche\n"
             "    { const r = dashEpoch.get(v), t = +e.detail; if (r && isFinite(t) && t > 0 && t < r.t) r.t = t; }\n")], []),
    # P3a/P3b ungeprüfte Vermischung von Zeitachsen: Wanduhr statt Dokumentachse im Entscheider bzw. in der Ebenen-Diagnose
    'P3a': ([(C038, "const res = {}, now = dashNow(), from = c.from, vid = c.video || {};", "const res = {}, now = Date.now(), from = c.from, vid = c.video || {};")], []),
    'P3b': ([(C046, "const from = v ? dashFromOf(v) : Infinity, now = dashNow();", "const from = v ? dashFromOf(v) : Infinity, now = Date.now();")], []),
    # P4 akzeptierte zukünftige Zeitpunkte (Antwortende/Anfragebeginn nach „jetzt“)
    'P4': ([(C038, "&& s > from && s <= t && t <= now;", "&& s > from && s <= t;")], []),
    # P5 fehlender Scope gilt als gültig
    'P5': ([(C105, "    if (typeof scopeOk !== 'function') return false;\n", "    if (typeof scopeOk !== 'function') scopeOk = () => true;\n")], []),
    # P6 falsche Projektionszuordnung: jede Alternative erhält das Fenster der ersten Projektion
    'P6': ([(C038, "const w = admit ? admit.get(g + '|' + alt.sel.join(';')) : null;", "const w = admit ? admit.get(g + '|' + rAlts[0].sel.join(';')) : null;")], []),
    # P7a nicht zulässige Codecs: abgelehnte Projektion (Gate nicht ok) liefert trotzdem Fenster.
    # Analyse (Lauf 1 nicht erkannt): dfpGate liefert bei JEDER Ablehnung video=[] und audio=[] (res-Vorgabe), take() trägt dann
    # nichts in admit ein; nur der Diagnosezähler plan.admitted steigt (im Produkt ungenutzt). Für die Fenster äquivalent –
    # die beabsichtigte Schwächung „Fenster trotz Ablehnung“ prüfen P7b (Darstellungen außerhalb der Optionen) und P9.
    'P7a': ([(C039, "      if (!gate || !gate.ok) return;\n", "      if (!gate) return;\n")], []),
    # P7b nicht zulässige Darstellungen (Text/Bild/fremde Codecs) einer zulässigen Projektion erhalten Fenster
    'P7b': ([(C039, "      gate.video.concat(gate.audio).forEach((o) => {", "      m.reps.map((r, i) => ({ index: i })).forEach((o) => {")], []),
    # P8a first-wins bei Kollision im Stückabgleich
    'P8a': ([(C038, "      if (hit.rep !== m.rep || hit.idx !== m.idx || !!hit.init !== !!m.init) return null;",
              "      if (hit.rep !== m.rep || hit.idx !== m.idx || !!hit.init !== !!m.init) continue;")], []),
    # P8b first-wins bei Fensterkollision über Projektionen (Plan-Schlüssel).
    # Analyse (Lauf 1 nicht erkannt): Das Fenster einer Darstellung hängt nur von ihrer eigenen Kette ab, und deren Teil-Auswahl
    # ist Teil des Schlüssels; eine Ausschlussursache einer Projektion (z. B. uri-length) ergibt kein Fenster statt eines anderen.
    # Kein bekannter Eingabefall mit widersprüchlichen Fenstern unter demselben Schlüssel – defensiver Zweig, nicht als
    # äquivalent bewiesen; first-wins im Stückabgleich prüft P8a.
    'P8b': ([(C039, "        else { const q = admit.get(key); if (q && (q.first !== w.first || q.count !== w.count)) admit.set(key, null); }\n", "")], []),
    # P9 Planfenster trotz vollständiger Planablehnung (Rückfall auf die Manifestfenster)
    'P9': ([(C038, "const w = admit ? admit.get(g + '|' + alt.sel.join(';')) : null;", "const w = admit && admit.size ? admit.get(g + '|' + alt.sel.join(';')) : (win && win[g]);")], []),
}
# Prüfer je Mutation (Kurznamen aus TESTERS) und im Voraus benannte Zusicherungen [(Prüfer, Namenspräfix)].
PLAN = {
    'M1': (['nocors'], []), 'M2': (['probe', 'atpe', 'audb'], []), 'M3': (['probe'], []), 'M4': (['probe'], []),
    'M6': (['probe', 'nogo'], []), 'M7': (['atp'], []), 'M8': (['probe'], []), 'M9': (['probe', 'audb', 'm9'], []),
    'M9b': (['probe', 'dnr', 'm9'], []), 'M10': (['probe'], []), 'MB1a': (['probe', 'nogo'], []), 'MB1b': (['apb'], []),
    'MB2': (['probe', 'nogo'], []), 'MB3a': (['apb'], []), 'MB3b': (['apb'], []), 'MB4': (['probe', 'nogo'], []),
    'MA1': (['atp', 'apb'], []), 'MA2': (['atp', 'apb', 'nogo'], []), 'MA3': (['probe', 'audb', 'xaud_b2'], []),
    'MA4': (['prodext', 'xaud_b3p'], []), 'MA5': (['probe', 'audb', 'dnr'], []), 'MA6': (['probe', 'audb'], []),
    'N1': (['fresh'], []), 'N2': (['fresh'], []), 'N3': (['fresh'], []), 'N4': (['b3dev', 'epoch'], []), 'N5': (['b3dev', 'bind'], []),
    'N6': (['planwin', 'fp', 'planhelper'], []), 'N7': (['planwin', 'planhelper'], []), 'N8': (['planwin', 'alt'], []),
    'OM1': (['fresh'], []), 'OM2': (['fresh'], []), 'OM2s': (['fresh'], []), 'OM2b': (['fresh'], []), 'OM3': (['b3dev', 'bind', 'contract'], []),
    'OM3b': (['contract', 'b3dev'], []), 'OM4': (['epoch', 'b3dev'], []), 'OM5': (['planwin', 'planhelper'], []), 'OM6': (['alt', 'planhelper'], []),
    'P1': (['fresh', 'b3dev', 'epoch'], []), 'P2': (['b3dev', 'epoch'], []), 'P3a': (['bind', 'b3dev'], []), 'P3b': (['contract'], []),
    'P4': (['contract', 'b3dev', 'bind'], []), 'P5': (['fresh'], []), 'P6': (['planhelper', 'alt'], []),
    'P7a': (['planhelper', 'fp', 'mpd'], []), 'P7b': (['planhelper', 'mpd'], []), 'P8a': (['planhelper', 'bind'], []),
    'P8b': (['planhelper'], []), 'P9': (['planhelper', 'mpd', 'fp', 'bind'], []),
}
# Im Voraus benannte Zusicherungen (Prüfer, Namenspräfix bzw. „*enthält“) – ERKANNT nur bei OK in CTRL und FAIL im Mutanten
EXPECT = {
    'M1': [('nocors', 'A1 .mp4-HLS ohne CORS')],
    'M2': [('probe', 'kein Abruf: andere Site'), ('atpe', 'E5: andere Site')],
    'M3': [('probe', 'Range ignoriert (32 MiB')],
    'M4': [('probe', 'gleiche Site (Subdomain): genau ein Abruf')],
    'M6': [('probe', 'Gedächtnis nach Erfolg (file)'), ('nogo', 'B-1 verzögerte positive Antwort')],
    'M7': [('atp', 'K4: andere Site')],
    'M8': [('probe', 'kein Abruf: andere Site')],
    'M9': [('m9', 'B Ausnahme der Probe endet mit dem Kopf'), ('m9', 'B nach dem Kopf keine Ausnahme mehr'), ('m9', 'F Gate während des Body-Reads frei')],
    'M9b': [('probe', 'nach dem Abruf: keine temporären Regeln, Regel 80 ohne Ausnahme'), ('m9', 'A Ausnahme A steht ab spätestens der Ankunft')],
    'M10': [('probe', 'kein Abruf: https-Seite, http-Quelle')],
    'MB1a': [('probe', 'Gedächtnis nach Erfolg (file)'), ('nogo', 'B-1 T2D')],
    'MB1b': [('apb', 'B-1 gleiches Dokument: zweiter Öffnungsvorgang')],
    'MB2': [('probe', 'B-2 Typprobe abgelehnt ohne Abruf: iframe derselben Site'), ('nogo', 'B-2 T3P')],
    'MB3a': [('apb', 'B-3: fünf Kandidaten')],
    'MB3b': [('apb', 'B-3 Rotation')],
    'MB4': [('probe', 'B-4 Sitzungsspeicher ohne Adresse'), ('nogo', 'B-4 T5')],
    'MA1': [('atp', 'K1: späterer HLS-Beleg')],
    'MA2': [('atp', 'K5: früherer'), ('apb', 'B-1 gleiches Dokument: zweiter Öffnungsvorgang'), ('nogo', 'B-1 gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden')],
    'MA3': [('probe', 'B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker Herkunft')],
    'MA4': [('prodext', 'MA4 Produktfassung')],
    'MA5': [('probe', 'MA5 Regel 80'), ('dnr', 'MA5: nach dem Neustart')],
    'MA6': [('probe', 'B-4 4 gleichzeitige Reservierungen')],
    'N1': [('fresh', 'B2 Komparator: eigener Kandidat veraltet (nicht mehr gebunden), Fremd-MPD frisch')],
    'N2': [('fresh', 'B2 Knopf: Wechsel während der Planantwort'), ('fresh', 'B2 Player: Wechsel während der Planantwort')],
    'N3': [('fresh', 'B2 Komparator: Fremd-MPD inzwischen gebunden')],
    'N4': [('epoch', 'loadstart selbst gesehen'), ('b3dev', 'B3-01 ')],
    'N5': [('b3dev', 'B3-02 '), ('bind', 'Epoche: vor Beginn angefragt')],
    'N6': [('planwin', 'B4 g02: Planfenster aus dem Modell'), ('planwin', 'B4 g02: 6, 7, 8'), ('fp', 'P0-B B4: Plan mit 10 Stücken'), ('planhelper', '*: PLAN')],
    'N7': [('planwin', 'B4 Periodenfenster first>0'), ('planwin', 'B4 falsche Periodenposition'), ('planhelper', '*: PLAN')],
    'N8': [('alt', '… CDN-Wechsel innerhalb einer Folge')],
    'OM1': [('fresh', 'B2 Komparator: Quellenwechsel'), ('fresh', 'B2 Komparator: neue Medienepoche mit IDENTISCHEM')],
    'OM2': [('fresh', 'B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2)'), ('fresh', 'B2 Knopf: durchgehend gültig (Gegenkontrolle)')],
    'OM2s': [('fresh', 'B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2)')],
    'OM2b': [('fresh', 'B2 Player: „läuft schon“ nach Verfall')],
    'OM3': [('b3dev', 'B3-03 '), ('contract', '046 Diagnose: Anfragebeginn exakt auf der Grenze'), ('contract', '040 played: Stück exakt auf der Grenze')],
    'OM3b': [('contract', '046 Diagnose: Anfragebeginn exakt auf der Grenze')],
    'OM4': [('epoch', 'neues loadstart (neue MediaSource im selben Element)'), ('b3dev', 'B3-06 ')],
    'OM5': [('planwin', 'B4 '), ('planhelper', '*: SOUND'), ('planhelper', '*: COMPL')],
    'OM6': [('alt', '… gleiche Pfade auf der ERSTEN Alternative'), ('planhelper', 's14-rep-alts.mpd: SOUND'), ('planhelper', 's13-identical-alts.mpd: SOUND'),
            ('planhelper', 'Pflicht s15: eindeutige')],
    'P1': [('b3dev', 'B3-14 '), ('epoch', 'neues loadstart (neue MediaSource im selben Element)')],
    'P2': [('b3dev', 'B3-22 '), ('b3dev', 'B3-23 '), ('epoch', 'loadstart verpasst, page.js meldet es'), ('epoch', '… eine (frühere) Meldung von page.js')],
    'P3a': [('b3dev', 'B3-12 '), ('b3dev', 'B3-29 '), ('b3dev', 'B3-30 '), ('b3dev', 'B3-35 '), ('b3dev', 'B3-17 '),
            ('bind', '3 aufeinanderfolgende Stücke derselben Darstellung, kürzlich')],
    'P3b': [('contract', '046 Diagnose: Antwortende in der Zukunft'), ('contract', 'statisch: src/046 dashLevelsFor ohne Date.now')],
    'P4': [('contract', '046 Diagnose: Antwortende in der Zukunft'), ('contract', '040 played: Antwortende in der Zukunft'), ('b3dev', 'B3-29 '), ('b3dev', 'B3-31 ')],
    'P5': [('fresh', 'B2 Komparator: scopeOk fehlend')],
    'P6': [('planhelper', '*: SOUND'), ('planhelper', '*: PLAN'), ('planhelper', 'Pflicht s15'), ('alt', '… gleiche Pfade auf der ERSTEN Alternative'),
           ('planhelper', 'Pflicht s08-alt-urilength: Projektion m:1')],
    'P7a': [('planhelper', '*: PLAN'), ('planhelper', '*: REJECT'), ('fp', 'P0-B NO-GO B4: dasselbe MPD ohne Tonspur'), ('mpd', 'P0-B NO-GO B4: SegmentList-Fixture mit HE-AAC')],
    'P7b': [('planhelper', 'Pflicht s02-text-image-first'), ('planhelper', 'Pflicht g10-avc-and-hevc'), ('planhelper', '*: PLAN')],
    'P8a': [('planhelper', '*: AMBIG'), ('planhelper', 'Pflicht s15: mehrdeutige Adresse')],
    'P8b': [('planhelper', '*: AMBIG'), ('planhelper', '*: SOUND'), ('planhelper', 'Pflicht s04-windows-differ')],
    'P9': [('planhelper', '*: REJECT'), ('planhelper', 'Pflicht s01-two-periods'), ('planhelper', 'Pflicht s09-collision'),
           ('mpd', 'P0-B NO-GO B4: SegmentList-Fixture mit HE-AAC'), ('fp', 'P0-B NO-GO B4: dasselbe MPD ohne Tonspur'), ('bind', 'kein zulässiger Helper-Plan')],
}
DEV_IDS = ['M1', 'M2', 'M3', 'M4', 'M6', 'M7', 'M8', 'M9', 'M9b', 'M10', 'MB1a', 'MB1b', 'MB2', 'MB3a', 'MB3b', 'MB4', 'MA1', 'MA2', 'MA3',
           'MA4', 'MA5', 'MA6', 'N1', 'N2', 'N3', 'N4', 'N5', 'N6', 'N7', 'N8']
AUDIT_OM_IDS = ['OM1', 'OM2', 'OM2s', 'OM2b', 'OM3', 'OM3b', 'OM4', 'OM5', 'OM6']
NEW_IDS = ['P1', 'P2', 'P3a', 'P3b', 'P4', 'P5', 'P6', 'P7a', 'P7b', 'P8a', 'P8b', 'P9']
ALL_IDS = DEV_IDS + AUDIT_OM_IDS + NEW_IDS


def sh(cmd, **k):
    return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)


def parse(txt):
    """OK/PASS- und FAIL-Zeilen (ohne Statuswort); assert-basierte Prüfer: „AssertionError [ERR_ASSERTION]: <Name> …“ = FAIL."""
    oks, fails = [], []
    for l in txt.splitlines():
        if l.startswith('OK ') or l.startswith('PASS ') or l.startswith('ok '):
            oks.append(l.split(' ', 1)[1].strip())
        elif l.startswith('FAIL '):
            fails.append(l[5:].strip())
        elif l.startswith('AssertionError') and ']: ' in l:
            fails.append(l.split(']: ', 1)[1].strip())
    return oks, fails


def run_tester(name, wt, ext_test, ext_prod, ld):
    t = TESTERS[name]
    if t[0] == 'node':
        r = sh(['node', os.path.join(wt, t[1]), os.path.join(wt, t[2])], cwd=wt, timeout=900)
    elif t[0] == 'audnode':
        r = sh(['node', S + '/auditchecks/' + t[1], os.path.join(wt, t[2])], cwd=wt, timeout=900)
    elif t[0] == 'nodewt':
        r = sh(['node', os.path.join(wt, t[1]), wt], cwd=wt, timeout=900)
    elif t[0] == 'helper':
        r = sh('cd %s/tests && KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 1500 python3 -u %s' % (wt, S, t[1]), timeout=1600)
    elif t[0] == 'comp':
        r = sh('cd %s/tests && KADRI_EXT=%s KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 900 xvfb-run -a python3 -u %s'
               % (wt, ext_test, S, t[1]), timeout=1000)
    else:
        ext = ext_prod if t[2] else ext_test
        scr = S + '/auditchecks/' + t[1] if t[1].startswith('x_') else t[1]
        env = 'KADRI_PROD_EXT=%s ' % ext_prod if t[2] else ''
        r = sh('cd %s/tests && %sKADRI_EXT=%s KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 1500 xvfb-run -a python3 -u %s %s'
               % (wt, env, ext, S, scr, ' '.join(t[3:])), timeout=1600)
    out = r.stdout + r.stderr
    open(ld + '/' + name + '.log', 'w', encoding='utf-8').write(out)
    erg = [l for l in out.splitlines() if l.startswith('ERGEBNIS') or l.startswith('RESULT')]
    return {'exit': r.returncode, 'ergebnis': erg[-1] if erg else None}


def has(lines, prefix):
    """Zusicherung per Namenspräfix; „*text“ = Name enthält text (z. B. „*: REJECT“ – jede REJECT-Zusicherung des Prüfers)."""
    if prefix.startswith('*'):
        return any(prefix[1:] in l.split('  – ')[0] for l in lines)
    return any(l.startswith(prefix) for l in lines)


def evaluate(mid, res, ctrl):
    """Erkennung nur über benannte Zusicherungen: OK in CTRL und FAIL im Mutanten."""
    exp = []
    for tn, pre in EXPECT.get(mid, []):
        c = ctrl['tests'].get(tn) if ctrl else None
        m = res['tests'].get(tn)
        exp.append({'tester': tn, 'assertion': pre, 'okInControl': bool(c and has(c['oks'], pre) and not has(c['fails'], pre)),
                    'failInMutant': bool(m and has(m['fails'], pre))})
    res['expected'] = exp
    res['detected'] = any(e['okInControl'] and e['failInMutant'] for e in exp)
    # (nur Information: Absturz/Zeitgrenze/ohne Ergebniszeile – zählt nie als Erkennung)
    res['crashed'] = sorted(tn for tn, x in res['tests'].items() if x.get('exit') not in (0, 1) or not x.get('ergebnis'))
    nf = {}
    for tn, x in res['tests'].items():
        cf = set(ctrl['tests'].get(tn, {}).get('fails', [])) if ctrl else set()
        new = [l[:200] for l in x['fails'] if l not in cf]
        if new:
            nf[tn] = new
    res['newFailsVsControl'] = nf
    return res


def load_logs(ld, names):
    tests = {}
    for n in names:
        f = ld + '/' + n + '.log'
        if not os.path.exists(f):
            continue
        txt = open(f, encoding='utf-8').read()
        oks, fails = parse(txt)
        prev = {}
        try:
            prev = json.load(open(ld + '/result.json', encoding='utf-8'))['tests'].get(n, {})
        except Exception:
            pass
        tests[n] = {'exit': prev.get('exit'), 'ergebnis': prev.get('ergebnis'), 'oks': oks, 'fails': fails}
    return tests


def build(wt, out, mode):
    b = sh(['node', os.path.join(wt, 'tests', 'build_unpacked.js'), out, mode])
    assert b.returncode == 0, b.stderr


def run(mid):
    ld = S + '/logs/mut/' + mid
    shutil.rmtree(ld, ignore_errors=True)
    os.makedirs(ld)
    wt = S + '/mut/' + mid
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    r = sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END])
    assert r.returncode == 0, r.stderr
    names = sorted(set(n for k in ALL_IDS for n in PLAN[k][0])) if mid == 'CTRL' else PLAN[mid][0]
    edits = [] if mid == 'CTRL' else M[mid][0]
    for f, a, b in edits:
        p = os.path.join(wt, f)
        t = open(p, encoding='utf-8').read()
        assert t.count(a) == 1, (mid, f, t.count(a), a[:60])
        open(p, 'w', encoding='utf-8').write(t.replace(a, b))
    diff = sh(['git', '-C', wt, 'diff']).stdout
    ext_test, ext_prod = S + '/mut-ext/' + mid + '-test', S + '/mut-ext/' + mid + '-prod'
    build(wt, ext_test, 'test')
    if any(TESTERS[n][0] == 'e2e' and TESTERS[n][2] for n in names):
        build(wt, ext_prod, 'prod')
    activation = {}
    if mid == 'MA4':   # Vertrauensgrenze brechen: Produktfassung mit offenem Shadow-DOM (sonst identisch)
        c = open(ext_prod + '/content.js', encoding='utf-8').read()
        a = "root = hostEl.attachShadow({ mode: 'closed' });"
        assert c.count(a) == 1
        open(ext_prod + '/content.js', 'w', encoding='utf-8').write(c.replace(a, "root = hostEl.attachShadow({ mode: 'open' });"))
        diff = "--- prod/content.js (nach dem Bau)\n+++ prod/content.js (mutiert)\n-" + a + "\n+root = hostEl.attachShadow({ mode: 'open' });\n"
        activation = {'prodOpenShadow': "attachShadow({ mode: 'open' })" in open(ext_prod + '/content.js', encoding='utf-8').read()}
    elif mid != 'CTRL':
        built = open(ext_test + '/content.js', encoding='utf-8').read() + open(ext_test + '/background.js', encoding='utf-8').read()
        for i, (f, a, b) in enumerate(edits):
            src = open(os.path.join(wt, f), encoding='utf-8').read()
            activation[f + ':' + str(i)] = ((b in built and b in src) if b.strip() else (a not in built and a not in src))
    open(ld + '/diff.patch', 'w', encoding='utf-8').write(diff)
    meta = {}
    for n in names:
        meta[n] = run_tester(n, wt, ext_test, ext_prod, ld)
    res = {'id': mid, 'end': END, 'diffSha256': hashlib.sha256(diff.encode()).hexdigest(), 'activation': activation,
           'files': sorted(set(e[0] for e in edits)) or (['(Bau) content.js'] if mid == 'MA4' else []), 'tests': {}}
    json.dump(dict(res, tests={n: meta[n] for n in names}), open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    res['tests'] = load_logs(ld, names)
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    shutil.rmtree(ext_test, ignore_errors=True)
    shutil.rmtree(ext_prod, ignore_errors=True)
    res['cleanedUp'] = not os.path.exists(wt) and not os.path.exists(ext_test) and not os.path.exists(ext_prod) and \
        wt not in sh(['git', '-C', REPO, 'worktree', 'list']).stdout
    finish(mid, res)


def finish(mid, res):
    ld = S + '/logs/mut/' + mid
    if mid != 'CTRL':
        cp = S + '/logs/mut/CTRL/result.json'
        evaluate(mid, res, json.load(open(cp, encoding='utf-8')) if os.path.exists(cp) else None)
    json.dump(res, open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    keys = ('id', 'diffSha256', 'activation', 'detected', 'cleanedUp')
    print(json.dumps({k: res.get(k) for k in keys}, ensure_ascii=False))
    for e in res.get('expected', []):
        print('    %-10s %-60s Kontrolle %s · Mutant %s' % (e['tester'], e['assertion'][:60], 'OK' if e['okInControl'] else '–',
                                                           'FAIL' if e['failInMutant'] else '–'))
    for tn, x in res['tests'].items():
        print('    %-10s exit %s %s · OK %d · FAIL %d' % (tn, x['exit'], x['ergebnis'], len(x['oks']), len(x['fails'])))
    sys.stdout.flush()


def reeval():
    out = []
    for mid in ['CTRL'] + ALL_IDS:
        ld = S + '/logs/mut/' + mid
        if not os.path.exists(ld + '/result.json'):
            continue
        res = json.load(open(ld + '/result.json', encoding='utf-8'))
        names = sorted(set(n for k in ALL_IDS for n in PLAN[k][0])) if mid == 'CTRL' else PLAN[mid][0]
        res['tests'] = load_logs(ld, names)
        finish(mid, res)
        out.append({k: res.get(k) for k in ('id', 'diffSha256', 'activation', 'detected', 'cleanedUp', 'expected')})
    json.dump(out, open(S + '/logs/mut/summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    if not END:
        raise SystemExit('P0B_END fehlt (Endstand, gegen den mutiert wird)')
    ids = sys.argv[1:]
    if ids == ['EVAL']:
        reeval()
        raise SystemExit(0)
    if ids == ['ALL']:
        ids = ['CTRL'] + ALL_IDS
    for mid in ids:
        run(mid)
