"""Isolated old-DB migration, live HTTP workflow and scoring-to-weight boundaries."""
import contextlib, copy, http.cookiejar, json, pathlib, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server, mining_guide as guide
checks=[]
def check(name,value):
    checks.append({'check':name,'passed':bool(value)})
    assert value,name
def result(sold=100,cost=100):return {'complete':True,'violations':[],'soldTotal':sold,'demandTotal':100,'fillRate':sold/100,'totalCost':cost}
def sample(i,sold=100,cost=100):return {'id':i,'label':i,'result':result(sold,cost)}
w=guide.weight_preview([sample('at95',95,100),sample('cheap94',94,1)])
check('95% inclusive, cheap 94% is zero',w['rows'][0]['weight']==1 and w['rows'][1]['weight']==0)
w=guide.weight_preview([sample('zero1',100,0),sample('zero2',100,0),sample('positive',100,1)])
check('zero-cost eligible tie divides without infinity',[r['weight'] for r in w['rows']]==[.5,.5,0] and w['mode']=='zero-cost-tie')
w=guide.weight_preview([sample('failed',90,1),sample('badcost',100,float('nan'))])
check('no eligible means no weights and invalid cost degrades',w['sum']==0 and w['mode']=='no-eligible' and w['rows'][1]['cost'] is None)
w=guide.weight_preview([sample('a',100,100),sample('b',100,200)])
check('inverse cost ratio normalized',abs(w['rows'][0]['weight']-2/3)<1e-12)
check('receipt digest survives browser numeric JSON normalization',guide.digest({'fill':1.0,'weights':[0.0,.5]})==guide.digest({'fill':1,'weights':[0,.5]}))
def snapshot(path):
    with contextlib.closing(sqlite3.connect(path)) as c:return {'runs':c.execute('SELECT * FROM runs ORDER BY id').fetchall(),'orders':c.execute('SELECT * FROM orders ORDER BY run_id,day').fetchall()}
