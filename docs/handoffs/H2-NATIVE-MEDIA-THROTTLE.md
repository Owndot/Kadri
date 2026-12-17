# Kadri · H2 gezielt abschließen (native Medienabrufe, Drossel)

| | |
|---|---|
| Arbeitsbranch | `fix/h2-native-media-throttle` – **nur lokal** (keine Freigabe für einen öffentlichen Push dieses Branches) |
| Basis | `dev/h2-h3-integrated-hardening` · `85cc6d0b0fe06a4e14b1a2258d032d775987ccba` |
| Befundquelle | `audit/h2-h3-integrated-hardening-review` · `be274d5da66fc25f13d1a8513cbda1a1bfa8edbd` (`INDEPENDENT-REVIEW-H2-H3-INTEGRATED-HARDENING.md`, H2-Befunde 1 und 2). Nur gelesen, nicht gemergt. Die Auditprüfer sind unverändert verwendet. |
| Commits | 1 · Drossel: `4c3f387` „H2-Korrektur Drossel: Speicherformat vor jeder Nutzung vollständig prüfen“. 2 · native Medien: `a75c078` „H2-Korrektur native Medien: eine Adresse je Player und Tab, Vorschau erweitert nie, erst entladen“. 3 · dieser Bericht und die restlichen Browsernachweise. |
| Umgebung | Linux, Chrome for Testing 158.0.8127.88, eigene Profile, eigener Netz-Namespace je Prüfer (nur Loopback), nur synthetische Hosts und Medien. Helper-Testbau `6e553fcb…` unverändert (nur für die Regression). |

**Keine Selbstfreigabe.** Dieser Bericht beschreibt Änderungen und Messungen. Die Abnahme liegt allein bei der unabhängigen Prüfung.

H3 bleibt wie abgenommen. Nichts wurde herausgetrennt oder zurückgesetzt, und es gab keine neue H3-Prüfrunde. P0-A, P0-B, H1, die 34 Mandantengrenzen, der Einmalbeleg und die Sperren gegen stillen anonymen Ersatz und ungeschützte Rückfälle bleiben erhalten (§5).

Unverändert sind Berechtigungen, Helper, Wire-Protokoll und Signierung. Es gibt keine produktive DASH-Zulassung. P0-C, P1 und die Gates 2–4 bleiben gesperrt. Userscript und andere Plattformen erhalten keine neue Freigabe (§4).

Lesart:

- **PASS / FAIL**: Ergebnis eines hier ausgeführten Prüfers, mit Datei unter `h2-native-media-throttle/ergebnisse/`.
- **INVALID**: Der Prüfer endete an seiner eigenen Vorbedingung; über die Aussage ist nichts gemessen.
- **Nicht gemessen**: ausdrücklich ohne Messung.
- **MEAS**: berichtete Messgröße ohne Urteil.

## 0. Ergebnis in Kürze

| Blocker | Stand | Kern |
|---|---|---|
| **B1 · native HLS-Folgeabrufe** (Audit H2-1) | **Teilbehebung. Die strenge Anforderung aus §1 des Auftrags ist FAIL. Die Produktentscheidung ist offen.** | Freigegeben ist nur noch **eine** Adresse je Player und Tab, und zwar die, die das Element tatsächlich lädt. Die Vorschau erweitert die Freigabe nie. Vor jedem Wechsel und vor dem Ende werden beide Elemente entladen. Gemessen: 0 native HLS-Folgeabrufe an einer anderen als der geladenen Adresse (Audit-Fälle pair, twin, Startadresse als Variante, parallele Vorschau). Es bleibt eine Restmenge, die vor dem Senden technisch nicht unterscheidbar ist. Verweist die geladene Adresse in ihrer HLS-Liste auf **sich selbst**, ruft Chromium sie erneut ab: Wiederlesen, Variante, Init und Stücke (N6: 1 Variante, N7: 4 Stücke). Das ist nach §1 ein Fehler. |
| **B2 · Drossel bei beschädigten Daten** (Audit H2-2) | **behoben** (PASS, rot → grün) | Das Speicherformat wird vor jeder Nutzung vollständig geprüft. Ist ein Eintrag beschädigt, gibt es keine Reservierung, nichts wird geschrieben, und keine aktive Sperre verliert ihren Platz. Neuer Prüfer: Basis 24/41 → 41/41. Auditprüfer `drossel.js` unverändert: Basis „zugelassen: true“ → „false“. 10/10 Gegenmutationen erkannt. |

