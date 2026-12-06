"""scan.py <pfad>... – eigene Vertraulichkeitsprüfung der Auditdateien. Gibt nur Kategorie, Datei und Zeile aus, nie den Treffer.
Geprüft: Werte geheimer Umgebungsvariablen (Token, Schlüssel) und Proxy-Host/-Port der Ausführungsumgebung zur Laufzeit,
Rechnername, E-Mail-Adressen, Container-/Heimpfade, Proxy-Laufzeitmeldungen, bekannte Token-Formate, Basic-/Bearer-Werte,
Hostnamen außerhalb der lokalen Testdomänen (.test, localhost, 127.0.0.1) und einer kleinen Ausnahmeliste (Bibliotheks-/Spezifikations-URLs)."""
import os, re, socket, sys
from urllib.parse import urlsplit
secrets = {}
for k, v in os.environ.items():
    if v and len(v) >= 8 and re.search(r'TOKEN|SECRET|KEY|PASSWORD|CREDENTIAL', k) and not re.search(r'PROXY|_ENABLED|_PATH|_FILE|_DIR', k):
        secrets['env:' + k] = v
for k in ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'):
    u = os.environ.get(k)
    if u:
        p = urlsplit(u if '://' in u else 'http://' + u)
        if p.hostname: secrets['proxy-host'] = p.hostname
        if p.port: secrets['proxy-port'] = ':%d' % p.port
        if p.password: secrets['proxy-pass'] = p.password
for k in ('CLOUDSDK_PROXY_ADDRESS',):
    if os.environ.get(k): secrets['proxy-host2'] = os.environ[k]
secrets['hostname'] = socket.gethostname()
# Werte, die als Muster nichts aussagen (Loopback-Proxy, sehr kurze Namen), werden nicht gesucht, aber gemeldet.
skipped = sorted(k for k, v in secrets.items() if v in ('127.0.0.1', 'localhost', '::1') or len(v) < 6)
for k in skipped: del secrets[k]
PAT = [('email', re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')),
       ('container-pfad', re.compile(r'/tmp/[c]laude|/root/\.[c]laude|scratch[p]ad|/home/[u]ser|\.[c]cr\b')),
       ('proxy-meldung', re.compile(r'Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)|agent[-]proxy|HTTPS?_PROXY=|proxy-authorization:\s*[A-Za-z0-9]', re.I)),
       ('token-format', re.compile(r'\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9-]{20,}|AKIA[0-9A-Z]{16}|ya29\.[A-Za-z0-9_-]{20,}|xox[abp]-[A-Za-z0-9-]{10,})')),
       ('auth-wert', re.compile(r'(Basic|Bearer)\s+[A-Za-z0-9+/=._-]{12,}'))]
HOST = re.compile(r'\b(?:https?|wss?)://(?:[^/@\s"\x27]*@)?([A-Za-z0-9.-]+)')
# reservierte Namen (RFC 2606/6761), Loopback, private Adressen; dazu Fixture-Zeichenketten aus Repository-/eigenen Prüfern,
# die nie abgerufen werden (Public-Suffix-Fall github.io im Nachbau ohne Netz, „a“/„e.x“ als ungültige Kennungen, gekürzte Ausgaben „cdn1.ex…“/„www.a…“, maskierter Regelausdruck „127\\.0…“)
OK_HOST = re.compile(r'(\.test|\.example|\.invalid|\.localhost|^localhost|^example\.(com|net|org)|^127\.\d+\.\d+\.\d+|^0\.0\.0\.0|^10\.\d+\.\d+\.\d+|^192\.168\.\d+\.\d+)$'
                     r'|^(alice\.github\.io|bob\.github\.io|a|e\.x|cdn1\.ex|www\.a|127)$')
ALLOW_AUTH = ('Basic YXVkaXQ6YXVkaXQ=',)   # lokaler Prüfwert audit:audit
ALLOW_EMAIL = re.compile(r'^noreply@anthropic\.com$')
hits = 0; files = 0
for root in sys.argv[1:]:
    for dp, _, fs in os.walk(root) if os.path.isdir(root) else [(os.path.dirname(root), None, [os.path.basename(root)])]:
        for f in fs:
            p = os.path.join(dp, f); files += 1
            try: t = open(p, encoding='utf-8', errors='replace').read()
            except Exception as e: print('NICHT LESBAR', p, e); hits += 1; continue
            for n, line in enumerate(t.split('\n'), 1):
                for cat, v in secrets.items():
                    if v in line: print('TREFFER', cat, p, n); hits += 1
                for cat, rx in PAT:
                    for m in rx.finditer(line):
                        if cat == 'email' and ALLOW_EMAIL.match(m.group(0)): continue
                        if cat == 'email' and re.search(r'@\.?[A-Za-z0-9.-]+\.(test|example)$', m.group(0)): continue   # Cookie-Name@Testdomäne, Prüf-URL mit Benutzerteil
                        if cat == 'auth-wert' and m.group(0) in ALLOW_AUTH: continue
                        print('TREFFER', cat, p, n); hits += 1
                for m in HOST.finditer(line):
                    if not OK_HOST.search(m.group(1)): print('HOST', m.group(1), p, n); hits += 1
print('SCAN: %d Dateien, %d Treffer, %d Geheimnis-/Umgebungswerte geprüft, nicht aussagekräftig übersprungen: %s' % (files, hits, len(secrets), ', '.join(skipped) or '–'))
sys.exit(1 if hits else 0)
