# Player: Medien fremder Server und Bedienung am Original

Stand 1.12.19 (Skript 19.31), Branch `claude/admiring-lovelace-bxuntd`, aufbauend auf `a32b3e6`. Teststand, keine Freigabe.
Alle Sperren im Helper-Repository bleiben: `release/production-policy.json` UNAPPROVED, `release/p4test-signer.json` ohne Schlüssel.

## Befund

Gerätetest (Android, Vivaldi): Das Originalvideo läuft, Kadri schließt mit
1. „fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar“,
2. „Teilbereichsangabe nicht lesbar (Content-Range ohne CORS-Freigabe)“.

Ein Videoelement spielt fremde Medien ohne CORS. Das Inhaltsskript darf dieselben Bytes nicht lesen, und `captureStream()`
verweigert sie ebenfalls. Kadri las nur im Dokument und spiegelte sonst. Ohne CORS-Freigabe scheiterte beides. Beide
Meldungen sind mit `tests/test_media_compat_ext.py` am Stand `a32b3e6` wortgleich reproduziert.

## Entscheidung

| Weg | Urteil |
|---|---|
| Lesen über den Hintergrund | **Gewählt, zuerst.** Vollständiger eigener Player, H2-Grenze unverändert. |
| Bedienung am laufenden Original | **Gewählt, danach.** Greift, wenn Kadri selbst nichts lesen darf oder das Format nicht zerlegen kann. |
| Android-Helper als Medien-Proxy | Verworfen. Gleiche Netzadresse und keine Anmeldung, also kein Zugewinn gegenüber dem Hintergrund, dafür ein neuer Datenweg durch die App. Die APK bleibt unverändert. |
| Angemeldete Abrufe im Hintergrund | Verworfen (H1). |
| Spiegeln (`captureStream`) | Bleibt für Seiten, die ihre Daten selbst liefern (MediaSource, Blob, Stream). |

Reihenfolge: eigener Player (Seite liest) → eigener Player (Hintergrund liest) → Direktmodus → Hinweis.

### Medienleser (`chrome/background.js`, Zweck `media-range`)
- Immer anonym, nur GET. Der Absender bestimmt nur Adresse, Bereich und zwei Schalter.
- Bereich höchstens 2 MiB, ganze Ressource (HLS-Liste, HLS-Stück) höchstens 24 MiB. Mehr wird verworfen, nie abgeschnitten.
- Eigenes Netz gesperrt, auch auf Weiterleitungen. Ein https-Dokument liest nichts über http.
- Folgeabrufe gehen nur an die festgelegte Endadresse.
- Referer höchstens die Origin der Seite, keine Erweiterungskennung in `Origin`. Setzt die Seite `no-referrer`, geht keiner hinaus.
- HLS-Schlüssel laufen nie über den Hintergrund.

### Direktmodus (`src/165-player-original.js`)
- Das Element wird per Popover in die oberste Ebene gehoben, nicht verschoben und nicht neu geladen. Kadris Bedienung liegt in einer eigenen Ebene darüber. Beim Schließen stehen Attribute, Stil, Ton und Tempo wie vorher.
- **Freies Spulen** nur, wenn die Seite die Daten selbst liefert oder der Laufzeitbeleg `elemLoadsOneFile` gilt: Kein Videoelement hat etwas unter einer anderen Adresse geladen, die Dauer ist endlich, und nichts deutet auf HLS oder DASH hin. Der Beleg wird vor jedem Sprung neu geprüft.
- **Sonst begrenzt:** Pause, Fortsetzen des schon Gespielten, Spulen nur im geladenen Teil. So löst Kadri keine unkontrollierten nativen Folgeabrufe aus.
- Chrome meldet bei getarntem HLS den ganzen Film als geladen (gemessen). „Alles geladen“ zählt deshalb nur bei `.m3u8`-Adressen.

### Meldungen
Die Oberfläche zeigt statt rund 150 technischer Gründe höchstens zwölf verständliche Sätze, deutsch oder englisch. Der technische Grund steht in der Diagnose. `tests/i18n_check.js` findet neue unübersetzte Texte.