## 1. B1 · Native HLS-Folgeabrufe

### 1.1 Ursache

`85cc6d0` gab nach einer Weiterleitung **Start- und Endadresse** frei (`scopeTargets`). Die Vorschau konnte eine weitere belegte Adresse hinzufügen (`nativeScopeAdd`). Zwei Ports desselben Tabs durften verschiedene Adressen halten, und die Netzregeln ließen deren Vereinigung zu.

Eine Freigaberegel kennt nur die Adresse. Der Zweck des Abrufs und die Identität der Bytes, die später kommen, sind darin nicht enthalten. Deshalb konnte eine freigegebene Adresse als **Variante** einer anderen freigegebenen Adresse geladen werden. Das ist der Audit-Fall `pair`: Die Startadresse A liefert dem Element einen HLS-Master mit Variante B, und B ist die beobachtete Endadresse.

Gemessen (Erkundung, `werkzeuge/erkundung_hls_nativ.py`, Rollenprüfer):

- Chromium 158 behandelt eine Antwort mit HLS-Liste auch bei `Content-Type: video/mp4` und Endung `.mp4` als HLS. Es erkennt HLS also am Inhalt.
- Auf den ersten Elementabruf folgt dann ein **Wiederlesen derselben Adresse** durch die HLS-Engine, danach kommen Varianten-, Init- und Stückabrufe.
- Alle diese Abrufe haben Ressourcentyp `media`, denselben Tab und dieselbe Range `bytes=0-`. DNR kann sie vor dem Senden weder nach Zweck noch nach Bytes unterscheiden.
- Bedingungen auf Antwortköpfe helfen deshalb ebenfalls nicht: Der Server wählt den Kopf, und Chromium entscheidet nach dem Inhalt.

### 1.2 Entscheidung

Der Auftrag verlangt, dass ungeprüfte native HLS-Folgeabrufe vor dem Versand verhindert werden, auch an einer erlaubten Adresse und schon bei einer einzigen Variantenanfrage. Mit nativen Elementabrufen auf Chromium mit eingebautem HLS ist das **nicht** vollständig erfüllbar (§1.1).

Vollständig erfüllen würde es nur der Verzicht auf jedes native Laden eigener Quellen auf solchen Browsern. Das ist ein grundlegender Funktionsverlust (§1.6). Nach Auftrag umgesetzt ist deshalb die **sicherste Teilbehebung ohne Funktionsabbau bei MP4**. Die offene Produktentscheidung ist in §1.7 benannt.

