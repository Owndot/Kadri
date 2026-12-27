// Kadri – Firefox-Testpaket mit Kadri Helper (nur über „node tools/build.js --firefox-helfer“, nie in dist/firefox).
// Wird nach background.js und vor den Kanal-Modulen (channel/) geladen.
//
// Der Netz-Wächter in background.js sperrt jede Anfrage Kadris ins eigene Netz, auch 127.0.0.1. Hier wird genau die
// Ausnahme eingetragen, die in Chrome Regel 40 ist: POST an die vier Protokollpfade des sicheren Kanals auf
// 127.0.0.1:47899, nur als erste Adresse einer Anfrage. Eine Weiterleitung dorthin bleibt gesperrt, ebenso jeder andere
// Port (auch der alte 47811), jeder andere Pfad, andere Schreibweisen des eigenen Geräts und Adressen mit Zugangsdaten.
'use strict';
const CHANNEL_URL = /^http:\/\/127\.0\.0\.1:47899\/p1\/(?:pair\/m[02]|ch\/(?:hs|rec))$/;
channelRequest = (d) => d.method === 'POST' && d.type === 'xmlhttprequest' && CHANNEL_URL.test(d.url);
// Ohne aufgebauten Wächter geht keine Anfrage an die App hinaus (channel/channel-service.js)
globalThis.KadriChannel = { networkPrecondition: netGuard };
