// Kadri – Hintergrund der Erweiterung.
// Ersetzt, was im Userscript der Manager (Violentmonkey) erledigt hat:
//  1. Anfragen an andere Server (GM_xmlhttpRequest) – ohne die Sperre der Seite (CORS): Untertitel, Weiterleitungen,
//     Kadri Helper auf 127.0.0.1, Laden über den Browser.
//  2. Den Menüeintrag „Diagnose anzeigen“ (Tipp auf das Kadri-Symbol bei den Erweiterungen).
'use strict';
const api = globalThis.browser || globalThis.chrome;
// Kadris Sitzungsregeln (DNR) gelten nur für Kadris eigene Anfragen: kein Tab UND von dieser Erweiterung
// (Initiator moz-extension://<uuid>). Auch die Service Worker fremder Webseiten haben keinen Tab.
const OWN_HOST = new URL(api.runtime.getURL('')).hostname;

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
        condition: { regexFilter: '^' + esc(url) + '$', tabIds: [-1], initiatorDomains: [OWN_HOST] },
      }],
    });
    return id;
  } catch (e) { return 0; }
}
function dropRule(id) {
  if (!id) return;
  try { api.declarativeNetRequest.updateSessionRules({ removeRuleIds: [id] }); } catch (e) {}
}

// ---------- Schutz: welche Anfragen Kadri überhaupt stellt ----------
// Die Adressen kommen oft aus den Daten der Webseite. Eine böse Seite soll Kadri damit nichts tun lassen, was sie selbst
// nicht dürfte:
//  - nur http(s); keine Adressen im eigenen Netz (Router, NAS …) – auch nicht 127.0.0.1. Den sicheren Kanal zu Kadri
//    Helper gibt es nur im gesonderten Testpaket (firefox-helfer/); nur dort ist channelRequest gesetzt
//  - nur GET/HEAD
//  - Anmeldung (Cookies) nur an die Seite selbst (gleiche Domain wie das Fenster, aus dem die Anfrage kommt) –
//    Video-Server, Untertitel-Server usw. bekommen sie nicht
// Welche Adressen gehören zur selben Seite? Nach der offiziellen Public Suffix List (psl.js, vor diesem Skript geladen):
// www.bbc.co.uk und cdn.bbc.co.uk ja – angreifer.github.io und opfer.github.io, alice.eu.org und bob.eu.org nicht.
// (H1-Mandantengrenzen: einschließlich Kadris ausdrücklicher Hosting-Endungen, strengere Trennung – siehe tools/make-psl.js)
const baseDomain = (host) => pslBase(host);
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
// Anfrage das Ziel schon erreicht, bevor Kadri es merkt. Darum wird JEDE Anfrage von Kadri selbst (auch nach jeder
// Weiterleitung) vor dem Absenden geprüft – in Firefox zusätzlich, wohin der Name wirklich zeigt (eine öffentliche
// Adresse, die auf ein Gerät zu Hause zeigt, fällt so auch auf). Ausnahmen: Kadri Helper, und für die Dauer einer
// Anfrage die Adresse einer Seite, die selbst im eigenen Netz liegt.
// Firefox kann jede einzelne Anfrage über alle Weiterleitungen verfolgen (gleiche requestId). So gilt jede Ausnahme nur
// für die Anfrage, für die sie gedacht ist:
//  - Kadri Helper: nur als ERSTE Adresse einer Anfrage (eine fremde Anfrage, die dorthin weiterleitet, wird gesperrt)
//  - Seite im eigenen Netz (Medienserver zu Hause): nur GENAU die angefragte Adresse als erste Adresse – gleichzeitige
//    fremde Anfragen, die dorthin weiterleiten, bleiben gesperrt; Weiterleitungen des Medienservers selbst ebenso
//  - Cookies/Authorization: nur an die Seite der ersten Adresse; ein Schritt zu einer anderen Seite verliert sie,
//    bevor er abgeschickt wird
// Die zusätzliche DNS-Prüfung (Name zeigt auf eine private Adresse?) VERRINGERT das Risiko von DNS-Rebinding nur: Sie ist
// eine eigene Abfrage – wechselt die Antwort zwischen Prüfung und Verbindung, merkt Kadri das nicht.
const allowedUrls = new Map();   // genaue Adresse → Zahl laufender Anfragen
const firstUrl = new Map();      // requestId → erste Adresse der Anfrage
const noHash = (u) => String(u).split('#')[0];
let netOk = false;
let channelRequest = null;       // (nur im Testpaket mit Kadri Helper, firefox-helfer/background-kanal.js) → Anfrage des sicheren Kanals?
const netGuard = () => Promise.resolve(netOk);
function allowExact(u) { u = noHash(u); allowedUrls.set(u, (allowedUrls.get(u) || 0) + 1); return Promise.resolve(u); }
function dropExact(u) { const n = (allowedUrls.get(u) || 1) - 1; if (n > 0) allowedUrls.set(u, n); else allowedUrls.delete(u); }
function privateIp(ip) {
  ip = String(ip || '').toLowerCase();
  return privateHost(ip) || /^::ffff:/.test(ip);
}
// Bindung an genau eine Anfrage (Medienleser): Kadri gibt ihr eine Zufallskennung in einer eigenen Kopfzeile mit. Der Wächter
// unten entfernt sie vor dem Absenden – auf jedem Schritt, auch nach Weiterleitungen – und wendet stattdessen den Vertrag
// dieser Anfrage an. Eine unbekannte Kennung geht nie hinaus. Chrome braucht dafür kurzzeitige Regeln für alle Anfragen.
const BIND = 'x-kadri-bind', contracts = new Map();   // Kennung → { origin: Origin der Startadresse, ref: Referer oder '', https }
function bind(c) { const k = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join(''); contracts.set(k, c); return k; }
const headerOf = (list, name) => (list || []).find((h) => h.name && h.name.toLowerCase() === name);
// → Kopfzeilen dieses Schritts nach dem Vertrag oder null (Schritt nicht erlaubt)
function contractHeaders(d, c) {
  let u;
  try { u = new URL(d.url); } catch (e) { return null; }
  if (c.https && u.protocol !== 'https:') return null;   // https-Dokument liest nichts über http, auch nicht nach einer Weiterleitung
  const out = (d.requestHeaders || []).filter((h) => !/^(cookie2?|authorization|proxy-authorization|origin|referer|x-kadri-bind)$/i.test(h.name));
  if (c.ref && u.origin === c.origin) out.push({ name: 'Referer', value: c.ref });
  return out;
}
if (api.webRequest && api.webRequest.onBeforeRequest && api.webRequest.onBeforeSendHeaders) {
  try {
    const own = (d) => d.tabId === -1 && String(d.originUrl || d.documentUrl || '').startsWith(api.runtime.getURL(''));
    const ALL = { urls: ['http://*/*', 'https://*/*'] };
    api.webRequest.onBeforeRequest.addListener((d) => {
      if (!own(d)) return {};
      if (!firstUrl.has(d.requestId)) { if (firstUrl.size > 2000) firstUrl.clear(); firstUrl.set(d.requestId, d.url); }
      const first = firstUrl.get(d.requestId) === d.url;
      let u;
      try { u = new URL(d.url); } catch (e) { return { cancel: true }; }
      if (first && allowedUrls.has(noHash(d.url))) return {};
      if (first && channelRequest && channelRequest(d)) return {};
      if (privateHost(u.hostname)) return { cancel: true };
      if (!api.dns || !api.dns.resolve || /^[\d.]+$/.test(u.hostname) || u.hostname.includes(':')) return {};
      return api.dns.resolve(u.hostname).then((r) => ({ cancel: (r.addresses || []).some(privateIp) }), () => ({}));
    }, ALL, ['blocking']);
    api.webRequest.onBeforeSendHeaders.addListener((d) => {
      if (!own(d)) return {};
      const tag = headerOf(d.requestHeaders, BIND);
      if (tag) {
        const c = contracts.get(tag.value), headers = c ? contractHeaders(d, c) : null;
        return headers ? { requestHeaders: headers } : { cancel: true };
      }
      let same = false;
      // (H1: ein Schritt von https zu unverschlüsseltem http verliert die Anmeldung ebenfalls)
      try { const f = new URL(firstUrl.get(d.requestId) || ''), h = new URL(d.url); same = baseDomain(f.hostname) === baseDomain(h.hostname) && !(f.protocol === 'https:' && h.protocol === 'http:'); } catch (e) {}
      if (same) return {};
      return { requestHeaders: (d.requestHeaders || []).filter((h) => !/^(cookie|authorization|proxy-authorization)$/i.test(h.name)) };
    }, ALL, ['blocking', 'requestHeaders']);
    const forget = (d) => { firstUrl.delete(d.requestId); };
    api.webRequest.onCompleted.addListener(forget, ALL);
    api.webRequest.onErrorOccurred.addListener(forget, ALL);
    netOk = true;
  } catch (e) { netOk = false; }
}
// → Grund (Text), wenn die Anfrage nicht erlaubt ist; sonst ''. Setzt m.site (Site des Dokuments, PSL). Deutet den Wunsch
// des Aufrufers nicht um (H1-Vertragsabschluss, wie chrome/background.js).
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