| Mechanismus | Ort |
|---|---|
| **Eine Adresse.** Je Player gibt es genau eine Freigabe, und zwar die Adresse, die das Element selbst abruft. Nach einer Weiterleitung lädt das Element direkt die Endadresse, die die eigene Probe beobachtet hat (`nativeSrcOf`). Die Startadresse wird nie zusätzlich freigegeben. `playbackAllowed` gilt für Start- und Endadresse. | `src/170` `nativeSrcOf`, `scopeSet(u)` |
| **Vorschau erweitert nie.** Die Vorschau lädt nativ nur dieselbe Adresse wie das Hauptelement. Lädt das Hauptelement nicht nativ, übernimmt sie die eine Freigabe des Players (`nativeScopeClaim`). Die Auswahl einer kleineren Vorschaudatei ist an diese Freigabe gebunden; sonst nimmt die Vorschau die Hauptadresse. | `src/170` `nativeScopeClaim`, `src/230` |
| **Erst entladen, dann ändern.** Vor jedem Wechsel, jedem Ende und jedem Verlust der Freigabe werden Vorschau und Hauptelement entladen (`removeAttribute('src')` + `load()`). Erst danach wird die Regel geändert oder der Port geschlossen. Der Hook meldet einen Verlust (`onLost`), **bevor** er trennt. | `src/170` `unloadNative`/`scopeLost`/`scopeRelease`, `chrome/prelude.js` |
| **Eine Adresse je Tab.** Der Hintergrund nimmt je Port genau eine Adresse an (`SCOPE_URLS = 1`). Ein zweiter Port desselben Tabs mit einer anderen Adresse wird abgelehnt. Ein abgelehntes oder gescheitertes `set` trennt nicht und entfernt keine Regeln: Die Sperre bleibt stehen, die Seite entlädt und schließt dann selbst. | `chrome/background.js` 2b |
| **Unabhängig von canPlayType.** Bietet der Hintergrund die Eingrenzung an (Chrome-Bau), gilt sie für jeden nativen Start, auch wenn `canPlayType` kein HLS meldet. | `src/170` `scopeNeeded` |

Die Diagnose zeigt „aktiv (1 Adr.)“. Unverändert und strenger als nötig: Ein angemeldeter Beleg wird schon vor der Regelbestätigung verbraucht. Scheitert die Bestätigung, gibt es keinen Start und keinen zweiten Abruf.

### 1.3 Prüfbare Garantie (und was sie nicht ist)

Für einen nativen Start eines Kadri-Players im Chrome-Bau gilt:

1. Medienabrufe dieses Tabs sind nur für genau eine Adresse zugelassen: die, die das Element lädt.
2. Diese Adresse ist die beobachtete Endadresse eines eigenen oder angemeldeten Dateibelegs, und `playbackAllowed` hat zugestimmt.
3. Kein Element des Players lädt nativ, solange die Freigabe nicht bestätigt ist, und keines lädt nach ihrem Ende weiter.

Damit gibt es **null native Abrufe an einer anderen Adresse**. Das gilt für Varianten, Init und Stücke, auch bei Wiederverwendung von Start- oder Endadresse, mit paralleler Vorschau und mit zweitem Player im selben Tab.

**Keine Garantie** gibt es für Abrufe **derselben** Adresse: Wiederlesen, Selbstverweis als Variante und Stücke an derselben Adresse. Auch die Identität der Bytes eines späteren Abrufs ist nicht garantiert. Ein Player, der schließt oder in ein Zeitlimit läuft, ist in den Prüfern nie als Beleg gewertet. Bewertet werden Servereingänge je Rolle und von CDP abgewiesene Versuche.

### 1.4 Rot → grün

| Prüfer | Basis `85cc6d0` | Behebung | Datei |
|---|---|---|---|
| `tests/test_h2n_native_roles_ext.py` (Browser, Rollen je Servereingang) | **FAIL 6/10**: N2 (zwei Freigaben), N3 (Variantenabruf an B = Audit `pair`), N5 (Variantenabruf an A), N8 (Vorschau: zwei Freigaben) | **PASS 10/10**, Testbau und Produktbau | `rollen-*.txt` |
| `tests/h2n_scope_model_check.js` (echte Abschnitte src/170 + src/040, Ereignisprotokoll) | FAIL 4/11 (E1 Start+Ende, E2 Vorschau wächst, E3 kein Entladen vor close, E4 ohne Eingrenzung bei canPlayType „“, E5 Endadresse ungeprüft) | PASS 11/11 | `scope-model-*.txt` |
| `tests/h2_scope_bg_check.js` (Hintergrund, DNR-Attrappe) | FAIL 11/18 | PASS 18/18 | `scope-bg-*.txt` |
| `tests/h2_scope_hook_check.js` (Prelude-Hook) | FAIL 11/13 | PASS 13/13 | `scope-hook-*.txt` |
| `tests/test_h2_media_scope_ext.py` D-Abschnitt (neu definiert, §3) | **FAIL 0/4**: D1 zwei Freigaben, D2/D2a Startadresse nativ abgerufen, D3 gesperrt; D3b INVALID (Positivkontrollen fehlen) | PASS 5/5, im Vollprüfer 23/23 | `scope-ext-*.txt` |

