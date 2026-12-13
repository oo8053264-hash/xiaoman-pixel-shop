"""Read-only actual replay allocation and isolated HTTP regression checks."""
import contextlib,hashlib,json,pathlib,socket,sqlite3,subprocess,sys,tempfile,time,urllib.request,urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,pitch_mechanism as p,mining_guide as g
server.DB=ROOT/'data/game.sqlite3'
OUT=ROOT/'evidence/pitch-roadshow';OUT.mkdir(exist_ok=True);checks=[]
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)});assert ok,name
def fingerprint(c):return hashlib.sha256('\n'.join(c.iterdump()).encode()).hexdigest()
with contextlib.closing(server.connect()) as c:
    before=fingerprint(c);f=p.facts(server,c)
    groups={x['id']:x for x in f['groups']};classic=groups['classic'];league=groups['league']
    check('confirmed chain replay included, not claimed payout',f['network']['confirmed'] and not f['network']['rewardPayoutVerified'])
    check('three actual source windows and distinct anonymous SKUs',len({s['sku'] for s in f['sources']})==3 and all('FreshRetailNet' in s['source'] for s in f['sources']))
    check('only known 7-day history exposed',all(len(v)==7 for v in f['inputExample']['history7'].values()))
    check('no future daily rows, private keys or signatures in public facts',all('"'+key+'"' not in json.dumps(f) for key in ['rows','orders','sale_amount','privateKey','mnemonic','seed','signature']))
    check('three-shelf first decision uses all actual SKUs',set(f['outputExample']['decision'])==set(server.SCENARIOS))
    check('classic chain costs recomputed',[s['result']['totalCost'] for s in classic['samples'][:2]]==[491.56,945.16])
    check('cheaper real failed control included',next(s for s in classic['samples'] if s['id']=='classic-buffer')['result']['soldTotal']==132)
    check('league same-window baselines and actual completed player',len(league['samples'])>=3 and len({s['id'] for s in league['samples']})==len(league['samples']))
    def calc(**extra):return p.calculate(server,c,{'group':'classic','selected':classic['defaultIds'],'pool':1000,**extra})
    default=calc();check('actual weighted 1000-point split 658/342/0',[r['points'] for r in default['rows']]==[658,342,0])
    check('all results clearly teaching and not chain submission',default['isTeachingExample'] and not default['chainSubmitted'] and default['realTokenAmount'] is None)
    check('budget scales without changing business results',[r['points'] for r in calc(pool=2000)['rows']]==[1316,684,0])
    check('zero budget yields zero points',calc(pool=0)['allocated']==0)
    check('all failed leaves complete budget unassigned',calc(selected=['classic-buffer'])['unallocated']==1000)
    check('empty candidate set leaves budget unassigned',calc(selected=[])['unallocated']==1000)
    check('winner mode comparison only',[r['points'] for r in calc(method='winner')['rows']]==[1000,0,0] and '未采用' in calc(method='winner')['methodLabel'])
    check('forged client result ignored',calc(totalCost=0,score=999999)==default)
    lr=calc(group='league',selected=league['defaultIds']);check('league individual gate, failed baseline excluded',all(not r['eligible'] and not r['weight'] for r in lr['rows'] if r['id']=='league-daily'))
    check('actual equal-cost league player and baseline split',sorted(r['points'] for r in lr['rows'])==[0,500,500])
    for label,extra in [('negative pool',{'pool':-1}),('oversize pool',{'pool':10001}),('boolean pool',{'pool':True}),('float pool',{'pool':1.5}),('duplicate IDs',{'selected':['uid-1','uid-1']}),('cross-window IDs',{'selected':['league-player']}),('unknown method',{'method':'token'}),('unknown group',{'group':'mainnet'}),('nonlist IDs',{'selected':'uid-1'}),('unknown ID',{'selected':['fake']})]:
        try:calc(**extra);check('reject '+label,False)
        except ValueError:check('reject '+label,True)
    good={'complete':True,'violations':[],'soldTotal':95,'demandTotal':100,'fillRate':.95,'totalCost':0}
    z=g.weight_preview([{'id':'zero-a','label':'a','result':good},{'id':'zero-b','label':'b','result':good},{'id':'cost','label':'c','result':{**good,'totalCost':100}}])
    check('zero cost explicitly handles without division by zero',[r['weight'] for r in z['rows']]==[.5,.5,0] and sum(p.allocate(z['rows'],999).values())==999)
    check('exact 95 percent boundary accepted',z['rows'][0]['eligible'])
    check('below boundary not rounded up',not g.weight_preview([{'id':'fail','label':'f','result':{**good,'soldTotal':94,'fillRate':.94}}])['rows'][0]['eligible'])
    check('read-only facts/calculations preserve every database row',fingerprint(c)==before)
with tempfile.TemporaryDirectory(prefix='xiaoman-pitch-http-') as temp:
    db=pathlib.Path(temp)/'isolated.sqlite3'
    with contextlib.closing(sqlite3.connect(server.DB)) as src,contextlib.closing(sqlite3.connect(db)) as dst:src.backup(dst)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    def call(path,body=None):
        req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=10) as response:return response.status,response.read()
        except urllib.error.HTTPError as error:return error.code,error.read()
    proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port),'--db',str(db)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/pitch/facts',timeout=.2).close();break
            except OSError:time.sleep(.05)
        check('HTTP facts actual replay equals Python',json.loads(call('/api/pitch/facts')[1])==f)
        check('HTTP calculator same result as offline',json.loads(call('/api/pitch/calculate',{'group':'classic','selected':classic['defaultIds'],'pool':1000})[1])==default)
        check('HTTP bad pool is 400',call('/api/pitch/calculate',{'selected':[],'pool':True})[0]==400)
        for route,marker in [('/pitch','六模块路演'),('/pitch.js','PitchDemo'),('/pitch.css','pitch-page'),('/','小满'),('/shelf','三货架'),('/network','路演模式')]:check('route '+route,call(route)[0]==200 and marker in call(route)[1].decode())
        for sid in server.SCENARIOS:
            status,raw=call('/api/state?scenario='+sid);check('classic scenario retained '+sid,status==200 and json.loads(raw)['meta']['id']==sid)
        check('classic history and guide remain accessible',call('/api/guide')[0]==200)
        check('raw future and chain private archive not public',call('/data/scenario.json')[0]==404 and call('/evidence/chain/weights-readback.json')[0]==404)
    finally:proc.terminate();proc.wait(timeout=8);proc.stderr.close()
(OUT/'validation.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'default':default,'league':lr},ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':len(checks),'points':[r['points'] for r in default['rows']]}))
