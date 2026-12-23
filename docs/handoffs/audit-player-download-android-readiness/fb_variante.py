"""test_fbown.py mit VP9/Opus statt VP8, wahlweise mit CORS-Freigabe (GA_ONLY=vp9 | vp9cors | vp8cors). BAU=test."""
import os, common, h2c_ui
from pathlib import Path
s=(Path(common.HERE)/'test_fbown.py').read_text(); L="open(os.environ['GA_LANG']+'/webm/%s','rb').read()"
def r(a,b):
    global s; assert a in s,a; s=s.replace(a,b,1)
r("import time, json, base64","import time, json, base64, os")
if 'vp8' not in os.environ['GA_ONLY']: r("open(WEB + '/clip_mse.webm', 'rb').read()",L%'fb30.webm')
r("open(WEB + '/clip.webm', 'rb').read()",L%'vp9opus.webm')
if 'cors' in os.environ['GA_ONLY']: s=s.replace("'Accept-Ranges': 'bytes'})","'Accept-Ranges': 'bytes', 'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Content-Length'})")
r("    return pg.evaluate('''() => { const r = %s, v","    import h2c_ui as U; print('OBS', (U.kadri(pg).get('vp') or {}).get('c'), flush=True)\n    return pg.evaluate('''() => { const r = %s, v")
exec(compile(s,'test_fbown.py','exec'))