Positivkontrollen im Rollenprüfer: N1 (MP4 dekodiert, Suchen per Range spielt weiter, genau 1 Sperre und 1 Freigabe) und N2 (Weiterleitung A → B dekodiert). Die übrigen Fälle laufen nur, wenn N1 besteht.

Gegenmutationen (`werkzeuge/mut_native.py`, je eine Kopie des Arbeitsbaums mit Neubau): **12/12 erkannt** (`native-mutationen.txt`). Die Liste: N-M1 Start+Ende, N-M2 Startadresse geladen, N-M3 mehrere Adressen je Port, N-M4 keine Tab-Exklusivität, N-M5 Vorschau übernimmt trotz nativem Hauptelement, N-M6 Freigabe endet vor dem Entladen, N-M7 Verlust schließt vor dem Entladen, N-M8 Hook trennt vor `onLost`, N-M9 Regeln beim Fehlschlag entfernt, N-M10 Eingrenzung nur nach canPlayType, N-M11 Endadresse ohne Zielprüfung, N-M12 Vorschau lädt die Startadresse.

Im ersten Lauf blieb N-M12 unerkannt, weil N8 eine leere Vorschau zuließ (`native-mutationen-lauf1.txt`). N8 verlangt seither, dass die Vorschau dieselbe Adresse wie das Hauptelement lädt und kein Medienversuch abgewiesen wird. Im zweiten Lauf wurden alle zwölf auf dem endgültigen Stand erkannt.

### 1.5 Auditprüfer (unverändert)

| Prüfer | Ergebnis auf der Behebung | Einordnung |
|---|---|---|
| `produkt.py` normal, auth-ok, own-swap, auth-swap, own-list, auth-list, auth-tenant | wie `85cc6d0`. MP4 dekodiert 640 bzw. 352 px, 2 Regeln. Bei Listenwechsel 0 Varianten und 0 Stücke, `native_start: 2`. | PASS, MEAS. Das zweite `native_start` ist das Wiederlesen derselben Adresse, also die Restmenge (§1.6). |
| `produkt.py` redirect, changed, pair, twin | Abbruch an der eigenen Vorbedingung `assert hits['native_start']` (Zeile 94) | **INVALID**. Der Prüfer setzt einen nativen Abruf der Startadresse voraus, den die Behebung absichtlich nicht mehr macht. Ersatz: Rollenprüfer N2 (redirect), N3 (pair), N4 (twin), N5, N8 und `test_h2_media_scope_ext` D2a (changed). Auf `85cc6d0` zeigt `pair` den Befund (`native_end: 1`). |
| `kontext.js` | Abbruch in Zeile 28: Der zweite Port desselben Tabs erhält „fail“. | **INVALID**. Die Vorbedingung des Prüfers ist der behobene Befund. Die übrigen drei Aussagen misst er nicht. Ersatz: `h2n_scope_model` E2–E4, `h2_scope_bg` (Tab-Exklusivität). Basis: „beide Adressen zugelassen“, „Menge wächst von 1 auf 2“, „HLS false … commit,play“ (`audit-kontext.txt`). |

### 1.6 Funktionsverluste und Restmenge

Funktionsverluste:

