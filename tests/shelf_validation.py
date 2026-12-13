"""Three-shelf constraints/FIFO plus full isolated HTTP league; retain all old tables."""
import contextlib,copy,http.cookiejar,json,pathlib,socket,sqlite3,subprocess,sys,tempfile,time,types,urllib.request,urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,shelf_game as g,mining_guide as guide
OUT=ROOT/'evidence/three-shelf';checks=[]
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)});assert ok,name
fake=types.SimpleNamespace(SCENARIOS={sid:{'rows':[{'units':0,'dt':'unit-test'} for _ in range(21)]} for sid in g.IDS},scenario_spec=lambda sid:(None,None,None,{'initial':10},None))
fake.SCENARIOS['fresh-01']['rows'][9]['units']=12;fake.SCENARIOS['fresh-02']['rows'][8]['units']=8
d=[g.empty_decision() for _ in range(6)];d[0]['fresh-01']={'qty':6,'shipping':'normal'};d[0]['fresh-02']={'qty':7,'shipping':'express'};r=g.replay(fake,d)
check('normal arrives D+2 and express D+1',r['rows'][2]['shelves']['fresh-01']['arrival']==6 and r['rows'][1]['shelves']['fresh-02']['arrival']==7 and r['rows'][0]['shelves']['fresh-01']['arrival']==0)
check('FIFO consumes old initial batch before new',r['rows'][2]['shelves']['fresh-01']['batches']==[{'qty':4,'born':2,'expires':4}])
check('expiry day remains sellable then spoils',r['rows'][2]['shelves']['fresh-03']['spoilage']==10 and r['rows'][4]['shelves']['fresh-01']['spoilage']==4)
check('milk five-day batches expire separately',r['rows'][4]['shelves']['fresh-02']['spoilage']==2 and r['rows'][5]['shelves']['fresh-02']['spoilage']==7)
initial=g.replay(server,[])
for label,decision in [('normal capacity',{sid:{'qty':90,'shipping':'normal'} for sid in g.IDS}),('express capacity',{sid:{'qty':60,'shipping':'express'} for sid in g.IDS}),('shared space',{'fresh-01':{'qty':200,'shipping':'normal'},'fresh-02':{'qty':100,'shipping':'express'},'fresh-03':{'qty':0,'shipping':'normal'}})]:check(label+' enforced',bool(g.quote(initial,decision)['errors']))
x=g.empty_decision();x['fresh-01']['qty']=1;check('working cash enforced',bool(g.quote({**initial,'cash':1},x)['errors']))
for qty in [-1,1.2,True,201]:
    x=g.empty_decision();x['fresh-01']['qty']=qty
    try:g.normalize(x);check('reject invalid qty '+str(qty),False)
    except ValueError:check('reject invalid qty '+str(qty),True)
strategies={}
for kind in ['daily','buffer']:
    d=[]
    for day in range(14):d.append(g.policy(server,d,kind,3))
    r=g.replay(server,d,True);strategies[kind]={'decisions':d,'result':r}
    for row in r['rows']:
        check(kind+' D'+str(row['day'])+' quantity conservation',all(x['opening']+x['arrival']-x['sold']-x['spoilage']==x['stock'] and x['sold']+x['lost']==x['demand'] for x in row['shelves'].values()))
        expected={sid:sum(x[sid]['qty'] for i,x in enumerate(d[:row['day']]) if i+g.RULES[x[sid]['shipping']]['lead']==row['day']-1) for sid in g.IDS}
        check(kind+' D'+str(row['day'])+' independent arrival schedule',all(row['shelves'][sid]['arrival']==expected[sid] for sid in g.IDS))
    spending=sum(sum(row['costs'][k] for k in ['purchase','normal','express']) for row in r['rows'])
    check(kind+' working capital exactly conserved',round(g.RULES['cash']-sum(g.initial(server).values())*2-spending+r['soldTotal']*4,2)==r['cash'])
    check(kind+' costs and terminal in-transit included',r['totalCost']==round(sum(r['costs'].values()),2) and r['costs']['terminal']==(sum(sum(b['qty'] for b in x) for x in r['batches'].values())+sum(p['qty'] for p in r['pipeline']))*.5)
check('real same-window baseline wins each SKU',strategies['buffer']['result']['passed'] and all(t['fillRate']==1 for t in strategies['buffer']['result']['totals'].values()))
check('mixed baseline actually uses both delivery types',all(any(x['qty'] and x['shipping']==m for d in strategies['buffer']['decisions'] for x in d.values()) for m in ['normal','express']))
check('cheaper ordinary policy fails a per-product gate',not strategies['daily']['result']['passed'] and strategies['daily']['result']['totalCost']<strategies['buffer']['result']['totalCost'])
d=[]
for day in range(14):d.append(g.policy(server,d,'buffer',2.5))
r=g.replay(server,d,True)
check('per-SKU failure cannot hide behind aggregate >95%',r['soldTotal']*100>=r['demandTotal']*95 and not r['passed'] and guide.weight_preview([{'id':'test','label':'test','result':g.weight_result(r)}])['sum']==0)
for day in [0,5]:
    partial=strategies['buffer']['decisions'][:day];before=g.policy(server,partial,'buffer',3);saved=copy.deepcopy(server.SCENARIOS)
    for sid in g.IDS:
        for row in server.SCENARIOS[sid]['rows'][7+day:]:row['units']=99999
    check('recommendation never reads future D'+str(day+1),g.policy(server,partial,'buffer',3)==before)
    server.SCENARIOS.clear();server.SCENARIOS.update(saved)
