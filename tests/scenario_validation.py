"""Scenario migration/regression on an old-DB copy; never mutate the delivery DB."""
import contextlib,datetime,decimal,gc,hashlib,http.cookiejar,json,pathlib,socket,sqlite3,subprocess,sys,tempfile,time,urllib.error,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import server
OUT=ROOT/'evidence/pixel-upgrade';OUT.mkdir(exist_ok=True);checks=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append({'check':name,'passed':True})
def copy_db(src,dst):
    with contextlib.closing(sqlite3.connect(src)) as a,contextlib.closing(sqlite3.connect(dst)) as b:a.backup(b)
def snapshot(db,ids=None):
    with contextlib.closing(sqlite3.connect(db)) as c:
        runs=c.execute('SELECT id,nickname,kind,scenario,created,completed,result FROM runs ORDER BY id').fetchall();orders=c.execute('SELECT * FROM orders ORDER BY run_id,day').fetchall()
        if ids:runs=[r for r in runs if r[0] in ids];orders=[r for r in orders if r[0] in ids]
        return {'runs':runs,'orders':orders}
class Client:
    def __init__(self,run=None):
        self.jar=http.cookiejar.CookieJar();self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar));self.run=run
    def call(self,path,body=None):
        headers={'Content-Type':'application/json'}
        if self.run:headers['Cookie']='run='+self.run
        request=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
        try:
            with self.opener.open(request,timeout=10) as response:return response.status,json.load(response)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