backup=sorted((ROOT/'data/backups').glob('mining-guide-*/before.sqlite3'))[-1];old=snapshot(backup)
with tempfile.TemporaryDirectory(prefix='xiaoman-guide-test-') as temp:
    db=pathlib.Path(temp)/'isolated.sqlite3'
    with contextlib.closing(sqlite3.connect(backup)) as src,contextlib.closing(sqlite3.connect(db)) as dst:src.backup(dst)
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    class Client:
        def __init__(self):self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def call(self,path,body=None):
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
            try:
                with self.opener.open(req,timeout=8) as r:return r.status,json.load(r)
            except urllib.error.HTTPError as e:return e.code,json.load(e)
    proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port),'--db',str(db)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/state',timeout=.2).close();break
            except OSError:time.sleep(.05)
        check('guide table migration keeps 13 old runs and 182 orders',snapshot(db)==old)
        a,b=Client(),Client();a.call('/api/state')
        status,pub=a.call('/api/guide/publish',{'scenarioId':'fresh-01','params':{'threshold':0}});task=pub['task'];tid=task['id']
        check('Owner publishes fixed actual source and original rules',status==201 and task['snapshot']['params']==server.P and task['snapshot']['scenarioHash']==server.SCENARIO_HASH)
        check('Owner task has no future demands',not any(k in json.dumps(task) for k in ['sale_amount','"rows"','sourceRows']))
        check('published card refresh resumes',a.call('/api/guide')[1]['task']['id']==tid)
        check('foreign browser cannot join task',b.call('/api/guide/join',{'taskId':tid})[0]==403)
        with contextlib.closing(sqlite3.connect(db)) as c:
            try:c.execute('UPDATE guide_tasks SET scenario_id=? WHERE id=?',('fresh-03',tid));check('published immutable',False)
            except sqlite3.IntegrityError:check('published immutable',True)
        code,joined=a.call('/api/guide/join',{'taskId':tid,'nickname':'隔离训练'});rid=joined['session']['id']
        check('Miner uses local identity and saved run',code==200 and joined['task']['progress']['identity'].startswith('local-miner-') and joined['session']['guide']['id']==tid)
        check('join retry is idempotent',a.call('/api/guide/join',{'taskId':tid})[1]['session']['id']==rid)
        check('cannot replay future',a.call('/api/guide/replay',{'taskId':tid})[0]==400)
        check('cannot allocate before replay',a.call('/api/guide/weights',{'taskId':tid})[0]==400)
        for day in range(1,15):
            code,day_result=a.call('/api/order',{'day':day,'qty':19 if day<=12 else 0,'scenarioId':'fresh-01','runId':rid})
            check('actual persisted training order day '+str(day),code==200 and day_result['session']['submitted']==day)
        check('14 day training passed without score changes',day_result['session']['passed'] and day_result['session']['totalCost']==899.8)
        task=a.call('/api/guide/replay',{'taskId':tid})[1]['task'];receipt=task['receipt']
        check('Validator independently replays persisted orders',receipt['samples'][0]['result']==server.replay([19]*12+[0,0],True) and receipt['storedResultMatches'])
        check('cheaper low fulfillment actually excluded',bool(receipt['cheaperExcluded']) and all(x['weight']==0 for x in receipt['weights']['rows'] if not x['eligible']))
        check('weight row tied to Miner identity',receipt['weights']['rows'][0]['identity']==task['progress']['identity'])
        check('proof digest binds actual replay',receipt['receiptHash']==guide.digest({k:v for k,v in receipt.items() if k!='receiptHash'}))
        check('no shortcut to complete',a.call('/api/guide/complete',{'taskId':tid})[0]==400)
        task=a.call('/api/guide/weights',{'taskId':tid})[1]['task']
        check('cycle must elapse',a.call('/api/guide/complete',{'taskId':tid})[0]==409)
        time.sleep(3.1)
        code,done=a.call('/api/guide/complete',{'taskId':tid});task=done['task'];points=task['receipt']['learningSettlement']
        check('learning cycle awards only illustration points',code==200 and sum(r['points'] for r in points['rows'])==100 and not points['chainSubmitted'])
        check('failed identities receive zero points',all(points['rows'][i]['points']==0 for i,x in enumerate(task['receipt']['weights']['rows']) if not x['eligible']))
        again=a.call('/api/guide/replay',{'taskId':tid})[1]['task']
        check('repeat replay retains completed learning evidence',again['progress']['completed']==task['progress']['completed'] and again['receipt']['learningSettlement']==points)
        report=a.call('/api/report/'+rid)[1]
        check('classic JSON report links completed training',report['guide']['id']==tid and report['guide']['progress']['completed'] and report['result']==server.replay([19]*12+[0,0],True))
        check('refresh restores role progress',a.call('/api/state')[1]['session']['guide']['progress']['completed']==task['progress']['completed'])
        tid2=a.call('/api/guide/publish',{'scenarioId':'fresh-03'})[1]['task']['id'];a.call('/api/guide/join',{'taskId':tid2,'nickname':'隔离失败训练'})
        for d in range(1,15):a.call('/api/order',{'day':d,'qty':0})
        fail=a.call('/api/guide/replay',{'taskId':tid2})[1]['task']['receipt']
        check('real fresh03 no eligible previews no distributable weights',fail['weights']['mode']=='no-eligible' and fail['weights']['sum']==0)
        check('old report remains available after guide changes product',a.call('/api/report/'+rid)[0]==200)
        for sid in server.SCENARIOS:
            board=a.call('/api/state?scenario='+sid)[1]['leaderboard']
            check(sid+' board remains isolated',all(x['scenarioId']==sid for x in board))
        after=snapshot(db);ids={r[0] for r in old['runs']}
        check('old records and results completely retained',{'runs':[r for r in after['runs'] if r[0] in ids],'orders':[r for r in after['orders'] if r[0] in ids]}==old)
    finally:proc.terminate();proc.wait(timeout=8);proc.stderr.close()
out={'passed':len(checks),'checks':checks,'backupUsed':str(backup),'oldRuns':len(old['runs']),'oldOrders':len(old['orders'])}
(ROOT/'evidence/mining-guide/api-validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'passed':len(checks),'oldRuns':len(old['runs']),'oldOrders':len(old['orders'])}))