def snapshot(db):
    with contextlib.closing(sqlite3.connect(db)) as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {name:sorted(c.execute('SELECT * FROM '+name).fetchall(),key=repr) for name in tables}
backup=sorted((ROOT/'data/backups').glob('three-shelf-*/before.sqlite3'))[-1];old=snapshot(backup)
with tempfile.TemporaryDirectory(prefix='xiaoman-shelf-test-') as folder:
    db=pathlib.Path(folder)/'isolated.sqlite3'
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
    proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--db',str(db),'--port',str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/shelf/state',timeout=.2).close();break
            except OSError:time.sleep(.05)
        after=snapshot(db);check('all existing classic/guide tables preserved on copy migration',all(after[k]==v for k,v in old.items()))
        a,b=Client(),Client();original=a.call('/api/start',{'nickname':'隔离经典','scenarioId':'fresh-02'})[1]['session']['id']
        state=a.call('/api/shelf/start',{'nickname':'隔离三货架'})[1];rid=state['session']['id'];h=state['meta']['challenge']['hash']
        check('classic and advanced cookies are separate',a.call('/api/state')[1]['session']['id']==original and rid!=original)
        check('new league sources and alignment explicit',len(state['meta']['products'])==3 and '不是原始同一时段' in state['meta']['challenge']['alignment'])
        check('unfinished metadata has only seven known historical days',all(len(x['history'])==7 and 'rows' not in x for x in state['meta']['products']) and not state['session']['rows'])
        check('foreign browser cannot resume',b.call('/api/shelf/resume',{'runId':rid})[0]==403)
        check('cannot reveal report before completion',a.call('/api/shelf/report/'+state['leaderboard'][0]['id'])[0]==403)
        check('cannot validate early',a.call('/api/shelf/replay',{'runId':rid})[0]==400)
        check('challenge version locked',a.call('/api/shelf/order',{'runId':rid,'challengeHash':'wrong','day':1,'decision':g.empty_decision()})[0]==409)
        q=a.call('/api/shelf/quote',{'runId':rid,'decision':state['session']['plan']})[1]
        check('quote does not reveal demand or advance day','demand' not in json.dumps(q) and a.call('/api/shelf/state')[1]['session']['submitted']==0)
        for day in range(1,15):
            plan=state['session']['plan'];status,state=a.call('/api/shelf/order',{'runId':rid,'challengeHash':h,'day':day,'decision':plan})
            check('actual compound decision D'+str(day),status==200 and state['session']['submitted']==day and state['session']['phase']=='night')
            check('double order / missing close rejected D'+str(day),a.call('/api/shelf/order',{'day':day+1,'decision':g.empty_decision()})[0]==409)
            if day==5:check('refresh restores batch/pipeline/cash and night phase',a.call('/api/shelf/state')[1]['session']==state['session'])
            if day<14:state=a.call('/api/shelf/continue',{'runId':rid})[1]
        check('whole actual HTTP league wins',state['session']['passed'] and state['session']['totalCost']==strategies['buffer']['result']['totalCost'])
        state=a.call('/api/shelf/replay',{'runId':rid})[1];t=state['session']['training'];receipt=t['receipt']
        check('Validator actually replays exact stored compound decisions',receipt['result']==strategies['buffer']['result'] and receipt['storedResultMatches'])
        check('receipt frozen hash and digest',receipt['challenge']['hash']==h and receipt['receiptHash']==guide.digest({k:v for k,v in receipt.items() if k!='receiptHash'}))
        check('same rules real baseline gets relative weights',receipt['weights']['mode']=='inverse-cost' and receipt['weights']['sum']==1 and receipt['weights']['rows'][0]['weight']==.5)
        state=a.call('/api/shelf/weights',{'runId':rid})[1];check('cycle enforced',a.call('/api/shelf/settle',{'runId':rid})[0]==409);time.sleep(3.1);state=a.call('/api/shelf/settle',{'runId':rid})[1]
        check('learning illustration preserved and local only',state['session']['training']['points']['rows'][0]['points']==50 and not state['session']['training']['receipt']['chainSubmitted'])
        report=a.call('/api/shelf/report/'+rid)[1];check('full report actual source rows and all costs',len(report['sourceRows'])==3 and len(report['result']['rows'])==14 and report['meta']['rules']==g.RULES)
        (OUT/'isolated-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        for sid in g.IDS:check(sid+' old leaderboard remains separate',all(x['scenarioId']==sid and not x['id'].startswith('shelf-') for x in a.call('/api/state?scenario='+sid)[1]['leaderboard']))
        check('all 17 old classic runs and guide task records retained',all([r for r in snapshot(db)[k] if r in v]==v for k,v in old.items()))
        with contextlib.closing(sqlite3.connect(db)) as c:check('SQLite integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
    finally:proc.terminate();proc.wait(timeout=8);proc.stderr.close()
(OUT/'api-validation.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'backupUsed':str(backup),'oldRuns':len(old['runs']),'oldOrders':len(old['orders']),'baselines':{k:{'totalCost':v['result']['totalCost'],'totals':v['result']['totals'],'passed':v['result']['passed']} for k,v in strategies.items()}},ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'passed':len(checks),'oldRuns':len(old['runs']),'oldOrders':len(old['orders'])}))