base=f'http://127.0.0.1:{port}';backup=sorted((ROOT/'data/backups').glob('pixel-upgrade-*/game-before.sqlite3'))[-1];old=snapshot(backup);old_ids={r[0] for r in old['runs']}
with tempfile.TemporaryDirectory(prefix='xiaoman-scenario-regression-') as temp:
    db=pathlib.Path(temp)/'isolated.sqlite3';copy_db(backup,db);server.DB=str(db);server.init_db();gc.collect()
    check('old rows and orders preserved byte-for-byte semantically',snapshot(db,old_ids)==old)
    check('migration created a safe SQLite backup',len(list((db.parent/'backups').glob('*.sqlite3')))==1)
    server.init_db();gc.collect();check('migration is idempotent',snapshot(db,old_ids)==old)
    unknown=pathlib.Path(temp)/'unknown.sqlite3';copy_db(backup,unknown)
    with contextlib.closing(sqlite3.connect(unknown)) as u:
        u.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?)',('unknown-test','QA','player','0'*64,'2026-01-01',None,None));u.commit()
    server.DB=str(unknown)
    try:server.init_db();check('unknown historical trajectory refuses silent remapping',False)
    except RuntimeError:check('unknown historical trajectory refuses silent remapping',True)
    check('unknown trajectory record remains preserved',any(r[0]=='unknown-test' for r in snapshot(unknown)['runs']))
    server.DB=str(db);gc.collect()
    with contextlib.closing(server.connect()) as c:
        check('database integrity after migration',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
        check('six baseline runs, exactly two per scenario',c.execute("SELECT COUNT(*) FROM runs WHERE kind='baseline'").fetchone()[0]==6)
    # Independent source provenance for all retained rows, including both new SKUs.
    pages=[]
    for f in ['source-pages.json','source-pages-extra.json']:pages+=json.loads((ROOT/'data'/f).read_text(encoding='utf8'))
    source={i['row_idx']:i['row'] for p in pages for i in p['payload']['rows']};provenance=[]
    for sid,meta in server.SCENARIOS.items():
        check(sid+' same anonymous SKU and store',all(r['product_id']==meta['product'] and r['store_id']==meta['store'] for r in meta['rows']))
        check(sid+' exact ROUND_HALF_UP conversion',all(r['units']==int((decimal.Decimal(str(r['sale_amount']))*100).quantize(decimal.Decimal(1),rounding=decimal.ROUND_HALF_UP)) for r in meta['rows']))
        for i,row in enumerate(meta['rows']):
            check(sid+' raw source row '+str(i+1),{k:v for k,v in row.items() if k not in ['row_idx','units']}==source[row['row_idx']])
            check(sid+' in-stock and date continuity '+str(i+1),row['stock_hour6_22_cnt']==0 and not any(row['hours_stock_status'][6:22]) and (not i or (datetime.date.fromisoformat(row['dt'])-datetime.date.fromisoformat(meta['rows'][i-1]['dt'])).days==1))
        provenance.append({'scenarioId':sid,'sku':meta['product'],'store':meta['store'],'start':meta['start'],'end':meta['end'],'source':meta['source'],'license':meta['license'],'rowIndices':[r['row_idx'] for r in meta['rows']],'sha256':server.HASHES[sid]})
    check('three different anonymous SKUs',len({m['product'] for m in server.SCENARIOS.values()})==3)
    check('three different actual demand trajectories',len({tuple(r['units'] for r in m['rows'][7:]) for m in server.SCENARIOS.values()})==3)
    check('fresh-01 hash unchanged for chain artifacts',server.SCENARIO_HASH=='5db7601c73e3fef6f968265b0acaef7addfae6cdbee52ee65f1f457ae8bd3fe5')
    chain=json.loads((ROOT/'evidence/chain/application-round.json').read_text(encoding='utf8'))
    for miner in chain['miners']:check('signed chain replay compatibility '+miner['role'],server.replay(miner['orders'],True)==miner['result'])
    for name in ['player-pass-report.json','player-fail-report.json']:
        p=ROOT/'evidence'/name;r=json.loads(p.read_text(encoding='utf8'));check('legacy offline report compatible '+name,server.replay([x['order'] for x in r['result']['rows']],True)==r['result'])
    def boot():
        p=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port),'--db',str(db)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/state',timeout=.2).close();return p
            except Exception:time.sleep(.05)
        raise RuntimeError('isolated server failed to start')
    process=boot()
    try:
        legacy_run=next(r for r in old['runs'] if r[2]=='player' and r[5]);legacy=Client(legacy_run[0]);st=legacy.call('/api/state')[1]
        check('old cookie resumes completed original scenario',st['session']['id']==legacy_run[0] and st['session']['scenarioId']=='fresh-01' and st['session']['complete'])
        check('old report route still opens original report',legacy.call('/api/report/'+legacy_run[0])[0]==200)
        c=Client();initial=c.call('/api/state')[1]
        check('catalog exposes three selectable public scenarios',len(initial['scenarios'])==3)
        check('catalog hides all future demand rows',all('rows' not in m and len(m['history'])==7 for m in initial['scenarios']))
        boards={sid:c.call('/api/state?scenario='+sid)[1]['leaderboard'] for sid in server.SCENARIOS}
        check('leaderboards grouped by scenario',all(all(r['scenarioId']==sid for r in rows) for sid,rows in boards.items()))
        check('no leaderboard ID crosses scenarios',len(set(r['id'] for rows in boards.values() for r in rows))==sum(len(rows) for rows in boards.values()))
        check('new scenario full report not revealed before completion',c.call('/api/report/'+boards['fresh-02'][0]['id'])[0]==403)
        check('unknown scenario rejected',c.call('/api/start',{'nickname':'QA','scenarioId':'fake'})[0]==400)
        for sid in ['fresh-02','fresh-03']:
            _,started=c.call('/api/start',{'nickname':'QA '+sid,'scenarioId':sid});rid=started['session']['id']
            check(sid+' locks correct scene and source hash',started['session']['scenarioId']==sid and started['session']['scenarioHash']==server.HASHES[sid])
            check(sid+' rejects cross-scenario order',c.call('/api/order',{'day':1,'qty':65,'scenarioId':'fresh-01'})[0]==409)
            check(sid+' rejects stale run order',c.call('/api/order',{'day':1,'qty':65,'scenarioId':sid,'runId':'another-run'})[0]==409)
            for day in range(1,15):
                qty=(65 if sid=='fresh-02' else 35) if day<=12 else 0
                status,data=c.call('/api/order',{'day':day,'qty':qty,'scenarioId':sid,'runId':rid})
                check(sid+' actual isolated day '+str(day),status==200 and len(data['session']['rows'])==day and data['session']['scenarioId']==sid)
                if day==4:
                    before=c.call('/api/state')[1]['session'];process.terminate();process.wait(timeout=5);process=boot();after=c.call('/api/state')[1]
                    check(sid+' server restart preserves locked scene and progress',before==after['session'] and after['meta']['id']==sid)
            complete=c.call('/api/state')[1];receipt=c.call('/api/report/'+rid)[1]
            check(sid+' report uses exactly its own demand trajectory',receipt['result']==server.replay([r['order'] for r in receipt['result']['rows']],True,sid) and receipt['scenarioId']==sid and receipt['scenarioHash']==server.HASHES[sid])
            check(sid+' source rows and interval correct',receipt['sourceRows'][0]['dt']==server.SCENARIOS[sid]['start'] and receipt['sourceRows'][-1]['dt']==server.SCENARIOS[sid]['end'])
            rank=next(r for r in complete['leaderboard'] if r['id']==rid)
            check(sid+' visible ranking metrics equal replay',rank['passed']==receipt['result']['passed'] and rank['totalCost']==receipt['result']['totalCost'] and rank['fillRate']==receipt['result']['fillRate'])
            (OUT/(sid+'-isolated-report.json')).write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
            if sid=='fresh-02':first_id=rid
        check('own earlier scenario report stays unlocked after switching',c.call('/api/report/'+first_id)[0]==200)
        check('other scenario report remains hidden if never completed',c.call('/api/report/'+boards['fresh-01'][0]['id'])[0]==403)
        status,resumed=c.call('/api/resume',{'runId':first_id});check('resume returns saved scene rather than current selection',status==200 and resumed['meta']['id']=='fresh-02' and resumed['session']['id']==first_id)
        check('foreign public leaderboard run cannot be resumed',c.call('/api/resume',{'runId':legacy_run[0]})[0]==403)
        # Legacy start and order fields stay optional, defaulting to fresh-01.
        l=Client();start=l.call('/api/start',{'nickname':'LEGACY API'})[1];check('legacy start defaults fresh-01',start['session']['scenarioId']=='fresh-01')
        check('legacy order without scenario fields still works',l.call('/api/order',{'day':1,'qty':10})[0]==200)
        check('static data and scenario files stay private',c.call('/data/scenarios/fresh-02.json')[0]==404)
        check('all old rows remain after multi-scene traffic',snapshot(db,old_ids)==old)
    finally:
        process.terminate();process.wait(timeout=5)
    gc.collect()
(OUT/'scenario-validation.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'oldRunsPreserved':len(old['runs']),'oldOrdersPreserved':len(old['orders']),'productionDatabaseTouched':False,'testDatabase':'temporary copy removed after tests','provenance':provenance},ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'passed':len(checks),'oldRunsPreserved':len(old['runs']),'oldOrdersPreserved':len(old['orders']),'report':'evidence/pixel-upgrade/scenario-validation.json'}))