## Nachweise
Bau aus dem versionierten Stand, echte Bedienung der Kadri-Knöpfe, Chromium im eigenen Netz ohne Außenverbindung.

| Prüfung | Ergebnis |
|---|---|
| `test_media_compat_ext` (20 Serverfälle, beide gemeldeten Fehler) | 217/217 |
| `test_media_direct_ext` (Direktmodus, WebM, Fenster, getarntes HLS) | 27/27 |
| `test_h2c_mp4_ext`, `_session_ext`, `_hls_session_ext`, `_no_native_ext` | 39/39, 76/76, 26/26, 15/15 |
| `test_h2c_guard_ext`, `_mp4_privacy_ext`, `test_h1n_redirect_ui_ext` | 41/41, 7/7, 31/31 |
| `test_media_identity_ext`, `test_stream_binding_ext`, `test_address_playback_ext` | bestanden |
| Kernprüfer: `media_range`, `i18n`, `h2b_native_decision`, `h2c_mp4_ctl`, `h2c_session_gate` | 32/32, 7/7, 55/55, 111/111, 11/11 |
| Kopplung mit unveränderter P4-APK-Gegenstelle (Kanal, Download, HLS, DASH) | 74/74, 44/44, 109/109, 26/26 |

**Dabei gefunden und behoben:** Die Diagnose lag im Direktmodus unter dem Video. Facebook und Instagram liefen kurz nicht mehr über die Spiegelung, an der Reel-Ende und Countdown hängen.

**Geänderte Erwartungen:** Quellen ohne Freigabe spielen jetzt im eigenen Player. Abgelehnte Quellen führen in den Direktmodus statt in Spiegelung oder Schließen. Nach einem Fehlschlag der Seite ist eine anonyme Nachfrage des Hintergrunds erlaubt, bei verlangtem Referer eine zweite am Ziel. Unverändert gefordert: keine Cookies, keine Anmeldung, kein nativer Abruf durch Kadri.

**Nicht bestanden, schon am Stand `a32b3e6` mit denselben Befunden:** `test_p1_handback_seek`, `test_p1_stall_watch`, `test_frame_ui`, `test_p0a_capture_fallback`, `test_p0a_nocors_type`, `test_h2n_native_roles_ext`, `test_h1f_bfcache_ext` (INVALID). `test_h2_media_scope_ext` und `test_p0a_auth_prod_ext` scheitern an beiden Ständen, mit teils anderen Einzelbefunden. IPv6 war hier nicht verfügbar (INVALID).

**`test_h2b_no_native_ext` und `test_p0a_auth_nogo_ext`** scheitern an beiden Ständen und melden am neuen Stand zusätzlich „native“ Abrufe. Beide erkennen native Abrufe nur an der fehlenden Origin-Kopfzeile, die auch dem Hintergrundleser fehlt. `test_h2c_no_native_ext` unterscheidet nach `Sec-Fetch-Dest` und zählt in denselben Fällen N1 bis N8 null. Der Treffer in `auth_nogo` ist laut Serverprotokoll ein Abruf ohne Cookies, während Elementabrufe dort Cookies tragen.

Nicht gelaufen: `proxy_memory_check`, volle Gesamtregression am Endstand.

## Grenzen
- Nicht auf Android 17, dem S26 Ultra oder Vivaldi geprüft.
- **Restrisiko H2:** Lädt ein Server alle HLS-Teile unter genau der Adresse des Videos, hält der Laufzeitbeleg das für eine Datei. Ein Sprung im Direktmodus kann dann nachladen lassen, wie es der Player der Seite auch täte.
- Der Beleg gilt für das ganze Dokument: Lädt ein anderes Video der Seite weitere Adressen, die Kadri keinem Element zuordnen kann, wird die Bedienung begrenzt.
- Medien hinter einem Login laufen im Direktmodus, nicht im eigenen Player.
- Im Direktmodus fehlen Standbild, Vorschaubilder, Dialog-Verstärker und Ambient-Licht.
- Firefox und Userscript haben keinen Medienleser.