- **Zweiter Kadri-Player im selben Tab mit einer anderen Adresse.** Seine Freigabe wird abgelehnt, er lädt nicht nativ und fällt auf die nächste sichere Quelle bzw. die Spiegelung zurück. Vorher galt die Vereinigung beider Adressen.
- **Vorschau.** Sie zeigt eine kleinere Datei nur, wenn das Hauptelement nicht nativ lädt (dann übernimmt sie die eine Freigabe). Sonst nimmt sie die Adresse des Hauptelements, ist also größer als nötig. Nie gibt es eine zweite Adresse.
- **Weiterleitungen.** Das Element lädt die Endadresse direkt. Ein Server, der die Startadresse für native Abrufe anders beantwortet als für die Probe, wird nicht mehr angefragt (D2a). Leitet die Endadresse selbst beim nativen Abruf weiter, bleibt das neue Ziel gesperrt, und es gibt keinen Start (D2, D3b). Zweistufige Weiterleitungen funktionieren jetzt (D3; vorher gesperrt).
- **Chrome ohne eingebautes HLS.** Auch hier lädt Kadri nativ nur unter der Eingrenzung (vorher dort ohne). Das wirkt sich nur aus, wenn die Eingrenzung fehlt oder scheitert, etwa bei einem Service Worker der Seite oder einem Neuladen der Erweiterung. Dann gibt es keinen nativen Start.
- **Unverändert aus H2/H3:** Während eines nativen Starts sind andere Medien des Tabs gesperrt (fremdes Video, Audio). Auf kontrollierten Seiten gibt es keinen nativen Start, und der BFCache geht verloren.

**Restmenge (FAIL gegen §1 des Auftrags, technisch nicht unterscheidbar):** Liefert die eine freigegebene Adresse beim Elementabruf eine HLS-Liste, die wieder auf sie selbst verweist, ruft Chromium dieselbe Adresse erneut ab.

| Fall | Gemessen am Server (Behebung) |
|---|---|
| N3–N5, own-list, auth-list | 1 × Wiederlesen derselben Adresse. 0 Varianten, 0 Stücke anderswo. Init und Stücke anderer Adressen hat CDP abgewiesen. |
| N6 · Master → Variante = dieselbe Adresse | Wiederlesen + **1 Variantenabruf** an derselben Adresse. Init und Stücke anderer Adressen abgewiesen. |
| N7 · Medienliste → Init und Stücke = dieselbe Adresse | Wiederlesen + **4 Stückabrufe** an derselben Adresse. Dekodierung im Kadri-Player nicht beobachtet (`decoded: false`). |

Ob der Server an derselben Adresse wiedergabefähige Bytes liefern und Chromium sie abspielen kann, ist **nicht gemessen**. In N7 blieb die Wiedergabe aus, ein Beweis für den allgemeinen Fall ist das nicht. Kein H1-Mandantenübertritt: Die Adresse ist dieselbe, die die eigene oder die angemeldete Probe geprüft hat.

### 1.7 Offene Produktentscheidung

| Option | Wirkung | Kosten |
|---|---|---|
| **(a)** Restmenge annehmen: Garantie „eine Adresse, null Abrufe anderswo“ (jetziger Stand) | §1 bleibt für Selbstverweise FAIL. | Keine weiteren. Das Restrisiko ist auf die bereits geprüfte Adresse und denselben Server begrenzt. |
| **(b)** Kein natives Laden eigener Quellen auf Browsern mit eingebautem HLS (Chrome Desktop 158 meldet „maybe“) | erfüllt §1 vollständig | Grundlegend: Eigene MP4s laufen dort nur noch über die Spiegelung bzw. die nächste Quelle. Bei Medien anderer Herkunft ohne CORS bleibt nur „nur Zeit“ bzw. das Original. |
| **(c)** Kontrollierter Datenstrom (eigener Abruf, Prüfung vor Übergabe an MSE) | erfüllt §1 für diesen Pfad | Ein neuer Ersatzabruf (nach Auftrag ohne Entscheidung unzulässig). Großer Umbau: Puffer, Suchen, Formate, Sitzungskontext. |

Nicht umgesetzt: (b) und (c). Beide brauchen eine ausdrückliche Entscheidung.

## 2. B2 · Drossel bei beschädigten Daten

**Ursache.** `typeProbeTable` verlangte vom Site-Kürzel nur einen String. Ein leeres oder verkürztes Kürzel in einem von 32 Einträgen gab einen Platz frei. Ergebnisfelder und Platzzahlen wurden nicht als Format geprüft.

