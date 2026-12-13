"""Read-only audit of the live finished league, isolated failure and real animation frames."""
import contextlib,json,pathlib,sqlite3,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,shelf_game as g,mining_guide as guide
OUT=ROOT/'evidence/three-shelf';checks=[]
def load(name):return json.loads((OUT/(name+'.json')).read_text(encoding='utf8'))
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)});assert ok,name
backup=sorted((ROOT/'data/backups').glob('three-shelf-*/before.sqlite3'))[-1]
with contextlib.closing(sqlite3.connect(backup)) as old,contextlib.closing(sqlite3.connect('file:'+str(ROOT/'data/game.sqlite3')+'?mode=ro',uri=True)) as c:
    c.row_factory=sqlite3.Row
    for table,key in [('runs','id'),('orders','run_id'),('guide_tasks','id')]:
        original=old.execute('SELECT * FROM '+table).fetchall();current=[tuple(r) for r in c.execute('SELECT * FROM '+table)];check('all previous '+table+' unchanged',all(r in current for r in original))
    check('SQLite integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
    s=load('live-session');rid=s['id'];decisions=g.decisions_for(c,rid);r=g.replay(server,decisions,True)
    check('14 actual compound orders persisted',len(decisions)==14 and all(set(x)==set(g.IDS) for x in decisions))
    check('live browser matches independent replay',all(s[k]==v for k,v in r.items()))
    check('all three actual SKU thresholds passed',r['passed'] and all(t['sold']==t['demand'] for t in r['totals'].values()))
    check('real ordinary and express choices used',all(any(x['qty']>0 and x['shipping']==mode for d in decisions for x in d.values()) for mode in ['normal','express']))
    board=g.board(server,c);own=next(x for x in board if x['id']==rid)
    check('visible actual rank matches server','第'+str(own['rank'])+'名' in load('visible-board') and own['totalCost']==r['totalCost'])
    check('own local weights replay-derived',s['training']['receipt']['result']==r and s['training']['receipt']['weights']['rows'][0]['weight']==.5 and not s['training']['receipt']['chainSubmitted'])
    check('learning illustration derived from local weights',s['training']['points']==guide.learning_settlement(s['training']['receipt']['weights'],s['training']['completed']))
    report=load('browser-report');check('downloaded receipt digest',report['receiptHash']==guide.digest({k:v for k,v in report.items() if k not in ['nickname','training','receiptHash']}))
    check('night refresh restores exact inventory, batches, pipeline, cash and version',load('refresh-before')==load('refresh-after'))
    events=load('events-before-refresh')+load('events-after-refresh')
    for event in events:check('actual event D'+str(event['day']),event['id']==rid+':'+str(event['day']) and event['actual']==r['rows'][event['day']-1]['shelves'])
    check('truck visibly moves on actual arrival',any(sum(x['arrival'] for x in e['actual'].values()) and len({f['truckX'] for f in e['frames']})>1 for e in events))
    check('sales visibly reduce shelf groups',any(len({f['graphicStock'][sid] for f in e['frames']})>1 and e['actual'][sid]['sold']>0 for e in events for sid in g.IDS))
    completed=[e for e in events if e['frames'][-1]['p']==1]
    check('completed animation ends at exact server stock',bool(completed) and all(e['frames'][-1]['graphicStock']=={sid:x['stock'] for sid,x in e['actual'].items()} for e in completed))
    check('skip bypassed actual playback without affecting day ledger',next(e for e in events if e['day']==7)['frames'][-1]['p']<1 and load('day-7')==r['rows'][6])
    v=load('mobile-final-order-fold');check('390px first fold fits primary 44px control',v['width']==390 and v['scrollY']==0 and not v['overflow'] and v['button']['height']>=44 and v['button']['bottom']<=v['height'])
    a=load('manual-normal-preview');b=load('manual-express-preview');initial=g.replay(server,[])
    check('ordinary versus express checkout really changes price and lead',a['preview']['total']==g.quote(initial,a['cart'])['total']==43 and b['preview']['total']==g.quote(initial,b['cart'])['total']==64 and g.RULES['normal']['lead']==2 and g.RULES['express']['lead']==1)
    failed=load('isolated-failed-session');fr=g.replay(server,[x['decision'] for x in failed['rows']],True)
    check('isolated actual failed game independently replayed',not fr['passed'] and all(failed[k]==value for k,value in fr.items()))
    loss=load('actual-stockout-row');waste=load('actual-spoilage-row');check('real stockout and spoilage are not invented',loss==fr['rows'][loss['day']-1] and any(x['lost'] for x in loss['shelves'].values()) and waste==fr['rows'][waste['day']-1] and any(x['spoilage'] for x in waste['shelves'].values()))
    reduced=load('reduced-motion-event');check('reduced-motion renders one true final frame',reduced['reducedMotion'] and len(reduced['frames'])==1 and reduced['frames'][0]['p']==1 and reduced['actual']==fr['rows'][reduced['day']-1]['shelves'])
    for event in load('isolated-failure-animation-events'):check('isolated animation actual D'+str(event['day']),event['actual']==fr['rows'][event['day']-1]['shelves'])
    check('classic and guide route remains available',load('classic-regression')['scenarios']==g.IDS)
    check('no browser JavaScript exceptions',not load('browser-errors') and not load('isolated-browser-errors'))
summary={'passed':len(checks),'checks':checks,'real8765Run':{'id':rid,'identity':s['identity'],'rank':own['rank'],'totals':r['totals'],'costs':r['costs'],'totalCost':r['totalCost'],'cash':r['cash'],'ordinaryOrders':sum(x['qty']>0 and x['shipping']=='normal' for d in decisions for x in d.values()),'expressOrders':sum(x['qty']>0 and x['shipping']=='express' for d in decisions for x in d.values())},'isolatedFailure':{'totalCost':fr['totalCost'],'totals':fr['totals']},'animationEvents':len(events)}
(OUT/'live-verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':len(checks),'rank':own['rank'],'cost':r['totalCost']}))
