"""Erweiterungs-Worker über CDP (Seitensitzung, Target.attachToTarget ohne flatten) steuern: Markierung setzen/lesen,
Worker stoppen (Target.closeTarget). Belegt einen echten Neustart: die Markierung fehlt im neuen Worker."""
import json, threading, time
class SW:
    def __init__(self, ctx, pg):
        self.cdp = ctx.new_cdp_session(pg); self.msgs = {}; self.n = 0
        self.cdp.on('Target.receivedMessageFromTarget', lambda e: self._rx(e))
    def _rx(self, e):
        m = json.loads(e['message'])
        if 'id' in m: self.msgs[m['id']] = m
    def targets(self):
        return [t['targetId'] for t in self.cdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'service_worker' and 'background.js' in t['url']]
    def eval(self, expr, secs=5):
        t = self.targets()
        if not t: return ('kein Worker', None)
        sid = self.cdp.send('Target.attachToTarget', {'targetId': t[0], 'flatten': False})['sessionId']
        self.n += 1; i = self.n
        self.cdp.send('Target.sendMessageToTarget', {'sessionId': sid, 'message': json.dumps({'id': i, 'method': 'Runtime.evaluate', 'params': {'expression': expr, 'returnByValue': True}})})
        t0 = time.time()
        while time.time() - t0 < secs and i not in self.msgs: time.sleep(0.05)
        try: self.cdp.send('Target.detachFromTarget', {'sessionId': sid})
        except Exception: pass
        m = self.msgs.get(i)
        return ('ok', m['result']['result'].get('value')) if m and 'result' in m else ('fehler', m)
    def stop(self, secs=10):
        old = self.targets()
        if not old: return False
        self.cdp.send('Target.closeTarget', {'targetId': old[0]})
        t0 = time.time()
        while time.time() - t0 < secs:
            if not self.targets(): return True
            time.sleep(0.1)
        return False
