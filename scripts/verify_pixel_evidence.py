"""Read-only audit of live browser receipts, animation evidence and retained SQLite rows."""
import contextlib, json, pathlib, sqlite3, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import server

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT/'evidence/pixel-upgrade'
def read(name): return json.loads((OUT/name).read_text(encoding='utf-8-sig'))
checks=[]
def check(label, value):
    checks.append({'check':label, 'passed':bool(value)})
    assert value, label
old=json.loads((ROOT/'data/backups/pixel-upgrade-20261213-135925/snapshot.json').read_text(encoding='utf8'))
with contextlib.closing(sqlite3.connect('file:'+str(ROOT/'data/game.sqlite3')+'?mode=ro',uri=True)) as c:
    c.row_factory=sqlite3.Row
    check('live SQLite integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
    old_ids={r[0] for r in old['runs']}
    kept=[list(r) for r in c.execute('SELECT id,nickname,kind,scenario,created,completed,result FROM runs ORDER BY id') if r[0] in old_ids]
    kept_orders=[list(r) for r in c.execute('SELECT * FROM orders ORDER BY run_id,day') if r[0] in old_ids]
    check('all six original runs remain unchanged',kept==old['runs'])
    check('all 84 original orders remain unchanged',kept_orders==old['orders'])
    results=[]
    for file in ['browser-milk-report.json','browser-tomato-report.json']:
        receipt=read(file);sid=receipt['scenarioId'];r=receipt['result']
        records=list(c.execute('SELECT * FROM runs WHERE nickname=? AND scenario_id=?',(receipt['nickname'],sid)))
        check(sid+' exactly one actual browser player',len(records)==1 and records[0]['kind']=='player')
        run=records[0];orders=[x[0] for x in c.execute('SELECT qty FROM orders WHERE run_id=? ORDER BY day',(run['id'],))]
        replay=server.replay(orders,True,sid)
        check(sid+' persisted 14 browser orders match downloaded receipt',len(orders)==14 and replay==r and json.loads(run['result'])==r)
        board=server.board(c,sid);item=next(x for x in board if x['id']==run['id'])
        check(sid+' board agrees with independent replay',item['totalCost']==r['totalCost'] and item['passed']==r['passed'] and item['fillRate']==r['fillRate'])
        check(sid+' leaderboard contains only that scenario',all(x['scenarioId']==sid for x in board))
        check(sid+' two baselines actually use this trajectory',sum(x['kind']=='baseline' for x in board)==2)
        results.append({'id':run['id'],'nickname':receipt['nickname'],'scenarioId':sid,'sold':r['soldTotal'],'demand':r['demandTotal'],'lost':r['lostTotal'],'fillRate':r['fillRate'],'costs':r['costs'],'totalCost':r['totalCost'],'passed':r['passed'],'rank':item['rank']})
    check('refresh preserved exact scene, identity, rows and inventory',read('refresh-before.json')==read('refresh-after.json'))
    all_events=read('all-browser-animation-events.json')
    event_count=0
    for e in all_events:
        runid=e['id'].rsplit(':',1)[0]
        run=c.execute('SELECT scenario_id FROM runs WHERE id=?',(runid,)).fetchone()
        orders=[x[0] for x in c.execute('SELECT qty FROM orders WHERE run_id=? ORDER BY day',(runid,))]
        row=server.replay(orders,True,run['scenario_id'])['rows'][e['day']-1]
        check('animation actual event '+e['id'],e['scenarioId']==run['scenario_id'] and all(e[k]==row[k] for k in ['day','arrival','sold','lost','opening']) and e['endingStock']==row['stock'])
        event_count+=1
    arrivals=[e for e in all_events if e['arrival'] and len({f['truckX'] for f in e['frames']})>1]
    check('actual arrival visibly moves truck',bool(arrivals))
    check('actual sale visibly changes shelf and customer',any(e['sold'] and len({f['graphicStock'] for f in e['frames']})>1 and len({f['customerX'] for f in e['frames']})>1 for e in all_events))
    check('actual stockout produces empty shelf',any(e['lost'] and e['frames'][-1]['graphicStock']==0 and e['frames'][-1]['packs']==0 for e in all_events))
    reduced=read('reduced-motion.json')
    check('reduced motion uses only one final frame',reduced['setting']=='1' and reduced['event']['reducedMotion'] and len(reduced['event']['frames'])==1 and reduced['event']['frames'][0]['progress']==1)
    for filename in ['mobile-first-fold.json','mobile-order-first-fold.json']:
        v=read(filename)
        check(filename+' 390px no horizontal overflow, primary fully visible',v['width']==390 and not v['overflow'] and v['scrollY']==0 and v['button']['bottom']<=v['height'])
    milk=read('milk-ranking.json');milk_result=next(x for x in results if x['scenarioId']=='fresh-02')
    check('visible milk rank and cost match SQLite replay',milk['scene']=='fresh-02' and ('第 '+str(milk_result['rank'])+' 名') in milk['text'] and '2,290.00' in milk['text'])
    tomato=read('tomato-ranking-ui.json')
    check('visible tomato leaderboard excludes milk players',tomato['scene']=='fresh-03' and '像素番茄店长' in tomato['text'] and '像素牛奶店长' not in tomato['text'])
    legacy=read('old-report-cross-scene-ui.json')
    check('legacy report opens while active scene is milk',legacy['activeScene']=='fresh-02' and legacy['report']['scenarioId']=='fresh-01' and legacy['report']['result']==server.replay([x['order'] for x in legacy['report']['result']['rows']],True))
    restored=read('old-resumed-ui.json')
    check('legacy 14-day game resumes with original scenario',restored['scenario']=='fresh-01' and restored['submitted']==14 and restored['session'] in old_ids)
summary={'passed':len(checks),'checks':checks,'oldRunsPreserved':len(kept),'oldOrdersPreserved':len(kept_orders),'actualBrowserRuns':results,'animationEventsCompared':event_count}
(OUT/'live-browser-verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(summary,ensure_ascii=False))
