"""Public archive projection must not leak demand/credentials or label invalid proofs successful."""
import contextlib,copy,hashlib,http.cookiejar,json,pathlib,socket,sqlite3,subprocess,sys,tempfile,time,urllib.request,urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,network_archive as n
OUT=ROOT/'evidence/network-website';checks=[]
def check(name,ok):
    checks.append({'check':name,'passed':bool(ok)});assert ok,name
folder=ROOT/'evidence/chain';before={f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in n.FILES};p=n.project(server)
check('actual final archive matches pinned public testnet',p['verified'] and p['network']['genesis']==n.GENESIS and p['network']['netuid']==707)
check('actual transaction finalization and same-block readback',p['weights']['block']==8650046 and p['weights']['sameBlockReadback'] and p['weights']['txHash']=='0x8aa5a99bdaf3f78a05f7267cfa2716a33b85910bd3102f40b80a245e58f3bc22')
check('actual UID membership and permit exposed',[m['uid'] for m in p['miners']]==[1,2] and p['validator']['uid']==0 and p['validator']['permitAtBlock'])
check('real saved policies independently replayed',[m['cost'] for m in p['miners']]==[491.56,945.16] and all(m['submissions']==14 and m['fillRate']==1 for m in p['miners']))
check('u16 readback is not confused with score or rewards',[m['readbackU16'] for m in p['miners']]==[65535,34084] and p['miners'][0]['readbackWeight']!=p['miners'][0]['scoreWeight'] and p['rewardPayoutVerified'] is False)
text=json.dumps(p)
check('only whitelisted public aggregates leave server',all('"'+k+'"' not in text for k in ['orders','rows','sale_amount','sourceRows','accounting','signature','mnemonic','privateKey','seed','rejectedAttempts']))
check('current gameplay and live RPC never falsely claimed',p['currentGameSubmitted'] is False and p['liveRpcQueried'] is False)
check('explorer link pinned to test chain','test.finney.opentensor.ai' in p['explorer'] and '#/explorer/query/8650046' in p['explorer'])
original={name:json.loads((folder/name).read_bytes()) for name in n.FILES}
with tempfile.TemporaryDirectory(prefix='xiaoman-public-proof-') as temp:
    def fails(label,mutate):
        data=copy.deepcopy(original);mutate(data)
        for name,value in data.items():(pathlib.Path(temp)/name).write_text(json.dumps(value),encoding='utf8')
        try:n.project(server,temp);check(label,False)
        except (ValueError,TypeError,KeyError):check(label,True)
    fails('pending is not shown finalized',lambda x:x['weights-readback.json']['receipt'].update(status='submitted'))
    fails('wrong genesis rejected',lambda x:x['weights-readback.json'].update(genesis='0x'+'0'*64))
    fails('different block readback rejected',lambda x:x['weights-readback.json']['readback'].update(block=1))
    fails('different raw weights rejected',lambda x:x['weights-readback.json']['readback']['rawU16'][0].__setitem__(1,1))
    fails('tampered business result rejected',lambda x:x['weights-readback.json']['miners'][0]['result'].update(totalCost=1))
    fails('missing runtime success rejected',lambda x:x['weights-readback.json']['receipt'].update(events=[]))
    fails('missing validator permit rejected',lambda x:x['weights-readback.json'].update(validatorPermit=False))
    fails('injected public address rejected',lambda x:x['funded-rollout-receipt.json'].update(coldkey='<script>alert(1)</script>'))
check('source chain evidence unchanged',before=={f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in n.FILES})
check('missing archive degrades without claiming success',n.safe_project(type('E',(),{'ROOT':ROOT/'does-not-exist'})())['verified'] is False)
with tempfile.TemporaryDirectory(prefix='xiaoman-network-http-') as temp:
    db=pathlib.Path(temp)/'isolated.sqlite3'
    with contextlib.closing(sqlite3.connect(ROOT/'data/game.sqlite3')) as src,contextlib.closing(sqlite3.connect(db)) as dst:src.backup(dst)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    class Client:
        def __init__(self):self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def call(self,path,body=None):
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
            try:
                with self.opener.open(req,timeout=8) as response:return response.status,json.load(response)
            except urllib.error.HTTPError as error:return error.code,json.load(error)
    proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port),'--db',str(db)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/network/proof',timeout=.2).close();break
            except OSError:time.sleep(.05)
        a,b=Client(),Client();a.call('/api/state');classic=a.call('/api/start',{'nickname':'隔离链路检查','scenarioId':'fresh-02'})[1]['session']['id'];a.call('/api/order',{'day':1,'qty':12})
        ctx=a.call('/api/network/context')[1]
        check('actual local decision progress linked without pretending chain registration',ctx['classic']['id']==classic and ctx['classic']['submitted']==1 and not ctx['classic']['submittedToChain'])
        check('context omits hidden sequence and orders',all('"'+k+'"' not in json.dumps(ctx) for k in ['rows','orders','sale_amount','sourceRows']))
        advanced=a.call('/api/shelf/start',{'nickname':'隔离三货架链路'})[1]['session']['id'];ctx=a.call('/api/network/context')[1]
        check('both game modes visible in their own browser context',ctx['classic']['id']==classic and ctx['advanced']['id']==advanced and ctx['advanced']['submitted']==0)
        check('local identities never mapped to real UID',ctx['advanced']['identity'].startswith('local-shelf-miner-') and not ctx['autoChainSubmission'] and 'uid' not in ctx['advanced'])
        foreign=b.call('/api/network/context')[1];check('another browser sees no local records',foreign['classic'] is None and foreign['advanced'] is None)
        live=a.call('/api/network/proof')[1];check('public archive independent of ongoing local games',live==p)
        check('no public network write endpoint',a.call('/api/network/proof',{'weights':[1]})[0]==404)
        check('raw chain archive and future files not statically exposed',a.call('/evidence/chain/weights-readback.json')[0]==404 and a.call('/data/scenario.json')[0]==404)
    finally:proc.terminate();proc.wait(timeout=8);proc.stderr.close()
(OUT/'public-summary.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'validation.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'sourceSha256':before},ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':len(checks),'netuid':707,'finalizedBlock':p['weights']['block']}))