// ---------- Sitzungsgrenze aller Brückenzwecke (H1: P2-2, P3-2; gleiche Regeln wie chrome/background.js) ----------
// Sitzung (Cookies, HTTP-Anmeldung) nur bei freigegebenem Zweck, vollständigen und stimmigen Absenderangaben des Browsers
// (id, tab.id, frameId, url, origin, documentLifecycle 'active'), Hauptfenster, nicht opaker Herkunft, Tab mit derselben
// Origin und Ziel mit demselben Schema und derselben Site. Ein Sitzungsauftrag ohne diese Voraussetzungen wird vor dem
// Abruf abgelehnt; anonym ('omit') laufen nur ausdrücklich anonyme Aufträge (anonymous: true). Ein Sitzungswunsch
// (false) an eine fremde Site oder mit einem Zweck ohne Sitzungsvertrag wird abgelehnt, ein unklarer Wunsch ebenso
// (H1-Vertragsabschluss, wie chrome/background.js).
// Firefox liefert documentLifecycle laut Dokumentation nicht: Hier wird damit jeder Sitzungsauftrag abgelehnt (fail
// closed; Firefox bleibt dafür gesperrt). prelude.js gibt den Zweck weiter (N-H1-4).
const SESSION_PURPOSES = new Set(['media-type-probe', 'player-resolve', 'subtitle', 'attachment-probe', 'browser-download', 'diagnose', 'helper-pull']);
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
  if (d.origin !== sender.origin) return null;
  return d;
}
function firstPartyContext(sender) {
  const d = senderDocument(sender);
  if (!d || sender.frameId !== 0) return false;
  if (typeof sender.documentId !== 'string' || !sender.documentId) return false;   // N-H1-5
  let t;
  try { t = new URL(sender.tab.url || ''); } catch (e) { return false; }
  return t.origin === d.origin;
}
function sessionContractRefusal(m, wish) {
  if (wish !== true && wish !== false) return 'Sitzungswunsch unklar';
  if (wish === true) return '';
  if (typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return 'Zweck ohne Sitzungsvertrag';
  if (!m.site) return 'Dokument unbekannt';
  let h;
  try { h = new URL(m.url).hostname; } catch (e) { return 'Dokument unbekannt'; }
  if (baseDomain(h) !== m.site) return 'Ziel außerhalb der Sitzungsgrenze (andere Site)';
  return '';
}
function sessionAllowed(m, wish, sender) {
  if (wish !== false || typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return false;
  if (!firstPartyContext(sender)) return false;
  let d, u;
  try { d = new URL(sender.url); u = new URL(m.url); } catch (e) { return false; }
  if (u.protocol !== d.protocol || u.username || u.password) return false;
  const site = baseDomain(d.hostname);
  return !!site && site === baseDomain(u.hostname);
}
const CRED_HEADERS = /^(cookie|cookie2|authorization|proxy-authorization)$/i;

const fromB64 = (s) => { const bin = atob(s); const u8 = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i); return u8; };
// Binärdaten als Base64 in Stücken (Nachrichten zwischen Hintergrund und Seite können in Chrome nur Text/JSON)
function b64(u8) {
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  return btoa(s);
}

// Dokument eines Absenders – nur für ausdrücklich anonyme Aufträge (Medienleser, Datei-Download), nie für eine Sitzung:
// senderDocument und firstPartyContext oben bleiben unverändert streng. Firefox nennt documentLifecycle nicht; alle anderen
// Angaben müssen stimmen (Kennung der Erweiterung, Tab, Fenster, Adresse und Herkunft). Nennt der Browser sie doch, muss
// das Dokument aktiv sein. Eingebettetes Fenster, dessen Inhaltsskript schon im leeren Anfangsdokument lief: dort steht
// dauerhaft about:blank als Adresse, die Herkunft stimmt.
function anonymousDocument(sender) {
  if (!sender || sender.id !== api.runtime.id || !sender.tab || !Number.isInteger(sender.tab.id) || sender.tab.id < 0) return null;
  if (!Number.isInteger(sender.frameId) || sender.frameId < 0 || typeof sender.url !== 'string' || typeof sender.origin !== 'string') return null;
  if (sender.documentLifecycle !== undefined && sender.documentLifecycle !== 'active') return null;
  const blank = sender.frameId > 0 && (sender.url === 'about:blank' || sender.url === 'about:srcdoc');
  let d;
  try { d = new URL(blank ? sender.origin : sender.url); } catch (e) { return null; }
  return (d.protocol === 'https:' || d.protocol === 'http:') && d.origin === sender.origin ? d : null;
}
// ---------- Medienleser (Zweck media-range, src/040 bgMedia) ----------
// Viele Medienserver geben ihre Antworten nicht per CORS frei (oder nennen Content-Range nicht in
// Access-Control-Expose-Headers). Das Videoelement der Seite spielt sie trotzdem, das Inhaltsskript kann sie nicht lesen.
// Der Hintergrund liest sie mit dem bestehenden Hostrecht – fester Vertrag, nichts vom Absender außer Adresse, Bereich und
// zwei Schaltern:
//  - immer anonym (credentials 'omit', contractHeaders entfernt zusätzlich Cookie/Authorization auf jedem Schritt); nie Sitzung
//  - nur GET, nur http(s), ein https-Dokument liest nichts über http (wie der Browser: keine gemischten Inhalte)
//  - Absender: Inhaltsskript dieser Erweiterung in einem Dokument eines Tabs (anonymousDocument)
//  - eigenes Netz gesperrt wie bei jeder Anfrage (guard vorab, der Wächter oben auf jeder Weiterleitung, mit DNS-Prüfung)
//  - Bereich höchstens RANGE_MAX; ganze Ressource (HLS-Liste oder -Stück) höchstens WHOLE_MAX; danach Abbruch
//  - pin: Folgeabrufe einer festgelegten Endadresse folgen keiner Weiterleitung
//  - Referer höchstens die Origin des Dokuments (wie die Standardrichtlinie des Browsers bei fremden Zielen); die
//    Erweiterungskennung (Origin-Kopfzeile) geht nicht hinaus – das Videoelement sendet auch keine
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
  const d = anonymousDocument(sender);
  if (!d) return 'kein Dokument';
  const u = new URL(m.url);
  if (u.username || u.password) return 'Zugangsdaten in der Adresse';
  if (d.protocol === 'https:' && u.protocol !== 'https:') return 'gemischter Inhalt';
  return '';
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
      post({ t: 'chunk', d: part.slice() });   // (Firefox reicht Bytes unverändert weiter – kein Umweg über Text)
      n += part.length;
      if (n >= max && !m.whole) break;   // (ganze Ressource: weiterlesen, ob noch etwas kommt – nie unbemerkt abschneiden)
    }
  } else if (max) { post({ t: 'error', timeout: false, msg: 'Antwort zu groß', code: 'limit' }); ac.abort(); return; }
  post({ t: 'done', n });
  try { ac.abort(); } catch (e) {}   // Rest einer nicht angeforderten Übertragung beenden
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
  if (port.name !== 'kadri-xhr') return;
  const ac = new AbortController();
  let rule = 0, gone = false, timedOut = false, tm = 0, sent = false, started = false, bound = '';
  const post = (m) => { if (gone) return; try { port.postMessage(m); } catch (e) { gone = true; } };
  port.onDisconnect.addListener(() => { gone = true; ac.abort(); dropRule(rule); clearTimeout(tm); });
  port.onMessage.addListener(async (m) => {
    if (!m) return;
    if (m.t === 'abort') { ac.abort(); return; }
    if (m.t !== 'req' || started) return;
    started = true;
    const range = m.purpose === 'media-range';
    if (range) { m = mediaRangeRequest(m); if (!m) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Bereich', code: 'guard' }); return; } }
    const doc = range ? anonymousDocument(port.sender) : null;
    const from = range ? (doc ? doc.href : '') : port.sender && typeof port.sender.url === 'string' ? port.sender.url : '';
    // Adresse des Dokuments nur aus sender.url (vom Browser); kein Rückfall auf die Tab-Adresse (H1 P3-2)
    // H1-Vertragsabschluss (wie chrome/background.js): Wunsch unverändert vor guard erfassen; false → Sitzung innerhalb der
    // Grenze oder Ablehnung vor dem Abruf, true → anonym, sonst unklar → Ablehnung. Ohne documentLifecycle (Firefox) heißt
    // das: jeder Sitzungsauftrag wird abgelehnt.
    const wish = m.anonymous;
    let no = guard(m, from), code = no ? 'guard' : '';
    if (!no && range) { no = mediaRangeRefusal(m, port.sender); if (no) code = 'guard'; }
    if (!no) { no = sessionContractRefusal(m, wish); if (no) code = 'session'; }
    const session = !no && sessionAllowed(m, wish, port.sender);
    if (!no && wish === false && !session) { no = 'keine Sitzung in diesem Kontext'; code = 'session'; }
    m.anonymous = !session;
    if (no) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: ' + no, code }); return; }
    const headers = Object.assign({}, m.headers || {});
    let ref = '';
    Object.keys(headers).forEach((k) => {
      if (k.toLowerCase() === 'referer') { ref = String(headers[k] || ''); delete headers[k]; } else if (CRED_HEADERS.test(k)) delete headers[k];
    });
    try {
      // Schutz nicht aktiv (Listener ließ sich nicht setzen)? Dann nichts hinaus
      if (!(await netGuard())) { post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Schutzregeln fehlen', code: 'protection' }); return; }
      let allowId = 0;
      if (privateHost(new URL(m.url).hostname)) allowId = await allowExact(m.url);   // (Prüfung oben: Seite liegt selbst dort)
      m.allowId = allowId;
      if (ref && /^https?:/i.test(ref)) { rule = await refererRule(m.url, ref); if (mediaReferrer(m.url, ref) && !rule) throw Object.assign(new Error('Referrer protection unavailable'), { kadriCode: 'protection' }); }
      if (range) headers[BIND] = bound = bind({ origin: new URL(m.url).origin, ref: m.noref ? '' : doc.origin + '/', https: doc.protocol === 'https:' });
      if (m.timeout > 0) tm = setTimeout(() => { timedOut = true; ac.abort(); }, m.timeout);
      if (ac.signal.aborted) throw new Error('abgebrochen');
      sent = true;   // davor ist jeder Fehler ein Schutzfehler (Regeln/Freigabe nicht gesetzt)
      const res = await fetch(m.url, {
        method: m.method || 'GET', headers, body: m.dataB64 ? fromB64(m.dataB64) : m.data == null ? undefined : m.data,
        // N-H1-1 (Firefox): ohne DNR-Sperrgrenze folgt eine angemeldete Anfrage keiner Weiterleitung (redirect 'error')
        credentials: session ? 'include' : 'omit', signal: ac.signal, redirect: session || (range && m.pin) ? 'error' : 'follow', cache: 'no-store', referrerPolicy: 'no-referrer',
      });
      // Weiterleitung ins eigene Netz (öffentliche Adresse → Router …)? Antwort nicht herausgeben
      try { const fu = new URL(res.url || m.url); if (privateHost(fu.hostname) && fu.hostname !== new URL(m.url).hostname) { try { ac.abort(); } catch (e) {} post({ t: 'error', timeout: false, msg: 'nicht erlaubt: Weiterleitung ins eigene Netz', code: 'boundary' }); return; } } catch (e) {}
      if (range) {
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
      post({ t: 'error', timeout: timedOut, msg: String((e && e.message) || e),
        code: e && e.kadriCode ? e.kadriCode : timedOut ? 'timeout' : ac.signal.aborted ? 'aborted' : !sent ? 'protection' : session ? 'boundary' : 'network' });
    } finally {
      clearTimeout(tm);
      dropRule(rule); rule = 0;
      if (bound) contracts.delete(bound);
      if (m.allowId) dropExact(m.allowId);
    }
  });
});

// ---------- 3. Streams erkennen, die die Seite lädt – auch aus Hintergrund-Skripten (Worker) und ohne .m3u8 im Namen ----------
// Der Server sagt mit „Content-Type“, was er liefert. Nur Stream-Listen (HLS/DASH) werden gemeldet – keine Stücke,
// keine Bilder. Die Seite bekommt davon nichts mit; die Adresse geht nur an Kadri im selben Tab/Fenster.
const PL_CT = /mpegurl|dash\+xml/i;
const seenPl = new Map();   // Tab → Set(Adressen)
if (api.webRequest && api.webRequest.onHeadersReceived) {
  try {
    api.webRequest.onHeadersReceived.addListener((d) => {
      if (d.tabId < 0 || d.statusCode >= 400) return;
      const h = (d.responseHeaders || []).find((x) => x.name && x.name.toLowerCase() === 'content-type');
      const ct = h ? String(h.value || '') : '';
      if (!PL_CT.test(ct)) return;
      let set = seenPl.get(d.tabId);
      if (!set) { set = new Set(); seenPl.set(d.tabId, set); }
      if (set.has(d.url)) return;
      set.add(d.url);
      if (set.size > 300) set.delete(set.values().next().value);
      const k = /dash/i.test(ct) ? 'mpd' : 'm3u8';
      try {
        const p = api.tabs.sendMessage(d.tabId, { t: 'kadri-src', u: d.url, k }, { frameId: d.frameId >= 0 ? d.frameId : 0 });
        if (p && p.catch) p.catch(() => {});
      } catch (e) {}
    }, { urls: ['<all_urls>'], types: ['xmlhttprequest', 'media', 'other'] }, ['responseHeaders']);
  } catch (e) {}
  if (api.tabs && api.tabs.onRemoved) api.tabs.onRemoved.addListener((id) => seenPl.delete(id));
}

// ---------- Nachladen bei Bedarf (spart Speicher und Akku auf jeder Seite) ----------
//  - hls.js (620 KB) erst, wenn ein Stream abgespielt wird
//  - Kadri selbst in eingebetteten Fenstern erst, wenn dort ein Video auftaucht (sub.js meldet das)
function inject(sender, file) {
  const tab = sender.tab && sender.tab.id;
  if (tab == null || tab < 0) return Promise.reject(new Error('kein Tab'));
  return api.tabs.executeScript(tab, { file, frameId: sender.frameId || 0, runAt: 'document_start' });
}
// ---------- Oberfläche eingebetteter Videos im Hauptfenster (src/035-fenster-oberflaeche.js) ----------
// Ein eingebettetes Fenster (iframe) mit laufendem Video zeigt Knopf und Auswahl nicht in seinem Kasten, sondern im
// Hauptfenster desselben Tabs. Hier geht nur durch, was dafür nötig ist – streng geprüft, alles andere wird verworfen:
//  - nach oben (aus einem Fenster, frameId > 0) nur an das Hauptfenster (frameId 0): Zufallskennung, Ein/Aus, Texte der
//    Auswahl und Hinweise. Absender (frameId, documentId) setzt der Browser, nicht die Nachricht.
//  - nach unten (vom Hauptfenster) nur an genau das Dokument, das sich gemeldet hat (frameId + documentId), mit festen
//    Befehlen: ack, act (dl/player/diag/share), pick (Nummer des Eintrags).
//  - Antwort des Fensters auf einen Tipp: ok/Hinweis, und nur für Aktionen, die den Tipp im Hauptfenster brauchen, ein
//    Link (http/https) bzw. der Diagnosetext. Download-Aufträge an Kadri Helper startet weiterhin nur das Fenster selbst
//    (Herkunft für Kadri Helper wie bisher aus dessen sender.url).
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
// Öffnet man eine Videoadresse, spielt der Browser sie ab, statt sie herunterzuladen. Für genau einen Aufruf in einem Tab setzt
// Kadri darum selbst die Angabe „Anhang“ (Content-Disposition): Firefox lädt die Datei mit seinem Download-Manager, die Seite
// bleibt stehen. Dieselben Grenzen wie in chrome/background.js:
//  - nur für ein Inhaltsskript dieses Tabs, nach einem Tipp dort; die Seite erfährt die Adresse nicht
//  - Adresse: http(s), ohne Zugangsdaten, nicht ins eigene Netz (außer die Seite liegt selbst dort), von https nie auf http
//  - ohne Anmeldung: Cookie und Authorization werden entfernt, neue Cookies der Antwort verworfen; Referer höchstens die Herkunft
//  - keine Weiterleitung; gebunden an genau diese eine Anfrage (requestId), alles andere der Seite bleibt unberührt
//  - lehnt der Server ab oder kommt kein Video, bricht Kadri den Aufruf ab, bevor die Seite verlassen wird
const FILE_WAIT_MS = 40000, fileTabs = new Set();
const fileHeader = (name) => {
  let n = String(name || '').replace(/[\u0000-\u001f\u007f-\u009f\u200e\u200f\u202a-\u202e\u2066-\u2069"\\/:*?<>|]+/g, ' ').replace(/\s+/g, ' ').trim().replace(/^\.+/, '');
  const ext = (/\.(mp4|webm)$/i.exec(n) || ['.mp4'])[0];
  n = (Array.from(n.replace(/\.(mp4|webm)$/i, '')).slice(0, 100).join('').trim() || 'Video') + ext.toLowerCase();
  const star = encodeURIComponent(n.replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, '_')).replace(/['()*]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  return 'attachment; filename="' + n.replace(/[^\x20-\x7e]/g, '_').replace(/%/g, '_') + '"; filename*=UTF-8\'\'' + star;
};
async function fileHostOk(u, d) {
  if (u.hostname === d.hostname || !api.dns || !api.dns.resolve || /^[\d.]+$/.test(u.hostname) || u.hostname.includes(':')) return true;
  try { return !((await api.dns.resolve(u.hostname)).addresses || []).some(privateIp); } catch (e) { return true; }   // (wie der Wächter oben)
}
// → { ok, taken }: ok = aufgerufen, taken = der Browser hat daraus einen Download gemacht (die Seite steht noch)
async function fileLoad(m, sender) {
  const d = anonymousDocument(sender);
  if (!d || typeof m.url !== 'string' || m.url.length > 8192 || !/^[\x21-\x7e]+$/.test(m.url)) return { ok: false };
  const u = new URL(m.url), tab = sender.tab.id;
  if (guard({ url: m.url, method: 'GET' }, d.href) || u.href !== m.url || u.username || u.password || u.hash || (d.protocol === 'https:' && u.protocol !== 'https:')) return { ok: false };
  if (fileTabs.has(tab) || !(await netGuard())) return { ok: false };
  fileTabs.add(tab);
  const only = { urls: ['http://*/*', 'https://*/*'], tabId: tab, types: ['main_frame'] };
  const ref = m.noref === true ? '' : mediaReferrer(m.url, d.origin), W = api.webRequest;
  let id = '', over = false, end = null, tm = 0;
  const answer = new Promise((res) => { end = res; });
  const send = (x) => {
    if (!id && x.url === m.url && !over) id = x.requestId;
    if (!id || x.requestId !== id) return {};
    if (x.url !== m.url || over) { end(false); return { cancel: true }; }
    const headers = (x.requestHeaders || []).filter((h) => !/^(cookie2?|authorization|proxy-authorization|referer)$/i.test(h.name));
    if (ref) headers.push({ name: 'Referer', value: ref });
    return { requestHeaders: headers };
  };
  const got = (x) => {
    if (!id || x.requestId !== id) return {};
    const type = String((headerOf(x.responseHeaders, 'content-type') || {}).value || '');
    if (over || x.url !== m.url || x.statusCode !== 200 || /text\/|json|xml/i.test(type)) { end(false); return { cancel: true }; }
    const headers = (x.responseHeaders || []).filter((h) => !/^(content-disposition|set-cookie2?|location|refresh)$/i.test(h.name));
    headers.push({ name: 'Content-Disposition', value: fileHeader(m.name) });
    end(true);
    return { responseHeaders: headers };
  };
  const lost = (x) => { if (id && x.requestId === id) end(false); };
  try {
    if (!(await fileHostOk(u, d))) return { ok: false };
    W.onBeforeSendHeaders.addListener(send, only, ['blocking', 'requestHeaders']);
    W.onHeadersReceived.addListener(got, only, ['blocking', 'responseHeaders']);
    W.onErrorOccurred.addListener(lost, only);
    await api.tabs.update(tab, { url: m.url });
    tm = setTimeout(() => end(null), FILE_WAIT_MS);
    const taken = await answer;
    over = true;
    if (taken === null) { try { await api.tabs.executeScript(tab, { code: 'window.stop()', runAt: 'document_start' }); } catch (e) {} }   // antwortet nicht: aufhören
    return { ok: true, taken: taken === true };
  } finally {
    clearTimeout(tm); fileTabs.delete(tab);
    W.onBeforeSendHeaders.removeListener(send); W.onHeadersReceived.removeListener(got); W.onErrorOccurred.removeListener(lost);
  }
}
api.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || !sender || sender.id !== api.runtime.id) return;
  if (m.t === 'kadri-file') { fileLoad(m, sender).then(reply, () => reply({ ok: false })); return true; }
  if (m.t === 'kadri-fui') { fuiRelay(m, sender, reply); return true; }
  if (m.t === 'kadri-hls') { inject(sender, 'hls.min.js').then(() => reply({ ok: true }), (e) => reply({ ok: false, e: String(e && e.message || e) })); return true; }
  if (m.t === 'kadri-sub' && sender.frameId > 0) { inject(sender, 'content.js').then(() => reply({ ok: true }), () => reply({ ok: false })); return true; }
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
// Ein früher gespeicherter Schlüssel des alten Klartext-Ports von Kadri Helper wird gelöscht.
try { const p = api.storage.local.remove('gm:helperKey'); if (p && p.catch) p.catch(() => {}); } catch (e) {}
