# Re-Audit P0-B B4: eigene kleine MPDs (deterministisch) für Teilprojektionen, Kollision, Projektionsgrenze, FIRST-Ablehnung,
# große startNumber und Überschneidung ausgeschlossener/zugelassener Darstellungen.   python3 y4_make_mpds.py <zielordner>
import os, sys
D = sys.argv[1]; os.makedirs(D, exist_ok=True)
H = '<?xml version="1.0" encoding="UTF-8"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT20S" profiles="urn:mpeg:dash:profile:isoff-live:2011">%s<Period id="0">%s</Period></MPD>'
B = lambda xs: ''.join('<BaseURL>%s</BaseURL>' % x for x in xs)
def vset(bases, tpl='v-$Number$.m4s', init='vi.mp4', sn='1'):
    return ('<AdaptationSet contentType="video">%s<SegmentTemplate timescale="1" initialization="%s" media="%s" startNumber="%s" duration="4"/>'
            '<Representation id="v0" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="320000" width="640" height="360"/></AdaptationSet>') % (B(bases), init, tpl, sn)
def aset(bases, tpl='a-$Number$.m4s', init='ai.mp4'):
    return ('<AdaptationSet contentType="audio">%s<SegmentTemplate timescale="1" initialization="%s" media="%s" startNumber="1" duration="4"/>'
            '<Representation id="a0" mimeType="audio/mp4" codecs="mp4a.40.2" bandwidth="48000"/></AdaptationSet>') % (B(bases), init, tpl)
def W(n, mpdbase, body): open(os.path.join(D, n), 'w').write(H % (B(mpdbase), body))
X, V, A = 'https://cdn.example/x/', 'https://cdn.example/v/', 'https://cdn.example/a/'
# y01: Helper DashPlan.collides (Präfix/Suffix) lehnt NUR (s0:0, s1:0) ab; die Adressen selbst sind verschieden
W('y01-cross-collision.mpd', [], vset([X, V]) + aset([X, A], tpl='$Number$.m4s'))
# y02: 64 vollständige Projektionen (m:2 × s0:4 × s1:8); y03: 70 (m:2 × s0:5 × s1:7)
M2 = ['https://m0.example/', 'https://m1.example/']
W('y02-64-projections.mpd', M2, vset(['v%d/' % i for i in range(4)]) + aset(['a%d/' % i for i in range(8)]))
W('y03-70-projections.mpd', M2, vset(['v%d/' % i for i in range(5)]) + aset(['a%d/' % i for i in range(7)]))
# (y04 entfällt: keine Basis auf MPD-Ebene gefunden, die NUR projektionsabhängig abgelehnt wird – geprüft wurden http, Query,
#  Port, data:, Fragment; „FIRST abgelehnt, andere zulässig“ deckt y01 ab: FIRST = s0:0;s1:0 = track-collision)
# y05: startNumber nahe 2^53
W('y05-startnumber-2p53.mpd', [], vset([], sn='9007199254740985') + aset([]))
# y06: HEVC (ausgeschlossen) und AVC (zugelassen) mit identischer Vorlage – gleiche Adressen
W('y06-excluded-overlap.mpd', [], '<AdaptationSet contentType="video"><SegmentTemplate timescale="1" initialization="vi.mp4" media="v-$Number$.m4s" startNumber="1" duration="4"/>'
  '<Representation id="h" mimeType="video/mp4" codecs="hvc1.1.6.L93.B0" bandwidth="300000" width="640" height="360"/>'
  '<Representation id="v" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="320000" width="640" height="360"/></AdaptationSet>' + aset([]))
# y07: Darstellungsebene (r0, r1 je 2 BaseURL) und Ton-Set (2 BaseURL); Präfix-Kollision je nach Kombination
W('y07-rep-level-collision.mpd', [], '<AdaptationSet contentType="video"><SegmentTemplate timescale="1" initialization="$RepresentationID$-i.mp4" media="v-$Number$.m4s" startNumber="1" duration="4"/>'
  '<Representation id="v0" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="320000" width="640" height="360">%s</Representation>'
  '<Representation id="v1" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="640000" width="960" height="540">%s</Representation></AdaptationSet>' % (B([X, V]), B([V, X]))
  + aset([X, A]))
# y08: Schlüssel nur aus einer ABGELEHNTEN Projektion: Video-Set [x/, v/], Ton-Set eine Basis x/ mit Vorlage $Number$ –
#      s0:0 kollidiert (Präfix x/ ⊂ x/v-), s0:1 zulässig; 0|s0:0 darf nie zugelassen werden (Mutation P7a)
W('y08-key-only-in-rejected.mpd', [], vset([X, V]) + aset([X], tpl='$Number$.m4s'))
print('ok')
