// ==UserScript==
// @name         Video-Assistent (externer Player)
// @namespace    externer-player
// @version      19.54
// @description  Wie der Video-Assistent von Samsung Internet: Button am laufenden Video öffnet einen eingebauten Vollbild-Player mit Wischgesten (oder die externe App wie VLC/Just Player). Mit Download über YTDLnis und eigener Erkennung für Facebook, Instagram u. a.
// @match        *://*/*
// @run-at       document-start
// @grant        GM_xmlhttpRequest
// @grant        GM.xmlHttpRequest
// @grant        GM_registerMenuCommand
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM.registerMenuCommand
// @connect      *
// @connect      127.0.0.1
// @connect      localhost
// @inject-into  content
// ==/UserScript==

(function () {
  'use strict';
  if (window.__evpLoaded) return;
  window.__evpLoaded = true;
  // Skript UND Erweiterung (Kadri) gleichzeitig installiert? Sie sehen sich nicht (getrennte Bereiche) – darum ein
  // Zeichen an der Seite: Wer zuerst da ist, läuft; der andere bleibt still (sonst zwei Knöpfe, zwei Player).
  try {
    const de = document.documentElement;
    if (de) { if (de.hasAttribute('data-evp-on')) return; de.setAttribute('data-evp-on', ''); }
  } catch (e) {}
  // In der Erweiterung „Kadri“ gebaut? (Die Erweiterung setzt __KADRI__ vor dem Skript.) Dort sieht man ohne
  // laufende Kadri Helper nur, was auch ohne sie geht (keine Helligkeit usw.).
  const IS_KADRI = typeof __KADRI__ !== 'undefined' && !!__KADRI__;
  const HIDE_NO_HELPER = IS_KADRI;
  // H2 (Produktentscheidung b): In der Erweiterung lädt Kadri eine Netzadresse nie nativ in ein eigenes Videoelement
  // (Hauptplayer und Vorschau). Chromium mit eingebautem HLS erkennt eine HLS-Liste am Inhalt – auch unter Endung .mp4,
  // Typ video/mp4 und nach einer Dateiprobe – und lädt dann Varianten und Stücke ungeprüft nach, auch an derselben Adresse.
  // Ob ein Browser kein eingebautes HLS hat, belegt kein einzelnes Signal (canPlayType, Endung, Typ, frühere Probe);
  // darum gilt das auch für jeden anderen Erweiterungsbau. Wiedergabe nur über Wege ohne nativen Netzabruf des Elements:
  // kontrolliertes HLS (hls.js über MediaSource, src/170) und Spiegelung (srcObject). Userscript unverändert.
  const NATIVE_NET_START = !IS_KADRI;
  // In einem Fenster ohne eigene Quelle übernimmt die Hauptseite (sonst gäbe es zwei Buttons)
  try {
    const fe = window.frameElement;
    if (fe) {
      const src = (fe.getAttribute('src') || '').trim();
      if (!src || /^(about:|javascript:|blob:|data:)/i.test(src) || fe.hasAttribute('srcdoc')) return;
    }
  } catch (e) {}

