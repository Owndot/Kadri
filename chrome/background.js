// Kadri – Hintergrund der Erweiterung.
// Ersetzt, was im Userscript der Manager (Violentmonkey) erledigt hat:
//  1. Anfragen an andere Server (GM_xmlhttpRequest) – ohne die Sperre der Seite (CORS): Untertitel, Weiterleitungen,
//     Laden über den Browser. (Die Helfer-App erreicht Kadri nur über den sicheren Kanal, channel/channel-service.js.)
//  2. Den Menüeintrag „Diagnose anzeigen“ (Tipp auf das Kadri-Symbol bei den Erweiterungen).
//  3. hls.js und Kadri in eingebetteten Fenstern erst bei Bedarf nachladen.
'use strict';
importScripts('psl.js');   // pslBase(), pslBoundary(): Public Suffix List (welche Adressen zur selben Seite gehören)
const api = globalThis.browser || globalThis.chrome;
// Welche Anfragen Kadris Sitzungsregeln (DNR) betreffen: nur Kadris eigene. „Kein Tab“ (tabIds -1) allein genügt nicht –
// auch die Service Worker fremder Webseiten haben keinen Tab; ohne die Herkunft (Initiator = diese Erweiterung) sperrte
// Kadri deren Anfragen ins eigene Netz und entfernte ihre Cookies. Anfragen der Erweiterung (Hintergrund, Popup,
// Optionen) tragen ihre Kennung als Initiator, auch nach Weiterleitungen; Anfragen aus Tabs betreffen die Regeln nie.
const OWN = () => ({ tabIds: [-1], initiatorDomains: [api.runtime.id] });

// Only the redirect/header phase owns global DNR exceptions. Bodies remain parallel.
// No other fetch may start until exception removal has completed.
const HEADER_TIMEOUT_MS = 15000, QUEUE_TIMEOUT_MS = 60000;
function createHeaderGate(limit = 128) {
  let busy = false;
  const queue = [];
  const pump = () => {
    if (busy || !queue.length) return;
    // FIFO within each class; an aged normal request cannot starve.
    const urgent = queue.findIndex((q) => q.priority);
    const index = urgent >= 0 && Date.now() - queue[0].queuedAt < 5000 ? urgent : 0;
    const item = queue.splice(index, 1)[0];
    item.signal.removeEventListener('abort', item.cancel);
    if (item.signal.aborted) { item.reject(new Error('abgebrochen')); pump(); return; }
    busy = true;
    let released = false;
    item.resolve((safe = true) => {
      if (released) return;
      released = true; busy = false;
      // Ownership may pass, permission may not: the next owner must restore
      // and verify the baseline in netGuard before it can issue any fetch.
      if (!safe) netReady = null;
      pump();
    });
  };
  return {
    acquire(signal, priority = false) {
      if (signal.aborted) return Promise.reject(new Error('abgebrochen'));
      if (queue.length >= limit) return Promise.reject(new Error('zu viele offene Anfragen'));
      return new Promise((resolve, reject) => {
        const item = { signal, resolve, reject, priority, queuedAt: Date.now(), cancel: null };
        item.cancel = () => {
          const i = queue.indexOf(item);
          if (i >= 0) queue.splice(i, 1);
          signal.removeEventListener('abort', item.cancel);
          reject(new Error('abgebrochen'));
        };
        signal.addEventListener('abort', item.cancel, { once: true });
        queue.push(item); pump();
      });
    },
  };
}
const headerGate = createHeaderGate();


// ---------- Referer setzen (fetch darf das nicht – dafür eine kurze Regel, nur für genau diese Anfrage) ----------
let nextRule = 1000;
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  // Strict origin comparison includes scheme and effective port. Never alter the media URL.
  function mediaReferrer(url, page, automaticRedirects = false) {
    try {
      const source = new URL(page), target = new URL(url);
      if (!/^https?:$/.test(source.protocol) || !/^https?:$/.test(target.protocol) ||
          source.protocol === 'https:' && target.protocol === 'http:') return '';
      source.username = ''; source.password = ''; source.hash = '';
      // GM transports cannot portably recompute custom headers at every redirect.
      // HTTPS sources therefore send none; HTTP sources send at most their origin.
      if (automaticRedirects) return source.protocol === 'https:' ? '' : source.origin + '/';
      return source.origin === target.origin ? source.href : source.origin + '/';
    } catch (e) { return ''; }
  }
async function refererRule(url, ref) {
  ref = mediaReferrer(url, ref);
  const dnr = api.declarativeNetRequest;
  if (!dnr || !dnr.updateSessionRules || !ref) return 0;
  const id = nextRule++;
  if (nextRule > 900000) nextRule = 1000;
  try {
    await dnr.updateSessionRules({
      removeRuleIds: [id],
      addRules: [{
        id, priority: 1,
        action: { type: 'modifyHeaders', requestHeaders: [{ header: 'referer', operation: 'set', value: ref }] },
        condition: Object.assign({ regexFilter: '^' + esc(url) + '$' }, OWN()),
      }],
    });
    return id;
  } catch (e) { return 0; }
}

// ---------- Schutz: welche Anfragen Kadri überhaupt stellt ----------
// Die Adressen kommen oft aus den Daten der Webseite. Eine böse Seite soll Kadri damit nichts tun lassen, was sie selbst
// nicht dürfte:
//  - nur http(s); keine Adressen im eigenen Netz (Router, NAS …) – auch nicht 127.0.0.1 (die Helfer-App spricht nur
//    den sicheren Kanal, nie über diesen Weg)
//  - nur GET/HEAD
//  - Anmeldung (Cookies) nur an die Seite selbst (gleiche Domain wie das Fenster, aus dem die Anfrage kommt) –
//    Video-Server, Untertitel-Server usw. bekommen sie nicht
// Welche Adressen gehören zur selben Seite? Nach der offiziellen Public Suffix List (vendor/psl.js): www.bbc.co.uk und
// cdn.bbc.co.uk ja – angreifer.github.io und opfer.github.io, alice.eu.org und bob.eu.org nicht. IP-Adressen nur sich selbst.
// H1-Mandantengrenzen: psl.js enthält zusätzlich Kadris ausdrückliche Hosting-Endungen (src/070 SHARED_SUFFIX, z. B.
// wordpress.com, glitch.me); es gilt die strengere Trennung. Dieselbe Entscheidung nutzen Freigabe, Sperrregeln 82/85
// (pslBoundary), Endadressprüfung (inSessionBoundary) und die Aufrufer im Inhaltsskript.
const baseDomain = (host) => pslBase(host);
// H1 A2-1: Gehört host zur Sitzungsgrenze der Site – genau so, wie die Sperrregeln 82/85 (Domain-Suffix) sie ziehen?
// Erfüllt nur, wenn pslBase(host) = site UND host in keinem fremden Teilbaum unter der Site liegt (pslBoundary). Für
// Sites ohne ausdrückbare Grenze (öffentliche Endung selbst, *.site) nie erfüllt – dort gibt es keine Sitzung.
function inSessionBoundary(site, host) {
  const h = String(host || '').toLowerCase().replace(/\.$/, '');
  const b = site ? pslBoundary(site) : null;
  if (!b || !h || baseDomain(h) !== site) return false;
  return !b.nested.some((d) => h === d || h.endsWith('.' + d));
}
function privateHost(h) {
  h = String(h || '').toLowerCase().replace(/^\[|\]$/g, '');
  if (h === 'localhost' || h.endsWith('.localhost') || h.endsWith('.local') || h.endsWith('.internal') || h.endsWith('.lan') || h === '0.0.0.0') return true;
  if (h === '::1' || h === '::' || /^::ffff:/.test(h) || /^f[cd][0-9a-f]{2}:/.test(h) || /^fe80:/.test(h)) return true;   // (::ffff: = IPv4 in IPv6 verpackt)
  const m = /^(\d+)\.(\d+)\.(\d+)\.(\d+)$/.exec(h);
  if (!m) return false;
  const a = +m[1], b = +m[2];
  return a === 10 || a === 127 || a === 0 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127);
}
// ---------- Schutz auf Netzwerk-Ebene: Kadris eigene Anfragen kommen nie ins eigene Netz ----------
// Die Prüfung oben sieht nur die erste Adresse. Leitet ein Server weiter (öffentliche Adresse → Router), hätte die
// Anfrage das Ziel schon erreicht, bevor Kadri es merkt. Darum eine Regel des Browsers: Kadris eigene Anfragen (OWN:
// ohne Tab UND von dieser Erweiterung) dürfen keine Adresse im eigenen Netz erreichen – auch nicht nach einer
// Weiterleitung (der Initiator bleibt über alle Schritte derselbe). Anfragen von Webseiten, auch die ihrer Service
// Worker, bleiben unberührt.
// Ausnahmen: der sichere Kanal zur Helfer-App (Regel 40: nur POST an seine vier Pfade auf 127.0.0.1:47899; der alte
// Port 47811 bleibt gesperrt), und für die Dauer einer Anfrage GENAU deren Adresse, wenn die Seite selbst im eigenen Netz liegt (Medienserver zu Hause). Eine Freigabe für
// den ganzen Server oder Port gälte auch für gleichzeitige fremde Anfragen, die eine böse Seite dorthin umleitet –
// Chrome kann eine Regel nicht an eine einzelne Anfrage binden. Darum nur die genaue Adresse: Leitet der Medienserver
// selbst weiter, wird das (als unerwartet) gesperrt.
// (Chrome erlaubt pro Regel nur einfache Muster – darum je Adressbereich eine Regel)
const UI = '^https?://(?:[^/@]+@)?';
const O = '[0-9]{1,3}', E = '(?:[:/?#]|$)';
const PRIVATE_RES = ['127\\.' + O + '\\.' + O + '\\.' + O + E, '10\\.' + O + '\\.' + O + '\\.' + O + E, '192\\.168\\.' + O + '\\.' + O + E,
  '172\\.(?:1[6-9]|2[0-9]|3[01])\\.' + O + '\\.' + O + E, '169\\.254\\.' + O + '\\.' + O + E, '0\\.' + O + '\\.' + O + '\\.' + O + E,
  '100\\.(?:6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\\.' + O + '\\.' + O + E, '\\[(?:::1|::|::ffff:[^\\]]*|f[cd][0-9a-f]{2}:[^\\]]*|fe80:[^\\]]*)\\]' + E];
const CHANNEL_RULE = { id: 40, priority: 10, action: { type: 'allow' },
  condition: Object.assign({ regexFilter: '^http://127\\.0\\.0\\.1:47899/p1/(?:pair/m[02]|ch/(?:hs|rec))$', requestMethods: ['post'] }, OWN()) };
const NET_RULES = [CHANNEL_RULE]
  .concat(PRIVATE_RES.map((re, i) => ({ id: 51 + i, priority: 5, action: { type: 'block' }, condition: Object.assign({ regexFilter: UI + re }, OWN()) })))
  .concat([{ id: 70, priority: 5, action: { type: 'block' }, condition: Object.assign({ requestDomains: ['localhost', 'local', 'internal', 'lan'] }, OWN()) }]);
