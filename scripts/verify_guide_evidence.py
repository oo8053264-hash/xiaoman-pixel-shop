"""Read-only check: delivered SQLite versus actual Orca browser teaching receipts."""
import contextlib,json,pathlib,sqlite3,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,mining_guide as guide
OUT=ROOT/'evidence/mining-guide';checks=[]
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)})
    assert ok,name
def load(name):return json.loads((OUT/name).read_text(encoding='utf8'))
backup=sorted((ROOT/'data/backups').glob('mining-guide-*/before.sqlite3'))[-1]
with contextlib.closing(sqlite3.connect(backup)) as old,contextlib.closing(sqlite3.connect('file:'+str(ROOT/'data/game.sqlite3')+'?mode=ro',uri=True)) as c:
    c.row_factory=sqlite3.Row
    old_runs=old.execute('SELECT * FROM runs ORDER BY id').fetchall();old_orders=old.execute('SELECT * FROM orders ORDER BY run_id,day').fetchall();ids={r[0] for r in old_runs}
    check('13 prior runs preserved exactly',[tuple(r) for r in c.execute('SELECT * FROM runs ORDER BY id') if r['id'] in ids]==old_runs)
    check('182 prior orders preserved exactly',[tuple(r) for r in c.execute('SELECT * FROM orders ORDER BY run_id,day') if r['run_id'] in ids]==old_orders)
    check('SQLite integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
    summaries=[]
    for name in ['desktop','mobile']:
        t=load(name+'-training.json');r=t['receipt'];sid=r['scenarioId'];p=t['progress']
        check(name+' stored completed teaching progress',guide.for_run(c,p['run_id'])==t and bool(p['completed']))
        check(name+' receipt digest',r['receiptHash']==guide.digest({k:v for k,v in r.items() if k!='receiptHash'}))
        for sample in r['samples']:
            orders=server.orders_for(c,sample['runId']) if sample['runId'] else [0]*14
            check(name+' actual replay '+sample['id'],server.replay(orders,True,sid)==sample['result'])
        check(name+' exact weight formula',guide.weight_preview(r['samples'])==r['weights'])
        check(name+' exact learning illustration',guide.learning_settlement(r['weights'],p['completed'])==r['learningSettlement'])
        check(name+' local only',r['chainSubmitted'] is False and r['weights']['rewardAmount'] is None)
        summaries.append({'taskId':t['id'],'runId':p['run_id'],'identity':p['identity'],'scenarioId':sid,'result':{k:r['samples'][0]['result'][k] for k in ['soldTotal','demandTotal','lostTotal','totalCost','passed']},'weightMode':r['weights']['mode'],'weights':r['weights']['rows'],'points':r['learningSettlement']})
    check('refresh restored exact guide and gameplay state',load('refresh-before.json')==load('refresh-after.json'))
    v=load('mobile-first-fold.json');check('390px main game primary visible and no overflow',v['width']==390 and not v['overflow'] and v['button']['bottom']<=v['height'])
out={'passed':len(checks),'checks':checks,'actual8765BrowserRuns':summaries,'oldRunsPreserved':len(old_runs),'oldOrdersPreserved':len(old_orders)}
(OUT/'live-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'passed':len(checks),'oldRuns':len(old_runs),'oldOrders':len(old_orders)}))
