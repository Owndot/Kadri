"""gegenkorrektur.py <Kopie von dist/chrome/content.js>: Ursachenprobe in einer Wegwerfkopie, KEIN Aenderungsvorschlag im Wortlaut."""
import sys
p=sys.argv[1]; s=open(p).read()
for a,b in (("opt.docKey || (() => location.href.split('#')[0]);","opt.docKey || (() => String(performance.timeOrigin));"),
  ("if (st.mode === 'own' && st.playbackCurrent && !st.playbackCurrent()) return;","if (st.mode === 'own' && st.playbackCurrent && !st.playbackCurrent()) { try { if (typeof st.origMuted === 'boolean' && o && o.muted && !st.origMuted) o.muted = false; } catch (e) {} return; }")):
    assert s.count(a)==1; s=s.replace(a,b)
open(p,'w').write(s)