// Anmeldung nie an eine fremde Seite weiterreichen: Cookies und Authorization nehmen Kadris Anfragen nur zu Seiten mit,
// für die gerade eine angemeldete Anfrage läuft (deren Seite = die Seite des Fensters). Leitet ein Server dorthin weiter,
// wo man nicht angemeldet sein soll, entfernt der Browser die Header VOR dem Absenden dieses Schritts (Regel 80).
// Nur für Kadris eigene Anfragen (OWN) – Cookies der Service Worker fremder Webseiten bleiben unberührt.
const STRIP = 80, STRIP_PLAIN = 81, credSites = new Map();   // Seite → Schema des Dokuments ('https:'/'http:') der laufenden angemeldeten Anfrage
const STRIP_ACTION = { type: 'modifyHeaders', requestHeaders: ['cookie', 'authorization', 'proxy-authorization'].map((header) => ({ header, operation: 'remove' })) };
const stripRule = () => {
  const cond = OWN(), ex = Array.from(credSites.keys());
  if (ex.length) cond.excludedRequestDomains = ex;
  return { id: STRIP, priority: 30, condition: cond, action: STRIP_ACTION };
};
// H1: Läuft die angemeldete Anfrage eines https-Dokuments, verliert jeder Schritt über unverschlüsseltes http zu dieser
// Site die Anmeldung (die Seite selbst lädt unter https nichts über http – gemischte Inhalte). Nur während der Kopfphase.
const plainRule = (sites) => ({ id: STRIP_PLAIN, priority: 31, condition: Object.assign({ regexFilter: '^http://', requestDomains: sites }, OWN()), action: STRIP_ACTION });
// H1-NOGO N-H1-1: Kopfzeilen zu entfernen genügt nicht – Chrome hängt eine gemerkte HTTP-Anmeldung (Basic/Digest) erst
// NACH den DNR-Kopfzeilenregeln an. Darum endet eine angemeldete Anfrage an jedem Schritt, der die bei der Freigabe
// festgelegte Site oder das Schema verlässt, VOR dem Absenden: Sperrregeln nur für Kadris eigene Anfragen (OWN), nur
// während der Kopfphase dieser einen Anfrage (headerGate), Priorität 9 – unter dem genauen Helfer-Kanal (Regel 40,
// nur POST an seine vier Pfade; Brückenanfragen sind GET/HEAD) und der genauen Freigabe eines Hosts im eigenen Netz
// (Priorität 20, nur die Startadresse). Leitet ein Server um, scheitert fetch; der Aufrufer erfährt weder Kopfzeilen,
// Inhalt, Adresse noch Erfolg dieses Schritts, und es gibt keinen anonymen zweiten Versuch.
// H1 A2-1: Regel 82 nimmt die Site per Domain-Suffix aus – damit auch fremde Sites UNTER ihr (evil.s3.amazonaws.com unter
// amazonaws.com, x.global.ssl.fastly.net unter fastly.net). Regel 85 sperrt genau diese Teilbäume (pslBoundary: aus
// derselben gebündelten PSL wie pslBase, also dieselbe Site-Definition wie bei der Freigabe). Sites, deren Grenze sich so
// nicht ausdrücken lässt, bekommen gar keine Sitzung (sessionAllowed); steht trotzdem eine in credSites, wird keine Regel
// gesetzt, sondern abgebrochen (fail closed).
const BOUND = 82, BOUND_HTTP = 83, BOUND_HTTPS = 84, BOUND_NESTED = 85, BOUND_IDS = [BOUND, BOUND_HTTP, BOUND_HTTPS, BOUND_NESTED];
const BLOCK = { type: 'block' };
const boundRules = () => {
  const all = Array.from(credSites), sites = all.map((e) => e[0]);
  if (!sites.length) return [];
  const https = all.filter((e) => e[1] === 'https:').map((e) => e[0]), http = all.filter((e) => e[1] !== 'https:').map((e) => e[0]);
  const r = [{ id: BOUND, priority: 9, action: BLOCK, condition: Object.assign({ excludedRequestDomains: sites }, OWN()) }];
  const nested = new Set();
  for (const site of sites) {
    const b = pslBoundary(site);
    if (!b) throw new Error('Sitzungsgrenze nicht ausdrückbar');
    b.nested.forEach((d) => nested.add(d));
  }
  if (nested.size) r.push({ id: BOUND_NESTED, priority: 9, action: BLOCK, condition: Object.assign({ requestDomains: Array.from(nested).sort() }, OWN()) });
  if (https.length) r.push({ id: BOUND_HTTP, priority: 9, action: BLOCK, condition: Object.assign({ regexFilter: '^http://', requestDomains: https }, OWN()) });
  if (http.length) r.push({ id: BOUND_HTTPS, priority: 9, action: BLOCK, condition: Object.assign({ regexFilter: '^https://', requestDomains: http }, OWN()) });
  return r;
};
const canonical = (v) => JSON.stringify(v, function(k, x) {
  return x && typeof x === 'object' && !Array.isArray(x)
    ? Object.keys(x).sort().reduce((o, key) => { o[key] = x[key]; return o; }, {}) : x;
});
let stripChain = Promise.resolve();
// Setzt Regel 80/81 und die Sperrgrenze 82–84 für den aktuellen Stand von credSites in EINEM Schritt und prüft danach,
// dass genau diese Regeln stehen (sonst Fehler → kein Abruf, Grundstellung wird neu hergestellt).
const stripUpdate = () => (stripChain = stripChain.catch(() => {}).then(async () => {
  const dnr = api.declarativeNetRequest;
  const plain = Array.from(credSites).filter((e) => e[1] === 'https:').map((e) => e[0]);
  const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());
  await dnr.updateSessionRules({ removeRuleIds: [STRIP, STRIP_PLAIN].concat(BOUND_IDS), addRules: want });
  const have = await dnr.getSessionRules();
  const ids = want.map((r) => r.id);
  const good = want.every((r) => have.some((h) => canonical(h) === canonical(r))) &&
    !have.some((h) => (h.id === STRIP_PLAIN || BOUND_IDS.includes(h.id)) && !ids.includes(h.id));
  if (!good) throw new Error('Schutzregeln nicht bestätigt');
}));
// Schutzregeln setzen und prüfen, ob sie wirklich stehen. Klappt das nicht, gehen KEINE Anfragen hinaus (auch nicht
// der Kanal zur Helfer-App) – lieber kein Untertitel als ein ungeschützter Zugriff.
let netReady = null;
function netGuard() {
  const dnr = api.declarativeNetRequest;
  if (!dnr || !dnr.updateSessionRules || !dnr.getSessionRules) return Promise.resolve(false);
  if (!netReady) {
    credSites.clear();
    const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN, BOUND_IDS);
    // Session rules survive service-worker restarts; remove orphaned temporary grants first.
    netReady = dnr.getSessionRules()
      .then((old) => dnr.updateSessionRules({
        removeRuleIds: Array.from(new Set(want.concat(old.filter((r) => r.id >= 1000 && r.id <= 900000).map((r) => r.id)))),
        addRules: NET_RULES.concat(stripRule()),
      }))
      .then(() => dnr.getSessionRules())
      .then((have) => {
        return !have.some((r) => (r.id >= 1000 && r.id <= 900000) || r.id === STRIP_PLAIN || BOUND_IDS.includes(r.id)) &&
          NET_RULES.concat(stripRule()).every((r) => have.some((h) => canonical(h) === canonical(r)));
      })
      .catch(() => false)
      .then((ok) => { if (!ok) netReady = null; return ok; });   // nächstes Mal neu versuchen
  }
  return netReady;
}
netGuard();
const noHash = (u) => String(u).split('#')[0];
// Seite liegt selbst im eigenen Netz (Medienserver zu Hause): GENAU diese Adresse für die Dauer der Anfrage erlauben
async function allowExact(u) {
  const dnr = api.declarativeNetRequest;
  const id = nextRule++;
  if (nextRule > 900000) nextRule = 1000;
  try {
    await dnr.updateSessionRules({ removeRuleIds: [id], addRules: [{ id, priority: 20, action: { type: 'allow' },
      condition: Object.assign({ regexFilter: '^' + esc(noHash(u)) + '$' }, OWN()) }] });
    return id;
  } catch (e) { return 0; }
}
// → Grund (Text), wenn die Anfrage nicht erlaubt ist; sonst ''. Setzt m.site (Site des Dokuments, PSL).
// H1-Vertragsabschluss: guard deutet den Wunsch des Aufrufers NICHT mehr um (früher m.anonymous = true bei fremder Site –
// daraus wurde ein stiller Wechsel zu anonym). Ob das Ziel zur Site gehört, entscheidet sessionContractRefusal.
function guard(m, fromUrl) {
  let u;
  try { u = new URL(m.url); } catch (e) { return 'ungültige Adresse'; }
  if (u.protocol !== 'https:' && u.protocol !== 'http:') return 'nur http(s)';
  let site = '';
  try { site = new URL(fromUrl).hostname; } catch (e) {}
  // (eigenes Netz nur, wenn die Seite selbst dort liegt – z. B. ein Medienserver zu Hause)
  if (privateHost(u.hostname) && u.hostname !== site) return 'Adresse im eigenen Netz';
  const meth = String(m.method || 'GET').toUpperCase();
  if (meth !== 'GET' && meth !== 'HEAD') return 'nur GET';
  m.site = site ? baseDomain(site) : '';
  return '';
}

const fromB64 = (s) => { const bin = atob(s); const u8 = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i); return u8; };
// Binärdaten als Base64 in Stücken (Nachrichten zwischen Hintergrund und Seite können in Chrome nur Text/JSON)
function b64(u8) {
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  return btoa(s);
}

