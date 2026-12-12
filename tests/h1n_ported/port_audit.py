#!/usr/bin/env python3
"""H1-NOGO: nachvollziehbare Portierung unabhängiger Auditprüfer an Vertragsänderungen des NO-GO-Auftrags.

Die Originale bleiben unverändert und werden getrennt ausgeführt. Dieses Skript liest ein Original aus dem exportierten
Auditordner (AUDIT_DIR = …/audit-p0-hardening-h1-cookie-context), prüft dessen SHA-256 gegen SHA256SUMS des Audits,
wendet die unten dokumentierten Ersetzungen mit GENAU der angegebenen Anzahl an (sonst Abbruch) und schreibt die
portierte Fassung nach OUT_DIR (Wegwerfordner, nicht ins Repository). Kein Auditcode liegt im Repository.

  python3 tests/h1n_ported/port_audit.py <AUDIT_DIR> <OUT_DIR> [pruefer …]

Jede Portierung: alte Assertion / neue Assertion / sachliche Begründung (auch in
docs/handoffs/P0-HARDENING-H1-NOGO-FIXES.md). Negativprüfungen werden nie abgeschwächt.
"""
import hashlib, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ports_hops_redirect as P

PORTS = {
    'pruefer/a_bridge_probe.js': {
        'why': ('N-H1-6: Sitzung nur auf booleschen Wunsch anonymous: false. Das Inhaltsskript (chrome/prelude.js) sendet '
                'immer anonymous: !!o.anonymous; das Original sendete in seinen Standardanfragen kein anonymous-Feld und '
                'erwartete trotzdem eine Sitzung (alt: fehlend → Sitzung; neu: fehlend → nie Sitzung, refuse-Zwecke gar '
                'nicht). Die Standardanfrage bekommt anonymous: false wie vom echten Inhaltsskript; ausdrücklich gesetzte '
                'Werte der Einzelfälle (Object.assign danach) bleiben unverändert, alle Negativfälle bleiben.'),
        'subs': [
            ("{ t: 'req', method: 'GET', headers: {}", "{ t: 'req', method: 'GET', headers: {}, anonymous: false", 8),
        ],
    },
    'pruefer/a_hops_e2e.py': {'why': P.HOPS_WHY, 'subs': P.HOPS_SUBS},
    'pruefer/a_auth_redirect_e2e.py': {'why': P.REDIRECT_WHY, 'subs': P.REDIRECT_SUBS},
    'pruefer/a_auth_redirect_ui_e2e.py': {'why': P.REDIRECT_UI_WHY, 'subs': P.REDIRECT_UI_SUBS},
    # Früheres P0-A-Re-Audit (fee02fc): Original aus den Git-Objekten des Repositorys, Prüfsumme fest (gleich dem Eintrag
    # vor-audit-fee02fc/x_bridge_audit.js der SHA256SUMS des P0-B-Audits 82ffe8c).
    'git:fee02fcb4614fe4de1b042eecff3599d76a89d7a:docs/handoffs/audit-p0a-nogo-recheck/x_bridge_audit.js': {
        'sha256': 'bd40cd3b27e94e2028be57b909fe175db8d8fa26b24ce069ceaaea87e8b32106',
        'why': ('N-H1-6: die Typprobe ist ein refuse-Zweck und läuft nur auf booleschen Sitzungswunsch anonymous: false. Das '
                'Produkt baut sie intern so (typeProbeRequest in src/040); das Original schickte sie ohne anonymous-Feld '
                '(alt: fehlend → Typprobe mit Sitzung; neu: fehlend → „Sitzungswunsch unklar“, kein Abruf). Nur die '
                'Hilfsfunktion probe() bekommt anonymous: false; ausdrücklich gesetzte Werte (extra) bleiben, alle '
                'Negativfälle bleiben. N-H1-5: Sitzung nur mit nicht leerer documentId (Chrome setzt sie für jeden Port '
                'eines Inhaltsskripts); der Standardabsender S() des Originals hatte keine (alt: fehlend → Sitzung möglich; '
                'neu: fehlend → keine Sitzung). S() bekommt eine documentId; Einzelfälle überschreiben weiter nur ihre Felder.'),
        'subs': [
            ("const probe = (url, extra) => Object.assign({ t: 'req', purpose: 'media-type-probe', url }, extra || {});",
             "const probe = (url, extra) => Object.assign({ t: 'req', purpose: 'media-type-probe', anonymous: false, url }, extra || {});", 1),
            ("origin: 'https://www.example.com', documentLifecycle: 'active' }, o);",
             "origin: 'https://www.example.com', documentLifecycle: 'active', documentId: 'audit-doc-1' }, o);", 1),
        ],
    },
    'pruefer/z_own_mutations.py': {
        'why': ('Auditmutationen Z3/Z5/Z12: die NO-GO-Korrektur hat die Textstellen umgebaut (netGuard räumt zusätzlich die '
                'Sperrgrenze 82–84 auf; stripUpdate setzt die Regeln über „const want = …“ und prüft sie; der Filter '
                "„e[1] === 'https:'“ kommt jetzt 2× vor – Regel 81 und Sperrregel 83). Dieselbe semantische Schwächung auf "
                'der neuen Stelle: Z3 entfernt NUR das Aufräumen/Prüfen der Regel 81 (82–84 bleiben), Z5 setzt Regel 81 nie '
                '(82–84 bleiben), Z12 bindet nur Regel 81 an das falsche Schema (Regel 83 unverändert). Beschreibungen, '
                'Prüfer und vorab benannte Zusicherungen bleiben unverändert; Erwartungen werden nicht angepasst.'),
        'subs': [
            ('[(BG, "const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN);", "const want = NET_RULES.map((r) => r.id).concat(STRIP);"),',
             '[(BG, "const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN, BOUND_IDS);", "const want = NET_RULES.map((r) => r.id).concat(STRIP, BOUND_IDS);"),', 1),
            ('(BG, "(r.id >= 1000 && r.id <= 900000) || r.id === STRIP_PLAIN) &&", "(r.id >= 1000 && r.id <= 900000)) &&")],',
             '(BG, "(r.id >= 1000 && r.id <= 900000) || r.id === STRIP_PLAIN || BOUND_IDS.includes(r.id)) &&", "(r.id >= 1000 && r.id <= 900000) || BOUND_IDS.includes(r.id)) &&")],', 1),
            ('[(BG, "addRules: [stripRule()].concat(plain.length ? [plainRule(plain)] : []) });", "addRules: [stripRule()] });")],',
             '[(BG, "const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());", "const want = [stripRule()].concat([], boundRules());")],', 1),
            ('[(BG, "filter((e) => e[1] === \'https:\')", "filter((e) => e[1] === \'http:\')")],',
             '[(BG, "const plain = Array.from(credSites).filter((e) => e[1] === \'https:\')", "const plain = Array.from(credSites).filter((e) => e[1] === \'http:\')")],', 1),
        ],
    },
}


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(2)
    audit, out = sys.argv[1], sys.argv[2]
    names = [x if x.startswith(('pruefer/', 'git:')) else 'pruefer/' + x for x in sys.argv[3:]] or list(PORTS)
    sums = {}
    with open(os.path.join(audit, 'SHA256SUMS'), encoding='utf-8') as f:
        for line in f:
            h, _, n = line.strip().partition('  ')
            sums[n] = h
    os.makedirs(out, exist_ok=True)
    for n in names:
        spec = PORTS[n]
        if n.startswith('git:'):
            ref, path = n[4:].split(':', 1)
            raw = subprocess.run(['git', '-C', os.path.dirname(os.path.abspath(__file__)), 'show', ref + ':' + path],
                                 capture_output=True, check=True).stdout
            sums[n] = hashlib.sha256(raw).hexdigest()
            if sums[n] != spec['sha256']:
                print('ABBRUCH ' + n + ': SHA-256 weicht von der festen Prüfsumme ab'); sys.exit(1)
            t = raw.decode('utf-8')
        else:
            src = os.path.join(audit, n)
            if sums.get(n) != sha(src):
                print('ABBRUCH ' + n + ': SHA-256 weicht von SHA256SUMS ab'); sys.exit(1)
            with open(src, encoding='utf-8') as f:
                t = f.read()
        for old, new, count in spec['subs']:
            k = t.count(old)
            if k != count:
                print('ABBRUCH ' + n + ': Ersetzung ' + repr(old[:60]) + ' %d× statt %d×' % (k, count)); sys.exit(1)
            t = t.replace(old, new)
        dst = os.path.join(out, os.path.basename(n))
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(t)
        print('PORTIERT ' + n + ' → ' + dst + ' (Original ' + sums[n][:12] + '…, ' +
              ', '.join('%d× %r' % (c, o[:40]) for o, _, c in spec['subs']) + ')')


if __name__ == '__main__':
    main()