**Entscheidung.** Das Speicherformat wird vor jeder Nutzung vollständig geprüft (`typeProbeEntryOk`, `typeProbeTable`; Dokumentation im Kopf des Abschnitts in `chrome/background.js`).

| Feld | Regel |
|---|---|
| Salz | genau 32 Hex, Pflicht sobald Einträge bestehen |
| Tabelle | Objekt (kein Array), höchstens 256 Schlüssel |
| Schlüssel | je 40 Hex |
| Eintrag | nur `at`, `s`, `t`, `ok` |
| `at` | sichere ganze Zahl ≥ 0 |
| `s` | genau 16 Hex in Kleinbuchstaben |
| `t` | `hls` oder `dash` |
| `ok` | `1` |
| Widerspruch | nie `t` und `ok` zugleich |
| Je Site | höchstens 32 Einträge |

Jede Abweichung heißt „Zustand beschädigt“. Dann gibt es **keine neue angemeldete Probe** für irgendeine Site, und es wird nichts geschrieben: keine Bereinigung, kein neues Salz, kein Zurücksetzen. Aktive Sperren verlieren so keinen Platz.

Weitere Regeln:

- Wiederöffnen aus einer vollen Site wird abgelehnt.
- `typeProbeNote` schreibt nie einen widersprüchlichen Zustand: Ein einschränkender Typ gewinnt gegen eine Datei.
- 30 s (Wiederöffnen nach bestätigter Datei) und 10 min (sonst) gelten unverändert. Jede Wiederöffnung braucht einen neuen echten Tipp.

**Erkennbar oder nicht.** Formatfehler und Widersprüche, die Freigabe, Platzzahl oder Sperrdauer beeinflussen, werden erkannt. Formal gültige, aber verfälschte Werte sind **nicht unterscheidbar**: ein anderes gültiges Kürzel, eine gelöschte Tabelle, eine ältere Zeit. Dagegen schützt nur, dass `storage.session` allein vertrauenswürdigen Kontexten der Erweiterung zugänglich ist. Ein Nachweis, dass eine Webseite diesen Speicher verändern kann, liegt weiterhin nicht vor.

**Rot → grün.** `tests/h2n_throttle_store_check.js` arbeitet mit getrennten VM-Workern, einem gemeinsamen asynchronen Speicher und einer steuerbaren Uhr.

| Abgedeckt | Fälle |
|---|---|
| Formatfehler | 17 Zeilen- und 9 Tabellenfehler, jeweils mit 32 belegten Plätzen und einer intakten zweiten Site |
| Grenzen | 32. Platz erlaubt, 33. abgelehnt; zweite Site; Gesamtgrenze 256 (257 Zeilen, auch mit 2 abgelaufenen) |
| Zeit | Ablauf 600 000/600 001 ms; Zeit aus der Zukunft; 30 s/10 min |
| Zustand | Wiederöffnen aus voller Site; widersprüchliche Meldungen; 20 parallele Reservierungen → 1; Neustart; beschädigter Zustand bleibt auch nach 1 h gesperrt und unverändert |

Basis **FAIL 24/41** → Behebung **PASS 41/41**. Der Auditprüfer `drossel.js` lief unverändert: Basis „Leeres Site-Kürzel … zugelassen: true“, Behebung „false“. Die übrigen Zeilen sind identisch. Gegenmutationen T-1 … T-10: **10/10 erkannt** (`werkzeuge/mut_throttle.py`). Der vorhandene Prüfer `h2_probe_throttle` bleibt bei 27/27.

**Funktionsverlust.** Bei beschädigtem Zustand gibt es bis zum Ende der Browsersitzung keine angemeldete Probe mehr (fail closed). Die eigene Probe ohne Anmeldung ist nicht betroffen.

## 3. D1/D2/D3 (`test_h2_media_scope_ext.py`)

