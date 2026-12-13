"""Isolated real HTTP/security checks; signing dispatcher cannot run with copied DB."""
import contextlib,copy,http.cookiejar,json,pathlib,sqlite3,sys,tempfile,threading,urllib.request,urllib.error,datetime,gc
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,shelf_chain as sc,shelf_game as g
OUT=ROOT/'evidence/web-sn707';OUT.mkdir(exist_ok=True);checks=[]
def check(name,ok):checks.append({'check':name,'passed':bool(ok)});assert ok,name
def contents(c):return {r[0]:c.execute('SELECT * FROM '+r[0]).fetchall() for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
with tempfile.TemporaryDirectory(prefix='xiaoman-web-chain-') as folder:
    db=pathlib.Path(folder)/'copy.sqlite3';server.DB=db
    with contextlib.closing(sqlite3.connect(ROOT/'data/game.sqlite3')) as src,contextlib.closing(sqlite3.connect(db)) as dst:src.backup(dst)
    with contextlib.closing(server.connect()) as c:old=contents(c)
    server.init_db();gc.collect()
    with contextlib.closing(server.connect()) as c:check('additive schema preserves all old rows',all(contents(c)[k]==v for k,v in old.items()))
    public=json.loads((ROOT/'evidence/chain/identities-public.json').read_text());roles=public['roles']
    snapshot={'available':True,'environment':'public-testnet','endpoint':sc.ENDPOINT,'genesis':sc.GENESIS,'netuid':707,'checkedAt':sc.now(),'block':8650623,'identities':{r:{'uid':i,'hotkey':roles[r]['ss58']} for r,i in [('validator',0),('miner_steady',1),('miner_heavy',2)]},'validatorPermit':True,'writeWindow':{'released':False}}
    sc._network=copy.deepcopy(snapshot)
    httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);base='http://127.0.0.1:'+str(httpd.server_address[1]);threading.Thread(target=httpd.serve_forever,daemon=True).start()
    class Client:
        def __init__(self):self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def call(self,path,body=None,origin='same'):
            headers={'Content-Type':'application/json'}
            if origin is not None:headers['Origin']=base if origin=='same' else origin
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
            try:
                with self.opener.open(req,timeout=10) as res:return res.status,json.load(res)
            except urllib.error.HTTPError as e:return e.code,json.load(e)
    try:
        a,b=Client(),Client()
        for origin in [None,'https://example.com']:
            result=a.call('/api/shelf/start',{'nickname':'禁止跨站','networkMode':'sn707'},origin);check('cross/missing origin cannot bind '+str(origin)+' '+str(result),result[0] in [400,403])
        status,data=a.call('/api/shelf/start',{'nickname':'隔离链路验收','networkMode':'sn707'});rid=data['session']['id'];seat=data['session']['chain']['seat']
        check('actual fixed platform seat is distinct from user wallet',status==201 and seat['uid']==1 and seat['platformSeat'] and not seat['walletOwnedByUser'])
        check('frozen genesis/hotkey/UID bound to run',seat['genesis']==sc.GENESIS and seat['hotkey']==roles['miner_steady']['ss58'] and seat['baseline_uid']==2)
        check('unfinished run cannot submit',a.call('/api/shelf/chain/submit',{'runId':rid})[0]==400)
        check('other browser cannot access seat',b.call('/api/shelf/chain/status')[1] is None)
        for day in range(1,15):
            plan=data['session']['plan'];status,data=a.call('/api/shelf/order',{'runId':rid,'day':day,'decision':plan});check('real compound decision D'+str(day),status==200)
            if day<14:status,data=a.call('/api/shelf/continue',{'runId':rid})
        check('actual saved plan passes same-window replay',data['session']['passed'] and data['session']['totalCost']==6404.72)
        check('other browser cannot submit owned report',b.call('/api/shelf/chain/submit',{'runId':rid})[0]==400)
        check('cross-site completion cannot sign',a.call('/api/shelf/chain/submit',{'runId':rid},'https://example.com')[0] in [400,403])
        check('client weight fields rejected',a.call('/api/shelf/chain/submit',{'runId':rid,'weights':[65535]})[0]==400)
        status,job=a.call('/api/shelf/chain/submit',{'runId':rid});check('eligible run persistently queued without write release',status==200 and job['job']['status']=='queued')
        check('real actual and baseline scores are equal inverse-cost weights',[m['weight'] for m in job['job']['scored']['samples']]==[.5,.5])
        check('duplicate request exactly reuses saved job',a.call('/api/shelf/chain/submit',{'runId':rid})[1]==job)
        check('state refresh preserves same run and chain binding',a.call('/api/shelf/state')[1]['session']['chain']==job)
        with contextlib.closing(server.connect()) as c:check('only one persisted job exists',c.execute('SELECT COUNT(*) FROM shelf_chain_jobs WHERE run_id=?',(rid,)).fetchone()[0]==1)
        sc.dispatch_once(server);check('copied DB cannot launch signing process',not (ROOT/'data/sn707-runs'/rid).exists())
        check('alpha read cannot masquerade as rewards before finality',a.call('/api/shelf/chain/alpha',{'runId':rid})[0]==400)
        report=a.call('/api/shelf/report/'+rid)[1];check('old complete ledger still matches exact costs',report['result']['totalCost']==6404.72 and len(report['result']['rows'])==14)
        # Failed game is also real persisted play on the same public trajectory.
        _,data=b.call('/api/shelf/start',{'nickname':'隔离不合格','networkMode':'sn707'});bad=data['session']['id']
        for day in range(1,15):
            _,data=b.call('/api/shelf/order',{'runId':bad,'day':day,'decision':g.empty_decision()})
            if day<14:_,data=b.call('/api/shelf/continue',{'runId':bad})
        _,rejected=b.call('/api/shelf/chain/submit',{'runId':bad});check('failed qualification never queues all-zero weights',rejected['job']['status']=='rejected' and not rejected['job'].get('txHash'))
        _,local=a.call('/api/shelf/start',{'nickname':'旧模式'});check('ordinary local game keeps local identity and no chain seat',local['session']['chain'] is None and local['session']['identity'].startswith('local-shelf-miner'))
        check('local run cannot be retroactively submitted',a.call('/api/shelf/chain/submit',{'runId':local['session']['id']})[0]==400)
        sc._network={**snapshot,'available':False};check('failed RPC prevents new seat binding',a.call('/api/shelf/start',{'nickname':'断链','networkMode':'sn707'})[0]==400)
        sc._network={**snapshot,'checkedAt':'2020-01-01T00:00:00+00:00'};check('stale chain identity cannot open live game',a.call('/api/shelf/start',{'nickname':'过期','networkMode':'sn707'})[0]==400)
        for sid in server.SCENARIOS:check('classic scenario preserved '+sid,a.call('/api/state?scenario='+sid)[1]['meta']['id']==sid)
        check('guide/pitch/network routes still work',all(urllib.request.urlopen(base+p).status==200 for p in ['/pitch','/network','/shelf','/']))
        with contextlib.closing(server.connect()) as c:
            for table in ['runs','orders','guide_tasks','guide_progress']:check('prior '+table+' rows preserved',all(row in contents(c)[table] for row in old.get(table,[])))
    finally:httpd.shutdown();httpd.server_close();sc._network=snapshot;gc.collect()
(OUT/'isolated-validation.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'source':'actual saved policies on copied original database; no live signing'},ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':len(checks)}))
