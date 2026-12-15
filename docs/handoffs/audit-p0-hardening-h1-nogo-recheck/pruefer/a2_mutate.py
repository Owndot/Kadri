"""Eigene Re-Audit-Mutationen (A2-M1…M6, Z4-Original). Je Mutation: Wegwerf-Worktree von 8108afd, Textersetzung mit genauer
Anzahl, Aktivierungsnachweis in Quelle UND gebautem Artefakt (dist/test bzw. dist/chrome), Diff-SHA-256, Bau, Prüfer mit vorab
benannter Zusicherung, Aufräumnachweis. Erkannt = Zusicherung in CTRL (unmutiert, gleicher Commit, gleicher Prüfer) OK und im
Mutanten FAIL. INVALID/Abbruch/Zeitgrenze zählt nie.
  python3 a2_mutate.py <ID|CTRL> → schreibt logs/mut/<ID>/…"""
import hashlib, json, os, re, shutil, subprocess, sys
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO, END = A + '/kadri-fresh', '8108afd866edf2d180d373acc0c4a64568a9bc70'
BG = 'chrome/background.js'
MUT = {
  'A2-M1': ('Sperrregel 82 (andere Site) fehlt', [(BG, "  const r = [{ id: BOUND, priority: 9, action: BLOCK, condition: Object.assign({ excludedRequestDomains: sites }, OWN()) }];", "  const r = [];", 1)],
            'g1', ['Kontrolle: fremde Site: andere PSL-Site → 0 Anfragen beim Ziel']),
  'A2-M2': ('Sperrregeln 83/84 (anderes Schema derselben Site) fehlen', [(BG, "  if (https.length) r.push(", "  if (false) r.push(", 1), (BG, "  if (http.length) r.push(", "  if (false) r.push(", 1)],
            'g2', ['G2 https→http gleiche Site: Schritt mit anderem Schema 0 Anfragen', 'G2 http-Dokument → https derselben Site: 0 Anfragen']),
  'A2-M3': ('vorzeitiger Reset: Grundstellung parallel zum laufenden fetch (Kopfphase nicht abgewartet)',
            [(BG, "      const res = await fetch(m.url, {", "      const resP = fetch(m.url, {", 1),
             (BG, "      clearTimeout(phaseTimer); // body lifetime", "      await resetHeaders(); const res = await resP;\n      clearTimeout(phaseTimer); // body lifetime", 1)],
            'g4', ['G4 verzögerte Weiterleitung zu B: 0 Anfragen bei B, nur Produktfehler']),
  'Z4': ('Audit-Z4 (Original-Schwächung): fetch ohne AbortSignal', [(BG, "credentials: session ? 'include' : 'omit', signal: ac.signal, redirect: probe", "credentials: session ? 'include' : 'omit', redirect: probe", 1)],
            'g5', ['G5 Abbruch (kadriTestAbort → GM abort) nach Versand: erlaubter Folgeschritt derselben Site wird NICHT mehr gesendet',
                   'G5 Porttrennung durch Schließen des Tabs nach Versand: erlaubter Folgeschritt derselben Site wird NICHT mehr gesendet']),
  'A2-M5': ('Regelinstallation nicht abgewartet und nicht bestätigt (fire-and-forget)',
            [(BG, "  await dnr.updateSessionRules({ removeRuleIds: [STRIP, STRIP_PLAIN].concat(BOUND_IDS), addRules: want });\n  const have = await dnr.getSessionRules();",
                  "  dnr.updateSessionRules({ removeRuleIds: [STRIP, STRIP_PLAIN].concat(BOUND_IDS), addRules: want });\n  const have = want;", 1)],
            'g4', ['G4 verzögerte Weiterleitung zu B: 0 Anfragen bei B, nur Produktfehler', 'G4 während der Wartezeit standen 82/83']),
  'A2-M6': ('Sitzung ohne Bindung an das Dokumentschema: credSites erhält immer https: (http-Dokument → https derselben Site offen)',
            [(BG, "credSites.set(m.site, new URL(from).protocol);", "credSites.set(m.site, 'https:');", 1)],
            'g2', ['G2 http-Dokument → https derselben Site: 0 Anfragen']),
  'A2-M8': ('Entwicklermutante H1-S1 im Echtbrowser: sessionAllowed ohne Site-Gleichheit der Startadresse (direkte Anfrage an eingebettete öffentliche Endung)',
            [(BG, "  return !!site && site === baseDomain(u.hostname);", "  return !!site;", 1)],
            'g11', ['direkt Mandant unter s3.amazonaws.com [subtitle]: keine Zielanmeldung beim fremden Ziel (weder Authorization noch Cookies)',
                    'direkt Mandant unter s3.amazonaws.com [player-resolve]: keine Zielanmeldung beim fremden Ziel (weder Authorization noch Cookies)',
                    'direkt Kontrolle fremde Site kadri-b.test [subtitle]: keine Zielanmeldung beim fremden Ziel (weder Authorization noch Cookies)']),
}
DET = {'g11': ('g11_direct_psl_e2e.py', ''), 'g1': ('g1_psl_e2e.py', ''), 'g2': ('g2_5_e2e.py', 'g2'), 'g4': ('g2_5_e2e.py', 'g4'), 'g5': ('g2_5_e2e.py', 'g5')}
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, **k)
def treehash(d):
    h = hashlib.sha256()
    for root, _, fs in sorted(os.walk(d)):
        for f in sorted(fs):
            p = os.path.join(root, f); h.update((os.path.relpath(p, d) + '\0').encode()); h.update(open(p, 'rb').read())
    return h.hexdigest()