Im alten Stand hingen D2 und D3 von D1 ab: Bestand D1 nicht, waren sie nur bewacht und INVALID. D1 verlangte dabei genau das, was der Befund widerlegt: die Freigabe von Start **und** Ende. Neu:

| Fall | Prüft |
|---|---|
| **D1** (Positivkontrolle) | genau eine Freigabe (B), A nativ nie abgerufen, dekodiert. `nativeFinal` wird nur berichtet, weil der Renderer seinen Mediencache mit dem Seitenoriginal teilt. |
| **D2** (ersetzt die alte Abdeckung „geändertes Ziel“) | Die freigegebene Endadresse B leitet beim nativen Abruf auf C weiter. Am Server belegt (`nativeFinal ≥ 1`): C mit 0 Abrufen gesperrt, kein Start. |
| **D2a** (altes D2) | Die Startadresse leitet beim nativen Abruf um. A wird nativ nicht mehr abgerufen, das andere Ziel nie; dekodiert über B. |
| **D3** (früher bewusster Verlust, jetzt Positivkontrolle) | Zweistufig A → B → C: lädt C direkt, dekodiert. |
| **D3b** (ersetzt die alte Sperrabdeckung) | Die zweistufige Endadresse leitet weiter. Am Server belegt, neues Ziel gesperrt. |

D2, D2a und D3b sind an D1 bzw. D3 gebunden. Ergebnis: 5/5 (`scope-ext-*.txt`).

## 4. Userscript und andere Plattformen (gemeinsame Quellen)

Es gibt keine neue Freigabe. Verhalten der geteilten Quellen `src/170`, `src/180`, `src/230`:

| Bau | Verhalten |
|---|---|
| Userscript | `IS_KADRI` ist falsch, also ist `scopeNeeded` falsch. `nativeSrcOf(u) = u`, `nativeScopeHas` und `nativeScopeClaim` sind immer wahr, die Vorschauauswahl ist unverändert. Das Verhalten ist identisch zu `85cc6d0`; P2-1 ist dort weiter **offen** (wie im Audit). |
| Firefox | Kein `mediaScope`-Hook und keine Drossel (`firefox/background.js` ohne `typeProbe`; `ff_net_check` 19/19). Ohne natives HLS ist es unverändert. Meldete ein Firefox natives HLS, gäbe es wie bisher keinen nativen Start (Eingrenzung „nicht verfügbar“). |
| Chrome-Bau | wie §1 und §2 |

## 5. Regression

Die Vollregression ist begründet, weil `src/170` (Laden, `tryNext`) und `src/230` (Vorschau) von allen Player-Pfaden genutzt werden und der Hintergrund geändert wurde. Sie umfasst 82 Browser- und Python-Prüfer, jeder in einem eigenen Netz-Namespace, 3 parallel, auf dem Testbau des endgültigen Stands. Dazu kommen alle 43 `tests/*_check.js`. Dateien: `regression.txt` und `node-pruefer.txt`.

| | Ergebnis |
|---|---|
| Exit 0 | **78 von 82** (Basis `85cc6d0`: 76) |
| `test_fbown` 11/13 | dieselben 2 FAIL wie an der Basis (Bestand seit H1) |
| `test_redirect` 22/25 | dieselben 3 FAIL wie an der Basis |
| `test_h1f_bfcache_ext` | 45 OK + 9 INVALID, identisch zur Basis |
| `s4a_dash_player_matrix` 244/323 | ohne Fixtures nicht vergleichbar (Basis 242/323) |
| `tests/*_check.js` | 43/43 mit Exit 0 |

Einzelergebnisse aus den Prüfern mit Exit 0, gezielt aufgeführt:

- **MP4:** `test_mp4` **143/143** mit dem gepinnten Helper-Testbau. Kein Speichertreffer, daher keine Kategorie zu erfassen. Der historische Treffer (142/143) bleibt **nicht reproduziert, Ursache unbekannt**.
- **HLS und Vorschau:** `test_hls` 24/24, `test_p0a_preview_alternative` 5/5, dazu die übrigen `test_p0a_*` und `test_p1_*`.
- **H1:** `test_h1n_redirect_boundary_ext` 300/300, `test_h1n_redirect_ui_ext` 25/25, `h1t_tenant_boundary` 27/27 (34 Fälle Firefox-Weiterleitung). Die Basis liefert hier ebenfalls 27/27; das Audit nannte 28/28 in seiner Umgebung, der Unterschied ist nicht untersucht.
- **Weitere:** `test_p0a_auth_prod_ext` 7/7 (Produktbau), `test_dl_sheet` 41/41, `test_worker_restart` 8/8, `test_direct_dl` 87/87, `test_helper` 18/18, `h2_probe_throttle` 27/27, `type_probe_bridge` 59/59, `download_source --mutations` 15/15, `guard_check` 27/27, `ff_net_check` 19/19.

Nicht gemessen:

- Firefox im Browser. Statisch: kein Hook, keine Drossel.
- Userscript im Browser. Statisch: Der Pfad ist unverändert, weil `scopeNeeded` falsch ist.
- Eine Wiedergabe aus Stücken an derselben Adresse im allgemeinen Fall (§1.6).
- Das Rennen vor `controllerchange` (wie im Audit offen).

## 6. Wiederabnahme (kürzeste Befehle)

Aus der Wurzel des Arbeitsbranches. Loopback-Hülle wie im Audit-README (`loopback_test`); dort sind auch `BROWSER` und `HELPER_HOST_DIR` beschrieben. Die Basis wird mit `git archive 85cc6d0 | tar -xC "$D/base"` bereitgestellt.

```bash
node tools/build.js --test
# B2 Drossel
node tests/h2n_throttle_store_check.js                                   # 41/41
git show 85cc6d0:chrome/background.js > "$D/bg-base.js"
node tests/h2n_throttle_store_check.js "$D/bg-base.js"                   # Basis 24/41
node <audit>/drossel.js                                                  # „zugelassen: false“
python3 docs/handoffs/h2-native-media-throttle/werkzeuge/mut_throttle.py # 10/10
# B1 native Medien – Modell und Hintergrund (Basis: Pfad als Argument)
node tests/h2n_scope_model_check.js            ; node tests/h2n_scope_model_check.js "$D/base"            # 11/11 | 4/11
node tests/h2_scope_bg_check.js                ; node tests/h2_scope_bg_check.js "$D/base/chrome/background.js" # 18/18 | 11/18
node tests/h2_scope_hook_check.js              ; node tests/h2_scope_hook_check.js "$D/base/chrome/prelude.js"  # 13/13 | 11/13
# B1 Browser (Rollen am Server), Produktbau und Testbau
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2n_native_roles_ext.py)  # 10/10
(cd tests && loopback_test env H2_ONLY=D python3 -u test_h2_media_scope_ext.py)                          # 5/5
# Gegenmutationen native Medien (je Kopie, Neubau; NS_WRAP = Loopback-Hülle als Skript)
NS_WRAP=<loopback-huelle.sh> HELPER_HOST_DIR="$HELPER_HOST_DIR" python3 docs/handoffs/h2-native-media-throttle/werkzeuge/mut_native.py  # 12/12
# MP4-Datenschutz
(cd tests && loopback_test env HELPER_HOST_DIR="$HELPER_HOST_DIR" python3 -u test_mp4.py)
```

## 7. Vertraulichkeit

Die Nachweise sind bereinigt: Pfade sind durch `<repo>`, `<scratch>`, `<pruefer>`, `<chromium>`, `<home>` und `<tmp>` ersetzt, JAVA-Hinweiszeilen sind entfernt. Es gibt nur synthetische Hosts, Cookies und Medien und keine Zugangsdaten. Geprüft per Suche über den gesamten Diff `85cc6d0..HEAD` nach Pfaden, Kontodaten und Kennungen der Sitzungsumgebung.
