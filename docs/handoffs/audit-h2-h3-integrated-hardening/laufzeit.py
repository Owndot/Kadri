"""Originale synthetische MPDs, alle Ergebnisse und gesamte synchrone Zeit je Durchlauf."""
import os,sys,json,statistics,socket
from pathlib import Path
assert [n for _,n in socket.if_nameindex()]==['lo']
sys.argv.append('5')
original=Path('docs/handoffs/h2-h3-integrated-hardening/gegenproben/h3_perf_compare.py').read_text()
exec(original[:original.index('with sync_playwright()')])
JS=JS.replace('note: t3 - t0','all: t4-t0, note: t3-t0, gateCode:g.code||""')
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path=os.environ['KADRI_CHROMIUM'],args=['--js-flags=--expose-gc'])
    print(br.version,'ms parse fp index gate bisIndex gesamt maxGesamt | Fehler,Reps,Zeitabbruch,Gate')
    for name,text in [('klein',mk(3,1,1,1,90,False)),CASES[0],CASES[3],CASES[1],CASES[4]]:
        runs={'Basis':[],'Kandidat':[]}
        for i in range(N):
            for label,root in [('Basis',BASE),('Kandidat',END)][::1 if i%2==0 else -1]:
                pg=br.new_page()
                pg.add_script_tag(content=src(root))
                pg.add_script_tag(content=JS)
                pg.evaluate('()=>window.gc()')
                r=pg.evaluate('([t,u])=>window.__p(t,u)',[text,U])
                assert 'error' not in r
                if r['time'] or r['fpErr']=='time-limit': assert r['reps']==0
                runs[label].append(r)
                pg.close()
        for label,rr in runs.items():
            print(name,label,*[round(statistics.median(r[k] for r in rr),1) for k in ['parse','fp','ix','gate','note','all']],
                  round(max(r['all'] for r in rr),1),[(r['fpErr'],r['reps'],r['time'],r['gateCode']) for r in rr],flush=True)
    br.close()