// ---------- Angemeldete Typprobe (Zweck media-type-probe, src/040 mediaAuthProbe) ----------
// Eng begrenzter Zweck derselben Brücke, mit denselben Schutzregeln (guard, netGuard, headerGate, credSites/Regel 80):
//  - fester Vertrag: genau ein GET mit Range 0-4095, ohne Körper, ohne Referer, cache no-store, Zeitgrenze 10 s;
//    Methode, Köpfe, Daten, anonymous, site, responseType und timeout des Absenders werden verworfen
//  - nur aus einem Tab dieser Erweiterung (Absender vom Browser gesetzt), nur gleiches Schema und dieselbe Site wie das
//    Dokument des Absenders (PSL: m.site aus guard); sonst KEINE Anfrage (auch keine anonyme)
//  - keine Weiterleitung (redirect: 'error'): kein Folgeschritt erreicht eine andere Site, ein anderes Schema oder Port
//  - höchstens 4096 Bytes werden gelesen, danach Leser und Abruf abgebrochen (bei ignorierter Range kann der Server
//    trotzdem mehr gesendet haben); kein Vollpuffer
//  - Antwort an das Inhaltsskript nur { t: 'type', type: 'file' | 'hls' | 'dash' | 'unknown' } – keine Köpfe, Bytes,
//    Adressen oder Cookies
const TYPE_PROBE_BYTES = 4096, TYPE_PROBE_TIMEOUT_MS = 10000;
// Höchstens ein angemeldeter Versuch je Adresse (ohne Fragment) in 10 Minuten (Ausnahme H2: Wiederöffnen nach bestätigter
// Datei, siehe unten) – auch nach 401/403, Fehler, Abbruch oder
// Zeitüberschreitung, über Neuladen, Tabs und Neustarts des Service Workers hinweg (NO-GO B-4): Die Sperre liegt im
// Sitzungsspeicher des Browsers (chrome.storage.session, nur vertrauenswürdige Kontexte der Erweiterung, bestehende
// Berechtigung „storage“). Er endet mit der Browsersitzung; ein Browserneustart beginnt also leer.
// Gespeichert wird je Versuch nur ein zweckgebundener SHA-256-Schlüssel der Adresse (keine Adresse, keine Query, kein
// Cookie, kein Antwortinhalt) mit Zeitpunkt, gesalzenem Site-Kürzel und höchstens einem einschränkenden Ergebnis (hls/dash)
// – nie 'file' als Ergebnis (B-1); das Merkmal ok steuert nur die Sperrdauer.
// Die Reservierung erfolgt serialisiert VOR dem Abruf. Ist die Tabelle mit 256 gültigen Einträgen voll, gibt es keinen
// neuen Versuch (kein Verdrängen aktiver Sperren). Jeder Speicher- oder Hashfehler: kein Abruf (die Sperre öffnet nie).
// H2 P3-3: Schlüssel mit einem zufälligen Salz je Browsersitzung (im selben Sitzungsspeicher; ohne Salz keine Zuordnung
// gespeicherter Schlüssel zu bekannten Adressen) über die kanonische Adresse (ohne Fragment, ohne leeres „?“). Je Site
// höchstens 32 der 256 Plätze. Beschädigte Einträge oder Tabellen, fehlendes Salz bei vorhandenen Einträgen: kein Abruf.
// Einträge aus der Zukunft (Uhr zurückgestellt) gelten als frisch gesperrt (ab jetzt volle Sperrzeit), nie als abgelaufen.
// Wiederöffnen: War der letzte Versuch eine Datei (internes Merkmal ok – nie an den Aufrufer, nie als Freigabe), darf
// frühestens 30 s danach ein neuer Versuch erfolgen (wieder ein echter Tipp, wieder ein Abruf, wieder nur dieser Vorgang).
// Nach Fehler, Abbruch, unbekanntem oder einschränkendem Ergebnis bleibt die Sperre von 10 Minuten.
// H2-Korrektur (Speicherformat, vor jeder Nutzung vollständig geprüft – typeProbeTable):
//   kadriTypeProbeSalt     genau 32 Kleinbuchstaben-Hex (Pflicht, sobald ein Eintrag besteht)
//   kadriTypeProbeThrottle Objekt (kein Array) aus höchstens 256 Einträgen „40 Hex → Eintrag“, je Site-Kürzel höchstens 32
//   Eintrag                genau die Felder at (ganze Zahl ≥ 0, ms), s (genau 16 Hex), optional t ('hls'|'dash') ODER
//                          ok (1) – nie beide (widersprüchlich: einschränkender Typ und bestätigte Datei)
// Jede Abweichung (Formatfehler oder Widerspruch, der Freigabe, Platzzahl oder Sperrdauer beeinflusst) heißt: Zustand
// beschädigt → keine neue Reservierung für irgendeine Site, nichts wird geschrieben (keine Bereinigung, kein neues Salz,
// kein Zurücksetzen) – jede aktive Sperre behält ihren Platz. Erkennbar ist nur ein Formatfehler: Formal gültige, aber
// verfälschte Werte (anderes gültiges Kürzel, gelöschte Tabelle, ältere Zeit) sind nicht unterscheidbar; dagegen schützt
// nur, dass der Sitzungsspeicher allein vertrauenswürdigen Kontexten der Erweiterung zugänglich ist.
const TYPE_PROBE_TTL_MS = 600000, TYPE_PROBE_SLOTS = 256, TYPE_PROBE_SITE_SLOTS = 32, TYPE_PROBE_REOPEN_MS = 30000;
const TYPE_PROBE_STORE = 'kadriTypeProbeThrottle', TYPE_PROBE_SALT = 'kadriTypeProbeSalt', TYPE_PROBE_SKEW_MS = 5000;
let typeProbeChain = Promise.resolve();
function typeProbeSerial(fn) { const p = typeProbeChain.then(fn, fn); typeProbeChain = p.catch(() => {}); return p; }
const hex = (buf) => Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
async function typeProbeHash(salt, kind, value) {
  return hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode('kadri-media-type-probe\n' + salt + '\n' + kind + '\n' + value))).slice(0, 40);
}
function typeProbeCanon(url) {
  const x = new URL(url);
  x.hash = '';
  if (!x.search) x.search = '';   // „…?“ und „…“ sind ein Platz
  return x.href;
}
function typeProbeEntryOk(e) {
  if (!e || typeof e !== 'object' || Array.isArray(e)) return false;
  if (Object.keys(e).some((f) => f !== 'at' && f !== 's' && f !== 't' && f !== 'ok')) return false;
  if (!Number.isSafeInteger(e.at) || e.at < 0) return false;
  if (typeof e.s !== 'string' || !/^[0-9a-f]{16}$/.test(e.s)) return false;
  if ('t' in e && e.t !== 'hls' && e.t !== 'dash') return false;
  if ('ok' in e && e.ok !== 1) return false;
  return !('t' in e && 'ok' in e);
}
async function typeProbeTable() {
  const store = api.storage && api.storage.session;
  if (!store || typeof store.get !== 'function' || typeof store.set !== 'function') throw new Error('kein Sitzungsspeicher');
  const got = await store.get([TYPE_PROBE_STORE, TYPE_PROBE_SALT]);
  const all = got[TYPE_PROBE_STORE];
  let salt = got[TYPE_PROBE_SALT];
  if (all !== undefined && (!all || typeof all !== 'object' || Array.isArray(all))) throw new Error('Tabelle beschädigt');
  const keys = Object.keys(all || {});
  if (keys.length > TYPE_PROBE_SLOTS) throw new Error('Tabelle beschädigt');
  const sites = new Map();
  for (const k of keys) {
    if (!/^[0-9a-f]{40}$/.test(k) || !typeProbeEntryOk(all[k])) throw new Error('Eintrag beschädigt');
    const n = (sites.get(all[k].s) || 0) + 1;
    if (n > TYPE_PROBE_SITE_SLOTS) throw new Error('Tabelle beschädigt');
    sites.set(all[k].s, n);
  }
  const now = Date.now(), t = {};
  let dirty = false;
  for (const k of keys) {
    const e = all[k];
    if (e.at > now + TYPE_PROBE_SKEW_MS) { t[k] = Object.assign({}, e, { at: now }); delete t[k].ok; dirty = true; }
    else if (now - e.at <= TYPE_PROBE_TTL_MS) t[k] = e;
    else dirty = true;
  }
  if (typeof salt !== 'string' || !/^[0-9a-f]{32}$/.test(salt)) {
    if (salt !== undefined || Object.keys(all || {}).length) throw new Error('Salz fehlt oder beschädigt');
    salt = hex(crypto.getRandomValues(new Uint8Array(16)));
    await store.set({ [TYPE_PROBE_SALT]: salt });
  }
  return { store, t, salt, dirty, now };
}
// → { ok: true, key } (Versuch reserviert) oder { ok: false, type } (gedrosselt/Fehler: kein Abruf)
function typeProbeReserve(url, site) {
  return typeProbeSerial(async () => {
    if (typeof site !== 'string' || !site) return { ok: false, type: 'unknown' };
    const { store, t, salt, dirty, now } = await typeProbeTable();
    const key = await typeProbeHash(salt, 'url', typeProbeCanon(url));
    const s = (await typeProbeHash(salt, 'site', site)).slice(0, 16);
    const hit = t[key];
    const save = async () => { await store.set({ [TYPE_PROBE_STORE]: t }); };
    if (hit) {
      if (hit.t === 'hls' || hit.t === 'dash') { if (dirty) await save(); return { ok: false, type: hit.t }; }
      if (!(hit.ok === 1 && now - hit.at >= TYPE_PROBE_REOPEN_MS)) { if (dirty) await save(); return { ok: false, type: 'unknown' }; }
      // (Wiederöffnen von einer anderen Site aus belegt deren Platz: auch dann höchstens 32 je Site)
      if (hit.s !== s && Object.keys(t).filter((k) => t[k].s === s).length >= TYPE_PROBE_SITE_SLOTS) { if (dirty) await save(); return { ok: false, type: 'unknown' }; }
      t[key] = { at: now, s };   // Wiederöffnen nach bestätigter Datei: neuer Versuch, Merkmal verbraucht
      await save();
      return { ok: true, key };
    }
    const keys = Object.keys(t);
    if (keys.length >= TYPE_PROBE_SLOTS || keys.filter((k) => t[k].s === s).length >= TYPE_PROBE_SITE_SLOTS) {
      if (dirty) await save();
      return { ok: false, type: 'unknown' };
    }
    t[key] = { at: now, s };
    await save();
    return { ok: true, key };
  }).catch(() => ({ ok: false, type: 'unknown' }));
}
// Nach dem Abruf: einschränkendes Ergebnis (hls/dash) bzw. das interne Merkmal „Datei bestätigt“ vermerken. Die Sperre
// selbst bleibt in jedem Fall bestehen; das Merkmal gibt nie einen Typ heraus.
function typeProbeNote(key, type) {
  if (!key || (type !== 'hls' && type !== 'dash' && type !== 'file')) return Promise.resolve();
  return typeProbeSerial(async () => {
    const { store, t } = await typeProbeTable();
    const e = t[key];
    if (!e) return;
    // nie widersprüchlich: ein einschränkender Typ verdrängt das Merkmal, ein Merkmal nie einen Typ
    if (type === 'file') { if (e.t) return; e.ok = 1; } else { delete e.ok; e.t = type; }
    await store.set({ [TYPE_PROBE_STORE]: t });
  }).catch(() => {});
}
const typeProbeRequest = (m) => ({ t: 'req', purpose: 'media-type-probe', url: typeof m.url === 'string' ? m.url : '', method: 'GET', anonymous: false,
  headers: { Range: 'bytes=0-' + (TYPE_PROBE_BYTES - 1) }, timeout: TYPE_PROBE_TIMEOUT_MS, responseType: '' });
