// Kadri – Gemeinsames für Menü und Einstellungsseite: Speicher, Sprache, Standardwerte (vom Bau aus dem Skript).
'use strict';
const api = globalThis.browser || globalThis.chrome;
// KADRI_DEFAULTS kommt aus defaults.js (beim Bau aus src/020-einstellungen-sprache.js gelesen)
const store = {
  async all() { try { return (await api.storage.local.get(null)) || {}; } catch (e) { return {}; } },
  async settings() { const a = await store.all(); const s = a['gm:settings']; return s && typeof s === 'object' ? s : {}; },
  async saveSettings(s) { await api.storage.local.set({ 'gm:settings': s }); },
};
function eff(s, k) { return k in s && s[k] !== null ? s[k] : KADRI_DEFAULTS[k]; }
let EN = !/^de\b/i.test(navigator.language || '');
const T = {
  'Kadri auf dieser Seite': 'Kadri on this site', 'An': 'On', 'Aus': 'Off', 'Diagnose anzeigen': 'Show diagnostics',
  'Einstellungen': 'Settings', 'Seite neu laden, damit es gilt': 'Reload the page to apply', 'Seite neu laden': 'Reload page',
  'Kadri Helper: verbunden': 'Kadri Helper: connected', 'Kadri Helper: nicht gekoppelt': 'Kadri Helper: not paired',
  'Kadri Helper: gekoppelt, nicht erreichbar': 'Kadri Helper: paired, not reachable',
  'Kadri Helper: in Firefox vorübergehend nicht verfügbar': 'Kadri Helper: temporarily unavailable in Firefox',
  'Kadri Helper koppeln': 'Pair Kadri Helper', 'Code aus Kadri Helper (8 Ziffern)': 'Code from Kadri Helper (8 digits)', 'Koppeln': 'Pair',
  'Verbindung prüfen': 'Check connection', 'Kopplung entfernen': 'Remove pairing', 'Kopplung wirklich entfernen?': 'Really remove the pairing?',
  'Gekoppelt mit Kadri Helper': 'Paired with Kadri Helper', 'Nicht gekoppelt': 'Not paired', 'Verbunden': 'Connected', 'Nicht erreichbar': 'Not reachable',
  'Kopplung entfernt': 'Pairing removed', 'Koppelt …': 'Pairing …',
  'In Kadri Helper „Code anzeigen“ tippen und den Code hier eingeben. Der Code gilt 2 Minuten und nur für einen Versuch.': 'In Kadri Helper tap “Show code” and enter it here. The code is valid for 2 minutes and one attempt.',
  'Neue Identität von Kadri Helper. Wenn du die App nicht selbst zurückgesetzt hast, entferne die Kopplung und überprüfe die Verbindung.': 'New Kadri Helper identity. If you did not reset the app yourself, remove the pairing and check the connection.',
  'Downloads über Kadri Helper': 'Downloads via Kadri Helper',
  'Abbrechen': 'Cancel',
  'Fehlgeschlagen': 'Failed', 'Schließen': 'Close', 'Fehlermeldung schließen': 'Dismiss error', 'Erneut versuchen': 'Try again',
  'Helligkeit und Lautstärke über Kadri Helper; MP4-Dateien im Player über ⬇ direkt aufs Handy speichern': 'Brightness and volume via Kadri Helper; save MP4 files straight to the phone with ⬇ in the player',
  'Startet …': 'Starting …',
  'Verbindung unterbrochen – Stand wird geprüft': 'Connection interrupted – checking status',
  'Lädt …': 'Downloading …',
  'Wird abgebrochen …': 'Cancelling …',
  'Gespeichert in Download/Video-Assistent': 'Saved to Download/Video-Assistent',
  'Abgebrochen': 'Cancelled',
  'Unterbrochen (Kadri Helper neu gestartet) – erneut starten': 'Interrupted (Kadri Helper restarted) – start again',
  'Server verlangt Anmeldung – direkter Download nicht möglich': 'The server requires a login – direct download not possible',
  'Server lässt Kadri Helper nicht zu': 'The server refuses Kadri Helper',
  'Speichern im Browser': 'Saving in the browser', 'Wird gespeichert – Seite offen lassen': 'Saving – keep the page open',
  'Gespeichert in den Downloads des Browsers': 'Saved to the browser’s downloads', 'Speichern fehlgeschlagen': 'Saving failed',
  'Datei nicht gefunden': 'File not found',
  'Weiterleitung nicht erlaubt': 'Redirect not allowed',
  'Adresse nicht erlaubt': 'Address not allowed',
  'Server antwortet nicht': 'The server is not responding',
  'Adresse nicht erlaubt (eigenes oder privates Netz)': 'Address not allowed (local or private network)',
  'Server nennt keine Dateigröße – direkter Download nicht möglich': 'The server gives no file size – direct download not possible',
  'Datei zu groß': 'File too large',
  'Keine MP4-Datei': 'Not an MP4 file',
  'Server liefert die Datei nur komprimiert': 'The server only sends the file compressed',
  'Zu wenig Speicher auf dem Handy': 'Not enough storage on the phone',
  'Kadri Helper: Speicherzugriff fehlt – in der App erlauben': 'Kadri Helper: storage access missing – allow it in the app',
  'Speichern auf dem Handy fehlgeschlagen': 'Saving on the phone failed',
  'Verbindung zum Server unterbrochen': 'Connection to the server lost',
  'Datei hat sich beim Laden geändert': 'The file changed while downloading',
  'Fortsetzen nicht möglich': 'Cannot resume',
  'Start nicht bestätigt – bitte erneut starten': 'Start not confirmed – please start again',
  'Kadri Helper lädt schon zwei Dateien – später erneut': 'Kadri Helper is already downloading two files – try again later',
  'Kadri Helper beendet': 'Kadri Helper stopped',
  'Fehlerhafte Antwort des Servers': 'Invalid response from the server',
  'Download fehlgeschlagen': 'Download failed',
  'Unbekannt': 'Unknown',
  'Kadri Helper nicht gekoppelt – in den Einstellungen koppeln': 'Kadri Helper not paired – pair it in the settings',
  'Kadri Helper nicht erreichbar': 'Kadri Helper not reachable',
  'Kadri Helper antwortet nicht': 'Kadri Helper is not responding',
  'Kadri Helper erkennt diese Kopplung nicht mehr an – neu koppeln': 'Kadri Helper no longer accepts this pairing – pair again',
  'Antwort nicht vom gekoppelten Kadri Helper – nichts übertragen': 'Reply not from the paired Kadri Helper – nothing sent',
  'Diese Version von Kadri Helper kann keine direkten Downloads': 'This version of Kadri Helper cannot do direct downloads',
  'Diese Adresse lässt sich nicht direkt laden': 'This address cannot be downloaded directly',
  'Kadri Helper: Verbindung fehlgeschlagen': 'Kadri Helper: connection failed',
  'in Firefox vorübergehend nicht verfügbar': 'temporarily unavailable in Firefox',
  'Hier läuft keine Webseite': 'No web page here', 'Player': 'Player', 'Gesten': 'Gestures', 'Download & Kadri Helper': 'Download & Kadri Helper',
  'Seiten': 'Sites', 'Design': 'Design', 'Glas': 'Glass', 'Schlicht': 'Plain', 'Ambient': 'Ambient', 'Fortschrittslinie': 'Progress line',
  'Vollbild': 'Fullscreen', 'Auto-Drehen': 'Auto-rotate', 'Sprungweite': 'Skip', 'Halten': 'Hold', 'Wischsperre oben': 'Top swipe guard',
  'Wischsperre unten': 'Bottom swipe guard', 'Beim Verlassen': 'When leaving', 'Weiter': 'Keep playing', 'Anhalten': 'Pause',
  'Download': 'Download', 'Teilen': 'Share', 'Kadri Helper': 'Kadri Helper', 'Sprache': 'Language', 'Untertitel-Größe': 'Subtitle size',
  'Untertitel oben': 'Subtitles at top', 'Dialog-Verstärker': 'Dialogue boost', 'klein': 'small', 'mittel': 'medium', 'groß': 'large',
  'Schmal': 'Narrow', 'Mittel': 'Medium', 'Breit': 'Wide', 'Sehr breit': 'Very wide',
  'Kadri ganz aus auf': 'Kadri off on', 'Nur Download (YTDLnis) auf': 'Download only (YTDLnis) on', 'Download-Knopf (YTDLnis kennt die Seite) auf': 'Download button (YTDLnis supports the site) on',
  'eine Seite pro Zeile, gilt auch für Unterdomains': 'one site per line, includes subdomains',
  'Gespeichert – gilt ab dem nächsten Laden der Seite': 'Saved – applies the next time a page loads',
  'Alles zurücksetzen': 'Reset everything', 'Wirklich alle Einstellungen zurücksetzen?': 'Really reset all settings?',
  'Wird im Player auch unter ⋮ → Einstellungen geändert.': 'Can also be changed in the player under ⋮ → Settings.',
  'wenn Kadri Helper läuft': 'when Kadri Helper is running',
  'Spul-Vorschau': 'Seek preview', 'Im Bild': 'In video', 'Kleines Bild': 'Thumbnail',
  'Im Bild: das Video springt beim Ziehen mit (geht überall)': 'In video: the video follows your finger (works everywhere)',
  'Beim Öffnen': 'On open', 'Nur Bild': 'Picture only', 'Mit Bedienung': 'With controls', 'Nur Bild: Bedienung erst nach dem ersten Antippen': 'Picture only: controls after the first tap',
  'Spul-Lupe': 'Seek zoom', 'beim Spulen Finger unter die Leiste = feiner': 'while seeking, finger below the bar = finer',
  'Vibration': 'Vibration', 'kurz beim Spulen: Lupe, Abbrechen, Anfang/Ende': 'briefly while seeking: zoom, cancel, start/end',
};
const t = (s) => (EN && T[s]) || s;
function applyLang(s) { const l = eff(s, 'language'); EN = l === 'en' ? true : l === 'de' ? false : !/^de\b/i.test(navigator.language || ''); }
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const k in attrs || {}) { if (k === 'class') e.className = attrs[k]; else if (k.startsWith('on')) e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]); }
  kids.flat().forEach((c) => { if (c != null && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c))); });
  return e;
}
const hostMatches = (host, d) => { d = String(d).toLowerCase().replace(/^\*?\./, ''); return host === d || host.endsWith('.' + d); };