def run_det(wt, det, out):
    script, only = DET[det]
    env = dict(os.environ, A2_EXT=wt + '/dist/test', A2_CERTS=A + '/certs', A2_CLIP=A + '/wt-end/tests/web/clip.mp4', A2_ONLY=only, A2_FH=out + '.fh')
    r = subprocess.run([A + '/tools/run_ns.sh', A + '/venv/bin/python -u ' + A + '/tools/' + script], env=env, capture_output=True, text=True, timeout=1500)
    lines = [l for l in r.stdout.splitlines() if re.match(r'^(OK|FAIL|INVALID|INFO|SUMMARY) ', l)]
    open(out, 'w').write('\n'.join(lines) + '\nEXIT %d\n' % r.returncode)
    open(out + '.stderr', 'w').write(r.stderr[-20000:] + r.stdout[-3000:])
    return lines
def status(lines, name):
    s = [l.split(' ', 1)[0] for l in lines if l.split(' :: ')[0].split(' ', 1)[-1] == name]
    return s[0] if s else 'FEHLT'
def main(mid):
    o = A + '/logs/mut/' + mid; os.makedirs(o, exist_ok=True)
    wt = A + '/mutwt-' + mid.lower()
    shutil.rmtree(wt, ignore_errors=True); sh('git', '-C', REPO, 'worktree', 'prune')
    r = sh('git', '-C', REPO, 'worktree', 'add', '--detach', wt, END); assert r.returncode == 0, r.stderr
    rep = {'id': mid, 'commit': END}
    if mid != 'CTRL':
        desc, subs, det, names = MUT[mid]; rep.update(desc=desc, detector=det, vorab_benannt=names)
        act = []
        for f, old, new, n in subs:
            p = os.path.join(wt, f); t = open(p).read(); k = t.count(old)
            if k != n: rep['abbruch'] = 'Textstelle %d× statt %d× in %s' % (k, n, f); json.dump(rep, open(o + '/result.json', 'w'), indent=1, ensure_ascii=False); shutil.rmtree(wt); sh('git', '-C', REPO, 'worktree', 'prune'); return rep
            open(p, 'w').write(t.replace(old, new)); act.append([f, k])
        d = sh('git', '-C', wt, 'diff').stdout; open(o + '/diff.patch', 'w').write(d)
        rep['diff_sha256'] = hashlib.sha256(d.encode()).hexdigest(); rep['aktivierung_quelle'] = act
    b = sh('node', 'tools/build.js', '--test', '--test-firefox', cwd=wt); rep['bau_exit'] = b.returncode
    open(o + '/build.txt', 'w').write(b.stdout + b.stderr)
    rep['dist_test'] = treehash(wt + '/dist/test'); rep['dist_chrome'] = treehash(wt + '/dist/chrome')
    if mid != 'CTRL':
        built = open(wt + '/dist/test/background.js').read()
        rep['aktivierung_artefakt'] = [[f, new in built] for f, old, new, n in MUT[mid][1]]
        res = {}
        lines = run_det(wt, MUT[mid][2], o + '/detektor.txt')
        ctrl = A + '/logs/mut/CTRL/%s.txt' % MUT[mid][2]
        cl = open(ctrl).read().splitlines() if os.path.exists(ctrl) else []
        for nme in MUT[mid][3]: res[nme] = {'CTRL': status(cl, nme), 'Mutant': status(lines, nme)}
        rep['zusicherungen'] = res
        rep['ergebnis'] = 'erkannt' if any(v['CTRL'] == 'OK' and v['Mutant'] == 'FAIL' for v in res.values()) else 'nicht erkannt'
    else:
        for det in ('g1', 'g2', 'g4', 'g5'): run_det(wt, det, o + '/%s.txt' % det)
    shutil.rmtree(wt); sh('git', '-C', REPO, 'worktree', 'prune')
    rep['aufgeraeumt'] = not os.path.exists(wt) and wt not in sh('git', '-C', REPO, 'worktree', 'list').stdout
    json.dump(rep, open(o + '/result.json', 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(rep, ensure_ascii=False)); return rep
if __name__ == '__main__':
    for m in sys.argv[1:]: main(m)