// ---------- Medienleser (Zweck media-range, src/040 bgMedia) ----------
// Viele Medienserver geben ihre Antworten nicht per CORS frei (oder nennen Content-Range nicht in
// Access-Control-Expose-Headers). Das Videoelement der Seite spielt sie trotzdem, das Inhaltsskript kann sie nicht lesen.
// Der Hintergrund liest sie mit dem bestehenden Hostrecht – fester Vertrag, nichts vom Absender außer Adresse, Bereich und
// zwei Schaltern:
//  - immer anonym (credentials 'omit', Regel 80 entfernt zusätzlich Cookie/Authorization auf jedem Schritt); nie Sitzung
//  - nur GET, nur http(s), ein https-Dokument liest nichts über http (wie der Browser: keine gemischten Inhalte)
//  - Absender: Inhaltsskript dieser Erweiterung in einem aktiven Dokument eines Tabs (senderDocument)
//  - eigenes Netz gesperrt wie bei jeder Anfrage (guard vorab, NET_RULES auf jeder Weiterleitung)
//  - Bereich höchstens RANGE_MAX; ganze Ressource (HLS-Liste oder -Stück) höchstens WHOLE_MAX; danach Abbruch
//  - pin: Folgeabrufe einer festgelegten Endadresse folgen keiner Weiterleitung
//  - Referer höchstens die Origin des Dokuments (wie die Standardrichtlinie des Browsers bei fremden Zielen); die
//    Erweiterungskennung (Origin-Kopfzeile chrome-extension://…) geht nicht hinaus – das Videoelement sendet auch keine
//  - Antwort: nur Status, Endadresse und sechs feste Kopfzeilen, dazu höchstens die angeforderten Bytes
const RANGE_MAX = 2 << 20, WHOLE_MAX = 24 << 20, RANGE_HEAD_MAX = 4096, RANGE_TIMEOUT_MS = 15000;
const RANGE_HEADERS = ['content-type', 'content-range', 'content-length', 'content-encoding', 'etag', 'last-modified'];
// → fester Auftrag oder null (ungültiger Bereich)
function mediaRangeRequest(m) {
  const whole = m.whole === true, a = m.a, b = m.b;
  if (!whole && !(Number.isSafeInteger(a) && Number.isSafeInteger(b) && a >= 0 && b >= a && b - a < RANGE_MAX)) return null;
  return { t: 'req', purpose: 'media-range', url: typeof m.url === 'string' && m.url.length <= 8192 ? m.url : '', method: 'GET', anonymous: true,
    headers: whole ? {} : { Range: 'bytes=' + a + '-' + b }, timeout: whole ? 2 * RANGE_TIMEOUT_MS : RANGE_TIMEOUT_MS, responseType: '',
    whole, a: whole ? 0 : a, max: whole ? WHOLE_MAX : b - a + 1, pin: m.pin === true, noref: m.noref === true };
}
// → Grund, wenn der Medienleser nicht tätig werden darf; sonst ''. (Nach guard.)
function mediaRangeRefusal(m, sender) {
  const d = senderDocument(sender) || blankFrameDocument(sender);
  if (!d) return 'kein Dokument';
  const u = new URL(m.url);
  if (u.username || u.password) return 'Zugangsdaten in der Adresse';
  if (d.protocol === 'https:' && u.protocol !== 'https:') return 'gemischter Inhalt';
  return '';
}
// Referer (nur Origin des Dokuments, nur an diese Origin des Ziels) setzen und die Origin-Kopfzeile entfernen – beides nur
// während der Kopfphase dieser einen Anfrage (headerGate), nur für Kadris eigene GET-Anfragen.
async function mediaRangeRules(url, from, noref) {
  const ids = [nextRule++, nextRule++];
  if (nextRule > 899990) nextRule = 1000;
  const own = () => Object.assign({ requestMethods: ['get'] }, OWN());
  const add = [{ id: ids[0], priority: 1, action: { type: 'modifyHeaders', requestHeaders: [{ header: 'origin', operation: 'remove' }] },
    condition: Object.assign({ urlFilter: '|http' }, own()) }];
  if (!noref) {
    add.push({ id: ids[1], priority: 1, action: { type: 'modifyHeaders', requestHeaders: [{ header: 'referer', operation: 'set', value: new URL(from).origin + '/' }] },
      condition: Object.assign({ urlFilter: '|' + new URL(url).origin + '/' }, own()) });
  }
  await api.declarativeNetRequest.updateSessionRules({ removeRuleIds: ids, addRules: add });
  return ids;
}
// Antwort lesen: Körper nur bei Teilantwort (206) – bei vollständiger Antwort (200) auf einen Bereich ab 0 höchstens der
// Anfang (Typerkennung), sonst nur bei whole. Nie mehr als m.max Bytes; danach wird die Übertragung abgebrochen.
async function mediaRangeRead(res, m, ac, post) {
  const h = {};
  RANGE_HEADERS.forEach((k) => { const v = res.headers.get(k); if (typeof v === 'string' && v.length <= 512) h[k] = v; });
  const head = { t: 'range', status: res.status, finalUrl: res.url || m.url, redirected: !!res.redirected, h };
  const max = res.status === 206 || (m.whole && res.status === 200) ? m.max : res.status === 200 && m.a === 0 && !m.whole ? Math.min(m.max, RANGE_HEAD_MAX) : 0;
  post(head);
  let n = 0;
  if (max && res.body && !(+(res.headers.get('content-length') || 0) > max && (m.whole || res.status === 206))) {
    const rd = res.body.getReader();
    for (;;) {
      const { done, value } = await rd.read();
      if (done || !value) break;
      if (n + value.length > max) {
        if (m.whole || res.status === 206) { post({ t: 'error', timeout: false, msg: 'Antwort zu groß', code: 'limit' }); ac.abort(); return; }
      }
      const part = value.subarray(0, max - n);
      for (let i = 0; i < part.length; i += 524288) post({ t: 'chunk', b: b64(part.subarray(i, i + 524288)) });
      n += part.length;
      if (n >= max && !m.whole) break;   // (ganze Ressource: weiterlesen, ob noch etwas kommt – nie unbemerkt abschneiden)
    }
  } else if (max) { post({ t: 'error', timeout: false, msg: 'Antwort zu groß', code: 'limit' }); ac.abort(); return; }
  post({ t: 'done', n });
  try { ac.abort(); } catch (e) {}   // Rest einer nicht angeforderten Übertragung beenden
}
// ---------- Sitzungsgrenze aller Brückenzwecke (H1: P2-2, P3-2; H1-Abschluss: Ablehnung statt anonymem Ersatz) ----------
// Eine einzige Stelle entscheidet, ob eine Anfrage die Browsersitzung (Cookies, HTTP-Anmeldung) mitnimmt.
// Einstufung jeder Anfrage VOR dem ersten Abruf (Vertrag H1-Abschluss):
// H1-Vertragsabschluss (Audit 619d387): Der Wunsch des Aufrufers wird am Port UNVERÄNDERT erfasst, bevor irgendeine
// Prüfung ihn deutet; das Ziel entscheidet nur über die Zulässigkeit, nie über die Art des Auftrags.
//  - anonymous === false → Sitzungsauftrag: läuft vollständig innerhalb der Sitzungsgrenze MIT Sitzung oder wird vor dem
//    ersten Abruf abgelehnt (sessionContractRefusal) – auch bei fremder Site, Zweck ohne Sitzungsvertrag (leer/unbekannt),
//    nicht darstellbarer Grenze oder unzulässigem Kontext. Nie still anonym, kein anonymer Wiederholungsversuch.
//  - anonymous === true → anonymer Auftrag (ausdrücklich): bisheriger, eingeschränkter Vertrag – credentials 'omit',
//    Weiterleitungen erlaubt, Netzschutz (guard, netGuard) unverändert; jeder Zweck.
//  - alles andere (fehlend, 0, 'false', null …) → unklar: Ablehnung ('Sitzungswunsch unklar'). prelude.js gibt nur echte
//    Booleans weiter; die Aufrufer setzen den Wunsch ausdrücklich (src/070 ownSite, dieselbe PSL wie hier).
// Sitzung nur, wenn ALLES zugleich gilt (sonst Ablehnung des Sitzungsauftrags):
//  - Absender = Inhaltsskript dieser Erweiterung in einem Tab, mit vollständigen Angaben des Browsers
//    (runtime.Port.sender: id, tab.id, frameId, url, origin, documentLifecycle, documentId) – fehlt eine: keine Sitzung
//    (fail closed; kein Rückfall auf tab.url, keine Ersatzheuristik)
//  - aktives Dokument (documentLifecycle 'active'; nicht prerender, Cache oder im Entladen)
//  - Hauptfenster (frameId 0), Herkunft nicht opak, Herkunft = Origin der Dokumentadresse, Tab-Adresse mit derselben
//    Origin (sonst inkonsistenter Schnappschuss, z. B. Navigation)
//  - die Sitzungsgrenze der Site ist mit den Sperrregeln darstellbar (pslBoundary; nicht bei Dokumenten direkt auf einer
//    öffentlichen Endung wie github.io oder unter einer eigenen Platzhalterregel *.site)
//  - Ziel http(s) mit demselben Schema wie das Dokument, ohne Zugangsdaten in der Adresse und innerhalb der
//    Sitzungsgrenze (inSessionBoundary, H1 A2-1: nicht in einem eingebetteten fremden Teilbaum wie s3.amazonaws.com
//    oder einem Platzhalterknoten wie compute.amazonaws.com)
// Eingebettete und opake Dokumente erhalten vom Browser je nach Vorfahrenkette, SameSite und Drittanbieter-Einstellungen
// andere Cookies; das bildet Kadri nicht nach – ein Sitzungsauftrag von dort wird abgelehnt. Der Zweck kommt vom
// Inhaltsskript (prelude.js, feste Liste); er öffnet nichts allein.
// Zwecke mit Sitzungsvertrag. Ein Sitzungswunsch (anonymous: false) mit einem anderen, leeren oder unbekannten Zweck wird
// abgelehnt (H1-Vertragsabschluss) – nie anonym ausgeführt. Ausdrücklich anonyme Aufträge (true) dürfen jeden Zweck haben.
const SESSION_PURPOSES = new Set(['media-type-probe', 'player-resolve', 'subtitle', 'attachment-probe', 'browser-download', 'diagnose', 'helper-pull']);
// Adresse des anfragenden Dokuments (URL) – nur bei vollständigen, stimmigen Angaben des Browsers; sonst null.
function senderDocument(sender) {
  if (!sender || sender.id !== api.runtime.id) return null;
  const tab = sender.tab;
  if (!tab || !Number.isInteger(tab.id) || tab.id < 0) return null;
  if (!Number.isInteger(sender.frameId) || sender.frameId < 0) return null;
  if (sender.documentLifecycle !== 'active') return null;
  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string' || sender.origin === 'null') return null;
  let d;
  try { d = new URL(sender.url); } catch (e) { return null; }
  if (d.protocol !== 'https:' && d.protocol !== 'http:') return null;
  if (d.origin !== sender.origin) return null;   // Origin mit der Adresse abgleichen (nicht nur die Site)
  return d;
}
// Nur für anonyme Bereichsabrufe: eingebettetes Fenster derselben Herkunft, dessen Inhaltsskript schon im leeren
// Anfangsdokument lief. Der Browser nennt dort dauerhaft about:blank als Adresse, die Herkunft (sender.origin) stimmt.
// Zählt nie für eine Sitzung: senderDocument und firstPartyContext verlangen weiter die echte Adresse im Hauptfenster.
function blankFrameDocument(sender) {
  if (!sender || sender.id !== api.runtime.id || !sender.tab || !Number.isInteger(sender.tab.id) || sender.tab.id < 0) return null;
  if (!Number.isInteger(sender.frameId) || sender.frameId < 1 || sender.documentLifecycle !== 'active') return null;
  if ((sender.url !== 'about:blank' && sender.url !== 'about:srcdoc') || typeof sender.origin !== 'string') return null;
  let d;
  try { d = new URL(sender.origin); } catch (e) { return null; }
  return (d.protocol === 'https:' || d.protocol === 'http:') && d.origin === sender.origin ? d : null;
}
// Erstkontext (NO-GO B-2, H1 P3-2): Hauptfenster seines Tabs, aktives Dokument, nicht opak, Tab-Adresse mit derselben Origin.
function firstPartyContext(sender) {
  const d = senderDocument(sender);
  if (!d || sender.frameId !== 0) return false;
  // H1-NOGO N-H1-5: ohne Dokumentkennung des Browsers keine Sitzung (konservativ, keine Ersatzheuristik)
  if (typeof sender.documentId !== 'string' || !sender.documentId) return false;
  let t;
  try { t = new URL(sender.tab.url || ''); } catch (e) { return false; }
  return t.origin === d.origin;
}
// Warum darf dieser Sitzungsauftrag keine Sitzung mitnehmen? → Grund (Text) oder '' (Sitzung zulässig). Nach guard.
// Die Reihenfolge bestimmt nur den Text; jeder Grund führt zur Ablehnung vor dem ersten Abruf.
function sessionRefusal(m, sender) {
  let d, u;
  try { d = new URL(sender && typeof sender.url === 'string' ? sender.url : ''); u = new URL(m.url); } catch (e) { return 'Dokument unbekannt'; }
  if (d.protocol !== 'https:' && d.protocol !== 'http:') return 'Dokument unbekannt';
  const site = baseDomain(d.hostname);
  if (!site || !pslBoundary(site)) return 'Sitzungsgrenze nicht darstellbar';
  if (u.username || u.password) return 'Zugangsdaten in der Adresse';
  if (u.protocol !== d.protocol) return 'Ziel außerhalb der Sitzungsgrenze (Schema)';
  // H1 A2-1: Ziel muss in der Sitzungsgrenze liegen, wie die Sperrregeln sie ziehen (nicht nur dieselbe pslBase)
  if (!inSessionBoundary(site, u.hostname)) return 'Ziel außerhalb der Sitzungsgrenze';
  if (!firstPartyContext(sender)) return 'keine Sitzung in diesem Kontext';
  return '';
}
// Vertrag am Port (H1-Vertragsabschluss): wish = anonymous des Aufrufers, unverändert. → Ablehnungsgrund oder ''. Nach guard.
function sessionContractRefusal(m, wish, sender) {
  if (wish !== true && wish !== false) return 'Sitzungswunsch unklar';
  if (wish === true) return '';
  if (typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return 'Zweck ohne Sitzungsvertrag';
  if (!m.site) return 'Dokument unbekannt';
  let h;
  try { h = new URL(m.url).hostname; } catch (e) { return 'Dokument unbekannt'; }
  if (baseDomain(h) !== m.site) return 'Ziel außerhalb der Sitzungsgrenze (andere Site)';
  return sessionRefusal(m, sender);
}
// Darf diese Anfrage die Sitzung mitnehmen? (Nach guard; m.url ist http(s).) Zweite Auswertung derselben Regeln.
function sessionAllowed(m, wish, sender) {
  if (wish !== false || typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return false;
  return sessionContractRefusal(m, wish, sender) === '';
}
// Kopfzeilen, die eine Sitzung tragen, setzt Kadri nie selbst – auch nicht auf Wunsch des Aufrufers.
const CRED_HEADERS = /^(cookie|cookie2|authorization|proxy-authorization)$/i;
// → Grund, wenn keine angemeldete Typprobe stattfinden darf; sonst ''. (Nach guard: m.site gesetzt; m.anonymous ist der
// feste Wunsch false aus typeProbeRequest.)
function typeProbeRefusal(m, sender, from) {
  if (!sender || sender.id !== api.runtime.id || !sender.tab) return 'kein Dokument';
  if (!firstPartyContext(sender)) return 'kein Erstkontext';
  let a, b;
  try { a = new URL(from); b = new URL(m.url); } catch (e) { return 'ungültige Adresse'; }
  if (a.protocol !== b.protocol || (b.protocol !== 'https:' && b.protocol !== 'http:')) return 'anderes Schema';
  if (b.username || b.password) return 'Zugangsdaten';
  if (m.anonymous !== false || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';
  return '';
}
function typeProbeClassify(b) {
  const head = String.fromCharCode.apply(null, Array.from(b.subarray(0, 600))).replace(/^(\uFEFF|\xEF\xBB\xBF)/, '').trimStart();
  if (head.startsWith('#EXTM3U')) return 'hls';
  if (/<(?:[A-Za-z_][\w.-]{0,31}:)?MPD[\s>]/.test(head)) return 'dash';
  const box = b.length >= 8 ? String.fromCharCode(b[4], b[5], b[6], b[7]) : '';
  if (/^(ftyp|styp|moov|moof|mdat|free|skip|sidx|wide)$/.test(box)) return 'file';
  if (b.length >= 4 && b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return 'file';
  return 'unknown';
}
async function typeProbeRead(res, ac) {
  let rd = null;
  try {
    if (!(res.status === 200 || res.status === 206) || !res.body || !res.body.getReader) return 'unknown';
    rd = res.body.getReader();
    const buf = new Uint8Array(TYPE_PROBE_BYTES);
    let n = 0;
    while (n < TYPE_PROBE_BYTES) {
      const { done, value } = await rd.read();
      if (done || !value) break;
      const k = Math.min(value.length, TYPE_PROBE_BYTES - n);
      buf.set(value.subarray(0, k), n); n += k;
    }
    return typeProbeClassify(buf.subarray(0, n));
  } catch (e) { return 'unknown'; } finally {
    try { if (rd) { const c = rd.cancel(); if (c && c.catch) c.catch(() => {}); } } catch (e) {}
    try { ac.abort(); } catch (e) {}
  }
}

// Ausschlussbelege aus der ohnehin begrenzten App-Antwort. Range 0-1
// erlaubt keine generelle Dateierkennung (z.B. 00 00 oder #E).
function appErrorBody(bytes, type) {
  const encoding = bytes[0] === 0xff && bytes[1] === 0xfe ? 'utf-16le'
    : bytes[0] === 0xfe && bytes[1] === 0xff ? 'utf-16be' : 'utf-8';
  const text = new TextDecoder(encoding).decode(bytes).trimStart();
  if (!text || /^[<{\[]/.test(text)) return true;
  if (/^#EXTM3U(?:\s|$)/.test(text) || (text.length < 7 && '#EXTM3U'.startsWith(text))) return false;
  // Binäranfänge auch unter text/plain und ohne Endung akzeptieren.
  if (/[\x00-\x08\x0e-\x1f\ufffd]/.test(text)) return false;
  if (/(?:^|,)\s*text\//i.test(type) || !/(?:^|,)\s*(?:video|audio)\//i.test(type)) return true;
  // Bei behauptetem Medientyp auch falsch deklarierte Textfehler erkennen.
  return /\s|^(?:error|denied|unauthorized|forbidden|login|expired|fehler|gesperrt|abgelaufen|[45]\d\d)/i.test(text);
}

// ---------- 1. Anfragen ----------
api.runtime.onConnect.addListener((port) => {
  if (port.name === 'kadri-scope') { scopePort(port); return; }   // Abschnitt 2b (ein Verteiler für alle Ports)
  if (port.name !== 'kadri-xhr') return;
  const ac = new AbortController();
  let rule = 0, gone = false, timedOut = false, tm = 0, phaseTimer = 0, started = false;
  const post = (m) => { if (gone) return; try { port.postMessage(m); } catch (e) { gone = true; } };
  port.onDisconnect.addListener(() => { gone = true; ac.abort(); clearTimeout(tm); clearTimeout(phaseTimer); });
  port.onMessage.addListener(async (m) => {
    if (!m) return;
    if (m.t === 'abort') { ac.abort(); return; }
    if (m.t !== 'req' || started) return;
    started = true;
    const probe = m.purpose === 'media-type-probe';
    if (probe) m = typeProbeRequest(m);   // fester Vertrag, nichts vom Absender übernehmen
    const range = m.purpose === 'media-range';
    if (range) { m = mediaRangeRequest(m); if (!m) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Bereich', code: 'guard' }); return; } }
    // Adresse des Dokuments nur aus sender.url (vom Browser); kein Rückfall auf die Tab-Adresse (H1 P3-2)
    const blank = range && blankFrameDocument(port.sender);
    const from = blank ? blank.href : port.sender && typeof port.sender.url === 'string' ? port.sender.url : '';
    // H1-Vertragsabschluss: Wunsch unverändert erfassen, BEVOR guard oder eine andere Prüfung etwas deutet (Audit 619d387 #1).
    const wish = m.anonymous;
    // Fehlerarten (stabil bis zur Oberfläche, prelude.js → r.kadriError): 'guard' Netzschutz, 'session' Sitzungsvertrag –
    // beides vor dem ersten Abruf und vor jeder Regeländerung.
    let no = guard(m, from), code = no ? 'guard' : '';
    if (!no && probe) { no = typeProbeRefusal(m, port.sender, from); if (no) code = 'session'; }
    if (!no && range) { no = mediaRangeRefusal(m, port.sender); if (no) code = 'guard'; }
    if (!no) { no = sessionContractRefusal(m, wish, port.sender); if (no) code = 'session'; }
    // Zentrale Sitzungsgrenze (H1): Sitzung nur nach sessionAllowed (zweite Auswertung derselben Regeln)
    const session = !no && sessionAllowed(m, wish, port.sender);
    if (!no && wish === false && !session) { no = 'keine Sitzung in diesem Kontext'; code = 'session'; }
    m.anonymous = !session;
    if (no) { post(probe ? { t: 'type', type: 'unknown' } : { t: 'error', timeout: false, msg: 'nicht erlaubt: ' + no, code }); return; }
    // Drosselung, keine Freigabe (B-1): ein gemerkter Versuch liefert höchstens einen einschränkenden Typ (hls/dash),
    // nie ein früheres 'file' – das gehörte einem anderen Dokument, Öffnungsvorgang oder Anmeldezustand.
    let probeKey = '';
    if (probe) {
      const r = await typeProbeReserve(m.url, m.site);   // Reservierung vor dem Abruf, übersteht Neustarts (B-4)
      if (!r.ok) { post({ t: 'type', type: r.type }); return; }
      probeKey = r.key;
    }
    const headers = Object.assign({}, m.headers || {});
    let ref = '';
    Object.keys(headers).forEach((k) => {
      if (k.toLowerCase() === 'referer') { ref = String(headers[k] || ''); delete headers[k]; } else if (CRED_HEADERS.test(k)) delete headers[k];
    });
    let release = null, allowId = 0, headersChanged = false, sent = false, rangeIds = [];
    const resetHeaders = async () => {
      if (!release) return;
      const unlock = release; release = null;
      try {
        if (!headersChanged) { unlock(true); return; }
        const removeRuleIds = [rule, allowId].concat(rangeIds).filter(Boolean);
        if (removeRuleIds.length) await api.declarativeNetRequest.updateSessionRules({ removeRuleIds });
        rule = 0; allowId = 0; rangeIds = [];
        credSites.clear();
        await stripUpdate();
        unlock(true);
      } catch (e) {
        credSites.clear(); netReady = null; ac.abort(); unlock(false);
        // H1-NOGO N-H1-8: wahrheitsgemäß melden (nicht als Netzwerkfehler); die Antwort wird verworfen
        // Fehlerart 'protection' am Fehler selbst: ein zweiter, gelingender Rücksetzversuch im catch darf sie nicht zu 'network' machen
        throw Object.assign(new Error('Schutzregeln konnten nicht zurückgesetzt werden'), { kadriCode: 'protection' });
      }
    };
    try {
      if (m.timeout > 0) tm = setTimeout(() => { timedOut = true; ac.abort(); }, m.timeout);
      phaseTimer = setTimeout(() => { timedOut = true; ac.abort(); }, QUEUE_TIMEOUT_MS);
      try { release = await headerGate.acquire(ac.signal, m.purpose === 'player-resolve' || probe || range); }
      finally { clearTimeout(phaseTimer); }
      phaseTimer = setTimeout(() => { timedOut = true; ac.abort(); }, HEADER_TIMEOUT_MS);
      if (ac.signal.aborted) throw new Error('abgebrochen');
      if (!(await netGuard())) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Schutzregeln fehlen', code: 'protection' }); return; }
      headersChanged = true; // even a rejected mutation is treated as uncertain
      // (Prüfung oben hat es schon erlaubt: Seite liegt selbst dort) – nur genau diese Adresse, ohne Weiterleitung
      try { if (privateHost(new URL(m.url).hostname)) { allowId = await allowExact(m.url); if (!allowId) throw new Error('Freigabe'); } } catch (e) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Freigabe fehlt', code: 'protection' }); return; }
      if (session && m.site) { credSites.set(m.site, new URL(from).protocol); await stripUpdate(); }
      if (range) rangeIds = await mediaRangeRules(m.url, from, m.noref);
      if (ref && /^https?:/i.test(ref)) { rule = await refererRule(m.url, ref); if (mediaReferrer(m.url, ref) && !rule) throw Object.assign(new Error('Referrer protection unavailable'), { kadriCode: 'protection' }); }
      if (ac.signal.aborted) throw new Error('abgebrochen');   // Abbruch während der Regelphase: nichts absenden
      sent = true;   // ab hier kann eine Anfrage hinausgehen; davor ist jeder Fehler ein Schutzfehler (Regeln nicht gesetzt)
      const res = await fetch(m.url, {
        method: m.method || 'GET', headers, body: m.dataB64 ? fromB64(m.dataB64) : m.data == null ? undefined : m.data,
        credentials: session ? 'include' : 'omit', signal: ac.signal, redirect: probe || (range && m.pin) ? 'error' : 'follow', cache: 'no-store', referrerPolicy: 'no-referrer',
      });
      clearTimeout(phaseTimer); // body lifetime is governed only by the caller's timeout
      await resetHeaders();   // fetch resolved at final headers, before consuming the response body
      // H1 A2-1, zweite Linie: Eine angemeldete Antwort, deren Endadresse Schema oder Sitzungsgrenze verlassen hat, geht nie
      // an den Aufrufer – weder Status, Köpfe, Adresse noch Inhalt. (Die Sperrregeln verhindern schon das Absenden; diese
      // Prüfung macht ein künftiges Auseinanderlaufen von Browser- und Kadri-Semantik zu einem Fehler statt zu einem Abfluss.)
      if (session) {
        let inside = false;
        try { const fu = new URL(res.url || m.url); inside = fu.protocol === new URL(from).protocol && inSessionBoundary(m.site, fu.hostname); } catch (e) {}
        if (!inside) { try { ac.abort(); } catch (e) {} post(probe ? { t: 'type', type: 'unknown' } : { t: 'error', timeout: false, msg: 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt', code: 'boundary' }); return; }
      }
      // Weiterleitung ins eigene Netz (öffentliche Adresse → Router …)? Antwort nicht herausgeben
      try { const fu = new URL(res.url || m.url); if (privateHost(fu.hostname) && fu.hostname !== new URL(m.url).hostname) { try { ac.abort(); } catch (e) {} post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Weiterleitung ins eigene Netz', code: 'boundary' }); return; } } catch (e) {}
      if (probe) { const type = await typeProbeRead(res, ac); typeProbeNote(probeKey, type); post({ t: 'type', type }); return; }
      if (range) {
        // https-Dokument: auch eine Weiterleitung auf unverschlüsseltes http liefert nichts (gemischter Inhalt)
        if (from.startsWith('https:') && !String(res.url || m.url).startsWith('https:')) { ac.abort(); post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Weiterleitung auf http', code: 'boundary' }); return; }
        await mediaRangeRead(res, m, ac, post);
        return;
      }
      // Der App-Auftrag wartet auf den Abschluss. Bei ignorierter Range
      // weder den Film puffern noch eine unvollständige Antwort bestätigen.
      if (m.purpose === 'player-resolve' && headers.Range === 'bytes=0-1') {
        const limit = 65536;
        const reject = () => {
          ac.abort();
          post({ t: 'error', timeout: false, msg: 'Keine gültige Medienantwort', code: 'network' });
        };
        if (!res.url || (res.status !== 200 && res.status !== 206) ||
            +res.headers.get('content-length') > limit || !res.body) return reject();
        const type = res.headers.get('content-type') || '';
        if (/(?:^|,)\s*(?:text\/html|application\/xhtml\+xml|[\w.+-]+\/(?:[\w.+-]+\+)?json)\s*(?:[;,]|$)/i.test(type)) return reject();
        const prefix = new Uint8Array(limit);
        const rd = res.body.getReader();
        let bytes = 0;
        for (;;) {
          const { done, value } = await rd.read();
          if (done) break;
          if (bytes + value.byteLength > limit) return reject();
          prefix.set(value, bytes);
          bytes += value.byteLength;
        }
        if (!bytes || ac.signal.aborted || appErrorBody(prefix.subarray(0, bytes), type)) return reject();
        post({ t: 'done', status: res.status, statusText: res.statusText, finalUrl: res.url, text: '' });
        return;
      }
      const hdr = [];
      res.headers.forEach((v, k) => hdr.push(k + ': ' + v));
      const head = { status: res.status, statusText: res.statusText, finalUrl: res.url || m.url, headers: hdr.join('\r\n'), type: res.headers.get('content-type') || '' };
      post(Object.assign({ t: 'head' }, head));
      const rt = m.responseType || '';
      if (rt === 'arraybuffer' || rt === 'blob') {
        const total = +(res.headers.get('content-length') || 0);
        let loaded = 0, lastProg = 0;
        if (res.body && res.body.getReader) {
          const rd = res.body.getReader();
          for (;;) {
            const { done, value } = await rd.read();
            if (done) break;
            loaded += value.length;
            // in Stücken von höchstens 512 KB weiterreichen
            for (let i = 0; i < value.length; i += 524288) post({ t: 'chunk', b: b64(value.subarray(i, i + 524288)) });
            const now = Date.now();
            if (now - lastProg > 250) { lastProg = now; post({ t: 'prog', loaded, total }); }
            if (gone) return;
          }
        } else {
          const u8 = new Uint8Array(await res.arrayBuffer());
          loaded = u8.length;
          for (let i = 0; i < u8.length; i += 524288) post({ t: 'chunk', b: b64(u8.subarray(i, i + 524288)) });
        }
        post({ t: 'prog', loaded, total: total || loaded });
        post(Object.assign({ t: 'done' }, head));
      } else {
        const text = await res.text();
        post(Object.assign({ t: 'done', text }, head));
      }
    } catch (e) {
      // Netzfehler einer angemeldeten Anfrage: kann ein an der Sperrgrenze beendeter Schritt sein – ohne Adresse melden
      const bounded = session && !timedOut && !ac.signal.aborted && e && e.name === 'TypeError';
      let msg = bounded ? 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt' : String((e && e.message) || e);
      // H1-Vertragsabschluss: Fehler in der Regelphase (vor dem Abruf: Sperr-/Sitzungs-/Referer-Regeln) → 'protection', nie 'network'
      let code = e && e.kadriCode ? e.kadriCode : timedOut ? 'timeout' : ac.signal.aborted ? 'aborted' : !sent ? 'protection' : bounded ? 'boundary' : 'network';
      // erst Grundstellung, dann melden: der Aufrufer sieht das Ende nie vor dem Abbau der Kopfphasenregeln
      try { await resetHeaders(); } catch (x) { msg = 'Schutzregeln konnten nicht zurückgesetzt werden'; code = 'protection'; }
      post({ t: 'error', timeout: timedOut, msg, code });
    } finally {
      clearTimeout(tm); clearTimeout(phaseTimer);
      try { await resetHeaders(); } catch (e) {
        post({ t: 'error', timeout: false, msg: 'Schutzregeln konnten nicht zurückgesetzt werden', code: 'protection' });
      }
    }
  });
});

// ---------- 2b. Medienabruf-Eingrenzung (H2 P2-1, src/170) ----------
// Für jeden nativen Start eines Kadri-Players (Typbeleg ≠ späterer Elementabruf): Medienabrufe (resourceType media) im
// Tab des Absenders nur für die gemeldeten, exakten Adressen; alle anderen Medienabrufe dieses Tabs sind gesperrt – auch
// Varianten und Stücke einer nativ gestarteten HLS-Liste und jede nicht gemeldete Station einer Weiterleitung. Die Regeln
// gelten nur für diesen Tab (tabIds), nie für Kadris eigene Abrufe (tabId -1, Regeln 40–84) und keine anderen Arten
// (fetch/XHR der Seite). Keine neue Berechtigung (declarativeNetRequest besteht).
// Lebensdauer = Port: Ende des Ports (Schließen, Navigation, Quellwechsel, Fehler) entfernt die Regeln dieses Ports.
// Neustart des Hintergrunds: Sitzungsregeln bestehen im Browser weiter (die Eingrenzung bleibt wirksam), die Ports
// nicht. Der Player verbindet sich neu und meldet seine zuletzt bestätigten Adressen; jedes „set“ ersetzt in EINEM
// Schritt die eigenen und alle verwaisten Regeln desselben Tabs (keine Lücke ohne Sperre). Verwaiste Regeln, die niemand
// übernimmt, entfernt der Hintergrund SCOPE_GRACE_MS nach seinem Start (bis dahin bleibt der Tab gesperrt: fail closed).
// H2-Korrektur (Audit be274d5): Eine Adresse belegt weder Zweck noch Bytes eines späteren Abrufs; jede zusätzlich
// freigegebene Adresse kann als Variante oder Stück einer anderen dienen. Darum: je Port genau EINE Adresse, und je Tab
// halten alle lebenden Ports dieselbe Adresse (ein zweiter Player desselben Tabs mit einer anderen Adresse wird abgelehnt
// – keine Vereinigung von Freigaben). Ein abgelehntes oder gescheitertes „set“ ändert nichts und trennt den Port nicht:
// Sperre und bisherige Freigabe bleiben, bis der Player seine Elemente entladen und den Port selbst geschlossen hat.
const SCOPE_ID0 = 900001, SCOPE_ID1 = 999999, SCOPE_URLS = 1, SCOPE_PORTS = 64, SCOPE_GRACE_MS = 15000;
let scopeNext = SCOPE_ID0, scopePorts = 0, scopeChain = Promise.resolve();
const scopeLive = new Set();
const scopeHeld = new Map();   // lebender Port (Kennung) → { tab, url } seiner bestätigten Freigabe
const scopeInRange = (r) => r && r.id >= SCOPE_ID0 && r.id <= SCOPE_ID1;
function scopeSerial(fn) { const p = scopeChain.then(fn, fn); scopeChain = p.catch(() => {}); return p; }
// Regeln des Bereichs, die keinem lebenden Port gehören (optional nur die eines Tabs)
function scopeOrphans(rules, tab) {
  return rules.filter((r) => scopeInRange(r) && !scopeLive.has(r.id) &&
    (tab === undefined || (r.condition && Array.isArray(r.condition.tabIds) && r.condition.tabIds.length === 1 && r.condition.tabIds[0] === tab)));
}
function scopePurgeOrphans() {
  return scopeSerial(async () => {
    const dnr = api.declarativeNetRequest;
    const ids = scopeOrphans(await dnr.getSessionRules()).map((r) => r.id);
    if (ids.length) await dnr.updateSessionRules({ removeRuleIds: ids });
  }).catch(() => {});
}
setTimeout(scopePurgeOrphans, SCOPE_GRACE_MS);
function scopeIds(n, taken) {
  const out = [];
  for (let tries = 0; out.length < n && tries <= SCOPE_ID1 - SCOPE_ID0; tries++) {
    const id = scopeNext++;
    if (scopeNext > SCOPE_ID1) scopeNext = SCOPE_ID0;
    if (!scopeLive.has(id) && !taken.has(id)) out.push(id);
  }
  return out.length === n ? out : null;
}
// Exakte Adresse (ohne Fragment, wie der Browser sie anfragt): nur http(s), ohne Zugangsdaten, begrenzt
function scopeUrl(u) {
  try {
    if (typeof u !== 'string' || u.length > 4096) return '';
    const x = new URL(u);
    if ((x.protocol !== 'https:' && x.protocol !== 'http:') || x.username || x.password) return '';
    x.hash = '';
    return x.href === noHash(u) ? x.href : '';   // nur bereits kanonische Adressen (der Player meldet sie so)
  } catch (e) { return ''; }
}
// Port „kadri-scope“ (verteilt im Listener aus Abschnitt 1; „kadri-scope-wake“ weckt nur den Hintergrund und wird verworfen)
function scopePort(port) {
  const sender = port.sender, tab = sender && sender.tab ? sender.tab.id : -1;
  if (!sender || sender.id !== api.runtime.id || typeof tab !== 'number' || tab < 0 || scopePorts >= SCOPE_PORTS) { try { port.disconnect(); } catch (e) {} return; }
  scopePorts++;
  let ids = [], gone = false;
  const me = {};
  const dnr = api.declarativeNetRequest;
  const reply = (m) => { if (gone) return; try { port.postMessage(m); } catch (e) {} };
  const drop = () => scopeSerial(async () => {
    const old = ids; ids = [];
    if (old.length) { try { await dnr.updateSessionRules({ removeRuleIds: old }); } finally { old.forEach((id) => scopeLive.delete(id)); } }
  });
  // Ende genau einmal: Regeln dieses Ports entfernen (Fehler dabei: verwaiste Regeln später bereinigen)
  const finish = () => {
    if (gone) return;
    gone = true; scopePorts--;
    scopeHeld.delete(me);
    drop().catch(() => { setTimeout(scopePurgeOrphans, 1000); });
  };
  port.onDisconnect.addListener(finish);
  port.onMessage.addListener(async (m) => {
    if (!m || gone) return;
    if (m.t === 'ping') return;   // Lebenszeichen (hält den Hintergrund wach)
    if (m.t !== 'set' || typeof m.q !== 'number') return;
    const urls = Array.isArray(m.urls) ? Array.from(new Set(m.urls.map(scopeUrl))) : [];
    if (urls.length !== SCOPE_URLS || urls.some((u) => !u)) { reply({ t: 'fail', q: m.q }); return; }
    const ok = await scopeSerial(async () => {
      if (gone) return false;
      for (const [p, h] of scopeHeld) if (p !== me && h.tab === tab && h.url !== urls[0]) return false;   // eine Adresse je Tab
      const before = await dnr.getSessionRules();
      const nids = scopeIds(1 + urls.length, new Set(before.map((r) => r.id)));
      if (!nids) return false;
      const cond = { tabIds: [tab], resourceTypes: ['media'] };
      const rules = [{ id: nids[0], priority: 2, action: { type: 'block' }, condition: cond }].concat(urls.map((u, i) => ({
        id: nids[i + 1], priority: 3, action: { type: 'allow' },
        condition: Object.assign({ regexFilter: '^' + esc(u) + '$', isUrlFilterCaseSensitive: true }, cond),
      })));
      // ein Schritt: eigene alte Regeln und verwaiste Regeln dieses Tabs (früherer Hintergrund) durch die neuen ersetzen
      const remove = Array.from(new Set(ids.concat(scopeOrphans(before, tab).map((r) => r.id))));
      nids.forEach((id) => scopeLive.add(id));
      try {
        await dnr.updateSessionRules({ removeRuleIds: remove, addRules: rules });
      } catch (e) { nids.forEach((id) => scopeLive.delete(id)); return false; }
      ids.forEach((id) => scopeLive.delete(id));
      ids = nids;
      scopeHeld.set(me, { tab, url: urls[0] });   // installiert (auch wenn die Prüfung danach scheitert)
      const have = await dnr.getSessionRules();
      return rules.every((r) => have.some((h) => canonical(h) === canonical(r)));
    }).catch(() => false);
    // (gescheitert: nichts trennen – der Player entlädt zuerst und schließt dann selbst, src/170 scopeLost)
    reply({ t: ok && !gone ? 'ok' : 'fail', q: m.q });
  });
}

// ---------- 3. Nachladen bei Bedarf (spart Speicher und Akku auf jeder Seite) ----------
//  - hls.js (620 KB) erst, wenn ein Stream abgespielt wird
//  - Kadri selbst in eingebetteten Fenstern erst, wenn dort ein Video auftaucht (sub.js meldet das)
// Streams erkennt in Chrome/Vivaldi page.js am „Content-Type“ der Antworten – der Hintergrund muss dafür nicht bei
// jeder Anfrage aller Seiten aufwachen.
// (Ob schon geladen, weiß nur das Fenster selbst – es fragt nur, wenn es noch fehlt. Nach Neuladen der Seite fehlt es wieder.)
function inject(sender, files) {
  const tabId = sender.tab && sender.tab.id, frameId = sender.frameId || 0;
  if (tabId == null || tabId < 0) return Promise.reject(new Error('kein Tab'));
  return api.scripting.executeScript({ target: { tabId, frameIds: [frameId] }, files });
}
// ---------- Oberfläche eingebetteter Videos im Hauptfenster (src/035-fenster-oberflaeche.js) ----------
// Ein eingebettetes Fenster (iframe) mit laufendem Video zeigt Knopf und Auswahl nicht in seinem Kasten, sondern im
// Hauptfenster desselben Tabs. Hier geht nur durch, was dafür nötig ist – streng geprüft, alles andere wird verworfen:
//  - nach oben (aus einem Fenster, frameId > 0) nur an das Hauptfenster (frameId 0): Zufallskennung, Ein/Aus, Texte der
//    Auswahl und Hinweise. Absender (frameId, documentId) setzt der Browser, nicht die Nachricht.
//  - nach unten (vom Hauptfenster) nur an genau das Dokument, das sich gemeldet hat (frameId + documentId), mit festen
//    Befehlen: ack, act (dl/player/diag/share), pick (Nummer des Eintrags).
//  - Antwort des Fensters auf einen Tipp: ok/Hinweis, und nur für Aktionen, die den Tipp im Hauptfenster brauchen, ein
//    Link (http/https) bzw. der Diagnosetext. Download-Aufträge an die Helfer-App startet weiterhin nur das Fenster selbst
//    (Herkunft für die Helfer-App wie bisher aus dessen sender.url).
const FUI_N = /^[0-9a-f]{32}$/;
const fuiStr = (s, n) => (typeof s === 'string' ? s.slice(0, n) : '');
// Speichern-Blatt (src/096): Platz eines Eintrags nur aus dieser Liste, Kopf nur Name, Länge (s) und Bildgröße
const FUI_SLOTS = ['go', 'wait', 'stop', 'web', 'share', 'open', 'try', 'here', 'ytdl', 'file'];
const fuiNum = (x, max) => (typeof x === 'number' && x > 0 && x <= max ? x : 0);
const fuiHead = (x) => (x && typeof x === 'object' ? { head: { t: fuiStr(x.t, 120), d: fuiNum(x.d, 864000), q: Math.round(fuiNum(x.q, 20000)), named: x.named === true, w: Math.round(fuiNum(x.w, 20000)), h: Math.round(fuiNum(x.h, 20000)) } } : {});
// S4b-3: Kennung der Relay-Spur (nur Diagnose): genau 8 Hex-Zeichen, sonst weggelassen
const fuiRid = (m) => (typeof m.rid === 'string' && /^[0-9a-f]{8}$/.test(m.rid) ? { rid: m.rid } : {});
function fuiUp(m) {
  if (!FUI_N.test(typeof m.n === 'string' ? m.n : '')) return null;
  if (m.op === 'show') return { op: 'show', n: m.n, on: m.on === true };
  if (m.op === 'toast') return Object.assign({ op: 'toast', n: m.n, text: fuiStr(m.text, 300), prog: m.prog === true }, fuiRid(m));
  if (m.op === 'menu') {
    if (!Number.isInteger(m.seq) || m.seq < 0 || !Array.isArray(m.items) || m.items.length > 24) return null;
    return Object.assign({ op: 'menu', n: m.n, seq: m.seq, title: fuiStr(m.title, 120),
      items: m.items.map((it) => ({ label: fuiStr(it && it.label, 200), sub: fuiStr(it && it.sub, 300), info: !!(it && it.info === true), wait: !!(it && it.wait === true), slot: it && FUI_SLOTS.includes(it.slot) ? it.slot : '' })) }, fuiHead(m.head), fuiRid(m));
  }
  return null;
}
function fuiDown(m) {
  if (!FUI_N.test(typeof m.n === 'string' ? m.n : '')) return null;
  if (m.op === 'ack' && ['remote', 'busy', 'local'].includes(m.mode)) return { op: 'ack', n: m.n, mode: m.mode };
  if (m.op === 'act' && ['dl', 'player', 'diag', 'share'].includes(m.a)) return Object.assign({ op: 'act', n: m.n, a: m.a }, fuiRid(m));
  if (m.op === 'pick' && Number.isInteger(m.seq) && m.seq >= 0 && Number.isInteger(m.i) && m.i >= 0 && m.i < 24) return Object.assign({ op: 'pick', n: m.n, seq: m.seq, i: m.i }, fuiRid(m));
  return null;
}
function fuiBack(r) {
  if (!r || typeof r !== 'object') return { ok: false };
  const out = { ok: r.ok === true };
  if (typeof r.toast === 'string') out.toast = r.toast.slice(0, 300);
  if (r.gone === true) out.gone = true;
  const x = r.ext;
  if (x && typeof x === 'object') {
    if (['ytdlnis', 'open', 'share', 'share-page'].includes(x.k) && typeof x.u === 'string' && x.u.length <= 8192 && /^https?:\/\/[^\s]+$/i.test(x.u)) out.ext = { k: x.k, u: x.u };
    else if (x.k === 'copy' && typeof x.t === 'string') out.ext = { k: 'copy', t: x.t.slice(0, 100000) };
  }
  return out;
}
function fuiUpBack(r) {
  if (!r || typeof r !== 'object') return null;
  const out = { ok: r.ok === true };
  if (['remote', 'busy', 'local', 'wait'].includes(r.mode)) out.mode = r.mode;
  if (r.stale === true) out.stale = true;   // S4b-3: Auswahl gehört zu einem veralteten Tipp – das Fenster verwirft sie
  return out;
}
function fuiRelay(m, sender, reply) {
  const tab = sender.tab && sender.tab.id, fid = sender.frameId;
  const done = (r) => { try { reply(r === undefined ? null : r); } catch (e) {} };
  // nur Inhaltsskripte in Web-Seiten (Herkunft http/https; Chrome meldet bei manchen Fenstern als Adresse noch
  // „about:blank“, die Herkunft stimmt dort). Undurchsichtige Herkunft (sandbox: „null“) → nichts, Oberfläche bleibt im Fenster
  const web = (x) => typeof x === 'string' && /^https?:\/\/[^/]/.test(x);
  if (tab == null || tab < 0 || !Number.isInteger(fid) || !(web(sender.origin) || (sender.origin === undefined && web(sender.url)))) return done(null);
  const go = (msg, opt, map) => {
    let p;
    try { p = api.tabs.sendMessage(tab, Object.assign({ t: 'kadri-fui-in' }, msg), opt); } catch (e) { return done(null); }
    Promise.resolve(p).then((r) => done(map(r)), () => done(null));
  };
  if (fid > 0) {
    const up = fuiUp(m);
    if (!up || typeof sender.documentId !== 'string' || !sender.documentId) return done(null);
    up.src = { f: fid, d: sender.documentId };
    return go(up, { frameId: 0 }, fuiUpBack);
  }
  const to = m.to;
  if (!to || typeof to !== 'object' || !Number.isInteger(to.f) || to.f <= 0 || typeof to.d !== 'string' || !to.d || to.d.length > 64) return done(null);
  const down = fuiDown(m);
  if (!down) return done(null);
  return go(down, { frameId: to.f, documentId: to.d }, fuiBack);
}
// ---------- Als Datei laden (src/095 browserFile) ----------
// Öffnet man eine Videoadresse, spielt der Browser sie ab, statt sie herunterzuladen – nur der Server könnte das ändern
// (Content-Disposition). Für genau eine Adresse in einem Tab und nur für wenige Sekunden setzt Kadri diese Angabe selbst und ruft sie
// auf: Der Browser lädt die Datei dann mit seinem eigenen Download-Manager; die Seite bleibt stehen und wird dafür nicht mehr gebraucht.
//  - nur für ein Inhaltsskript in einem aktiven Dokument dieses Tabs, nach einem Tipp dort; die Seite erfährt die Adresse nicht
//  - Adresse: http(s), ohne Zugangsdaten, nicht ins eigene Netz (außer die Seite liegt selbst dort), von https nie auf http
//  - ohne Anmeldung: Cookie und Authorization werden entfernt, neue Cookies der Antwort verworfen; Referer höchstens die Herkunft
//  - keine Weiterleitung: Location wird entfernt, der Browser geht nirgendwohin weiter
//  - die Regel trifft nur die Adresszeile dieses Tabs mit dieser Adresse; andere Abrufe der Seite bleiben unberührt
//  - lehnt der Server gerade diesen Aufruf ab (Fehlerseite) oder käme doch das Video selbst: zurück zur Seite, mit Hinweis
const FILE_WAIT_MS = 40000, fileTabs = new Set();
const fileHeader = (name) => {
  let n = String(name || '').replace(/[\u0000-\u001f\u007f-\u009f\u200e\u200f\u202a-\u202e\u2066-\u2069"\\/:*?<>|]+/g, ' ').replace(/\s+/g, ' ').trim().replace(/^\.+/, '');
  const ext = (/\.(mp4|webm)$/i.exec(n) || ['.mp4'])[0];
  n = (Array.from(n.replace(/\.(mp4|webm)$/i, '')).slice(0, 100).join('').trim() || 'Video') + ext.toLowerCase();
  const star = encodeURIComponent(n.replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, '_')).replace(/['()*]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  return 'attachment; filename="' + n.replace(/[^\x20-\x7e]/g, '_').replace(/%/g, '_') + '"; filename*=UTF-8\'\'' + star;
};
// Die Seite ist danach oft neu geladen und weiß nichts mehr von dem Tipp: Hat das Hauptfenster die Adresse selbst abgegeben und ist es
// wieder dieselbe Herkunft, bekommt es sie zurück und lädt die Datei auf dem anderen Weg (src/095 bfNo). Eingebettete Fenster: nur der Hinweis
async function fileBack(tab, own) {
  try {
    await api.tabs.goBack(tab);
    for (let i = 0; i < 60; i++) {
      await new Promise((res) => setTimeout(res, 200));
      const t = await api.tabs.get(tab);
      if (t.status !== 'complete') continue;
      const same = own && typeof t.url === 'string' && t.url.startsWith(own.origin + '/');
      await api.tabs.sendMessage(tab, same ? { t: 'kadri-file-no', url: own.url } : { t: 'kadri-file-no' }, { frameId: 0 });
      return;
    }
  } catch (e) {}
}
// → { ok, taken }: ok = aufgerufen, taken = der Browser hat daraus einen Download gemacht (die Seite steht noch)
async function fileLoad(m, sender) {
  const d = senderDocument(sender) || blankFrameDocument(sender), dnr = api.declarativeNetRequest;
  if (!d || typeof m.url !== 'string' || m.url.length > 8192 || !/^[\x21-\x7e]+$/.test(m.url)) return { ok: false };
  const u = new URL(m.url), tab = sender.tab.id;
  if (guard({ url: m.url, method: 'GET' }, d.href) || u.href !== m.url || u.username || u.password || u.hash || (d.protocol === 'https:' && u.protocol !== 'https:')) return { ok: false };
  if (fileTabs.has(tab) || !(await netGuard())) return { ok: false };
  fileTabs.add(tab);
  const id = nextRule++;
  if (nextRule > 900000) nextRule = 1000;
  const set = (header, value) => (value ? { header, operation: 'set', value } : { header, operation: 'remove' });
  try {
    await dnr.updateSessionRules({ removeRuleIds: [id], addRules: [{ id, priority: 40,
      action: { type: 'modifyHeaders', requestHeaders: [set('cookie'), set('authorization'), set('referer', m.noref === true ? '' : mediaReferrer(m.url, d.origin))],
        responseHeaders: [set('content-disposition', fileHeader(m.name)), set('set-cookie'), set('location'), set('refresh')] },
      condition: { urlFilter: '|' + m.url + '|', isUrlFilterCaseSensitive: true, resourceTypes: ['main_frame'], tabIds: [tab] } }] });
    if (!(await dnr.getSessionRules()).some((r) => r.id === id)) return { ok: false };
    const sent = (await api.tabs.update(tab, { url: m.url })).pendingUrl || m.url;
    // Wird daraus ein Download, verwirft der Browser den Seitenwechsel: keine wartende Adresse mehr, die Seite ist dieselbe
    for (const end = Date.now() + FILE_WAIT_MS; Date.now() < end;) {
      await new Promise((res) => setTimeout(res, 150));
      const t = await api.tabs.get(tab);
      if (t.pendingUrl) continue;
      if (t.url !== sent) return { ok: true, taken: true };
      fileBack(tab, sender.frameId === 0 ? { url: m.url, origin: d.origin } : null);
      return { ok: true, taken: false };
    }
    try { await api.scripting.executeScript({ target: { tabId: tab }, func: () => window.stop() }); } catch (e) {}   // antwortet nicht: aufhören
    return { ok: true, taken: false };
  } finally {
    fileTabs.delete(tab);
    try { await dnr.updateSessionRules({ removeRuleIds: [id] }); } catch (e) {}
  }
}
api.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || !sender || sender.id !== api.runtime.id) return;
  if (m.t === 'kadri-file') { fileLoad(m, sender).then(reply, () => reply({ ok: false })); return true; }
  if (m.t === 'kadri-fui') { fuiRelay(m, sender, reply); return true; }
  if (m.t === 'kadri-hls') { inject(sender, ['hls.min.js']).then(() => reply({ ok: true }), (e) => reply({ ok: false, e: String(e && e.message || e) })); return true; }
  if (m.t === 'kadri-sub' && sender.frameId > 0) { inject(sender, ['content.js']).then(() => reply({ ok: true }), () => reply({ ok: false })); return true; }
});

// ---------- 2. Menü: Tipp auf das Kadri-Symbol = Diagnose der Seite ----------
const action = api.action || api.browserAction;
if (action && action.onClicked) {
  action.onClicked.addListener((tab) => {
    if (!tab || tab.id == null) return;
    try {
      const p = api.tabs.sendMessage(tab.id, { t: 'kadri-menu' }, { frameId: 0 });
      if (p && p.catch) p.catch(() => {});
    } catch (e) {}
  });
}

// ---------- Helfer-App: nur über den sicheren Kanal (SPAKE2-Kopplung, Noise KK; channel/) ----------
// Netzwerk nur, wenn Kadris Schutzregeln stehen (darunter Regel 40 für den Kanal). Ein früher gespeicherter Schlüssel
// des alten Klartext-Ports wird gelöscht.
try { const p = api.storage.local.remove('gm:helperKey'); if (p && p.catch) p.catch(() => {}); } catch (e) {}
globalThis.KadriChannel = { networkPrecondition: netGuard };
importScripts('channel/kadri_pairing_poc.js', 'channel/channel-store.js', 'channel/channel-transport.js',
  'channel/channel-session.js', 'channel/channel-downloads.js', 'channel/channel-service.js');
