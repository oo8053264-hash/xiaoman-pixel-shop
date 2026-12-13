"""Browser-authorized, persistent SN707 seats/jobs. No keys or client-supplied scores."""
import datetime,json,pathlib,sqlite3,subprocess,threading,time,sys,secrets
from urllib.parse import urlsplit
import mining_guide as guide,shelf_game as game
ROOT=pathlib.Path(__file__).resolve().parent
GENESIS='0x8f9cf856bf558a14440e75569c9e58594757048d7b3a84b5d25f6bd978263105'
ENDPOINT='wss://test.finney.opentensor.ai:443';NETUID=707
_network={'available':False,'reason':'正在只读核对公共测试链身份'};_reader_lock=threading.Lock();_job_lock=threading.Lock();_started=False
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS shelf_chain_seats(run_id TEXT PRIMARY KEY,genesis TEXT NOT NULL,netuid INTEGER NOT NULL,uid INTEGER NOT NULL,hotkey TEXT NOT NULL,baseline_uid INTEGER NOT NULL,baseline_hotkey TEXT NOT NULL,challenge TEXT NOT NULL,identity_block INTEGER NOT NULL,created TEXT NOT NULL);
    CREATE TRIGGER IF NOT EXISTS shelf_chain_seat_immutable BEFORE UPDATE ON shelf_chain_seats BEGIN SELECT RAISE(ABORT,'SN707 seat is immutable'); END;
    CREATE TABLE IF NOT EXISTS shelf_chain_jobs(run_id TEXT PRIMARY KEY,created TEXT NOT NULL,status TEXT NOT NULL,decision_hash TEXT NOT NULL,payload TEXT NOT NULL);''')
def network():return {**_network,'platformSeat':True,'walletOwnedByUser':False}
def refresh_network():
    global _network
    if not _reader_lock.acquire(blocking=False):return
    try:
        result=subprocess.run(['node',str(ROOT/'chain/shelf-live.mjs'),'read'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise ValueError(result.stderr.strip().splitlines()[-1][:200] if result.stderr.strip() else '公共测试链查询失败')
        value=json.loads(result.stdout.strip().splitlines()[-1])
        if value['genesis']!=GENESIS or value['netuid']!=NETUID or value['endpoint']!=ENDPOINT:raise ValueError('测试链身份不匹配')
        _network={**value,'available':all(value['identities'][x]['uid'] is not None for x in ['miner_steady','miner_heavy','validator'])}
    except Exception as e:_network={**_network,'available':False,'reason':str(e),'lastFailureAt':now()}
    finally:_reader_lock.release()
def require_origin(handler):
    origin=handler.headers.get('Origin');host=handler.headers.get('Host','');parsed=urlsplit('http://'+host)
    if parsed.hostname not in ['127.0.0.1','localhost'] or origin not in ['http://'+host]:raise ValueError('测试链操作仅限本机网页同源请求')
    if handler.headers.get('Sec-Fetch-Site') not in [None,'same-origin']:raise ValueError('拒绝跨站测试链操作')
def bind(e,c,rid):
    n=network()
    if not n['available'] or (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(n['checkedAt'])).total_seconds()>180:raise ValueError('实时测试链身份未通过核验，请稍后刷新重试')
    player=n['identities']['miner_steady'];baseline=n['identities']['miner_heavy']
    if player['uid']==baseline['uid']:raise ValueError('玩家与对照必须是两个不同在册Miner')
    c.execute('INSERT INTO shelf_chain_seats VALUES(?,?,?,?,?,?,?,?,?,?)',(rid,GENESIS,NETUID,player['uid'],player['hotkey'],baseline['uid'],baseline['hotkey'],game.challenge(e)['hash'],n['block'],now()))
def seat(c,rid):
    row=c.execute('SELECT * FROM shelf_chain_seats WHERE run_id=?',(rid,)).fetchone() if rid else None
    if not row:return None
    return {**dict(row),'platformSeat':True,'walletOwnedByUser':False,'network':'Bittensor公共测试网','endpoint':ENDPOINT}
def public_status(c,rid):
    bound=seat(c,rid)
    if not bound:return None
    job=c.execute('SELECT * FROM shelf_chain_jobs WHERE run_id=?',(rid,)).fetchone();state=json.loads(job['payload']) if job else None
    file=ROOT/'data/sn707-runs'/rid/'state.json'
    if job and file.exists():
        try:state=json.loads(file.read_text(encoding='utf8'))
        except (OSError,json.JSONDecodeError):pass
    if state:
        # Only public chain receipts, summaries and eligibility leave the server.
        state={k:v for k,v in state.items() if k in ['status','reason','updatedAt','events','txHash','receipt','readback','alpha','miners','scored','earliestBlock','attempted','expectedU16']}
        receipt=state.get('receipt');state['explorer']='https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/'+str(receipt['finalizedBlock']) if receipt else None
    return {'seat':bound,'job':state,'writeWindow':network().get('writeWindow',{'released':False,'reason':'写入窗口尚未释放'})}
def score(e,c,rid):
    run=c.execute('SELECT * FROM shelf_runs WHERE id=?',(rid,)).fetchone();bound=seat(c,rid)
    if not run or not bound or not run['completed']:raise ValueError('需以已绑定SN707测试席位完成14天后独立复算')
    if bound['challenge']!=run['challenge'] or run['challenge']!=game.challenge(e)['hash']:raise ValueError('挑战版本不匹配，拒绝换轨迹')
    decisions=game.decisions_for(c,rid);actual=game.replay(e,decisions,True)
    if actual!=json.loads(run['result']):raise ValueError('存档成绩与独立复算不一致，保留决定并暂停提交')
    baseline=c.execute("SELECT * FROM shelf_runs WHERE challenge=? AND kind='baseline' AND id LIKE 'shelf-buffer-%'",(run['challenge'],)).fetchone()
    if not baseline:raise ValueError('缺少同窗口真实稳供对照')
    br=game.replay(e,game.decisions_for(c,baseline['id']),True)
    samples=[{'id':'player','identity':bound['hotkey'],'label':'本局网页实战 Miner','result':game.weight_result(actual)},{'id':'baseline','identity':bound['baseline_hotkey'],'label':'同场景稳供策略代跑对照','result':game.weight_result(br)}]
    weights=guide.weight_preview(samples)
    return {'runId':rid,'challengeHash':run['challenge'],'decisionHash':guide.digest(decisions),'passed':actual['passed'],'storedResultMatches':actual==json.loads(run['result']),'rule':'逐款95%和硬约束后合格逆成本归一化；固定策略对照对应平台UID2，本局对应平台UID1','samples':[{**row,'totals':(actual if i==0 else br)['totals']} for i,row in enumerate(weights['rows'])]}
def enqueue(e,c,handler,body):
    require_origin(handler);rid=body.get('runId');viewer=handler.viewer(c)
    if set(body)!={'runId'}:raise ValueError('链上权重仅由保存的真实决定复算，不接受客户端UID、权重或成绩')
    if not isinstance(rid,str) or not c.execute('SELECT 1 FROM browser_shelf_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone():raise ValueError('该完赛记录不属于此浏览器')
    existing=c.execute('SELECT * FROM shelf_chain_jobs WHERE run_id=?',(rid,)).fetchone()
    if handler.path.endswith('/alpha'):
        status=public_status(c,rid)
        if not status or not status.get('job') or status['job']['status']!='readback-confirmed':raise ValueError('权重读回确认后才可单独查询测试Alpha')
        if pathlib.Path(e.DB).resolve()==ROOT/'data/game.sqlite3':
            def read_alpha():
                if not _job_lock.acquire(blocking=False):return
                try:subprocess.run(['node',str(ROOT/'chain/shelf-live.mjs'),'alpha',str(ROOT/'data/sn707-runs'/rid)],cwd=ROOT,capture_output=True,timeout=65,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                finally:_job_lock.release()
            threading.Thread(target=read_alpha,daemon=True).start()
        c.commit();handler.respond(200,status,viewer=viewer);return
    if not existing:
        scored=score(e,c,rid);value={'runId':rid,'status':'queued' if scored['passed'] else 'rejected','scored':scored,'updatedAt':now(),'events':[{'status':'replayed','at':now()},{'status':'queued' if scored['passed'] else 'rejected','at':now()}]}
        if not scored['passed']:value['reason']='至少一个货架未达95%或硬约束未通过，本局不提交权重，也不写无效全零'
        c.execute('INSERT INTO shelf_chain_jobs VALUES(?,?,?,?,?)',(rid,now(),value['status'],scored['decisionHash'],json.dumps(value,ensure_ascii=False)))
    c.commit();handler.respond(200,public_status(c,rid),viewer=viewer)
def _write_json(file,value):
    temp=file.with_suffix('.'+secrets.token_hex(4)+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf8');temp.replace(file)
def dispatch_once(e):
    if pathlib.Path(e.DB).resolve()!=ROOT/'data/game.sqlite3':return # isolated regression servers can never sign
    if not _job_lock.acquire(blocking=False):return
    try:
        with e.connect() as c:jobs=c.execute("SELECT * FROM shelf_chain_jobs WHERE status NOT IN ('readback-confirmed','rejected') ORDER BY created").fetchall()
        for job in jobs:
            rid=job['run_id'];folder=ROOT/'data/sn707-runs'/rid;folder.mkdir(parents=True,exist_ok=True);file=folder/'state.json';state=json.loads(file.read_text(encoding='utf-8')) if file.exists() else json.loads(job['payload'])
            if state['status'] in ['readback-confirmed','rejected']:continue
            with e.connect() as c:
                scored=score(e,c,rid);bound=seat(c,rid)
            if not scored['storedResultMatches']:raise ValueError('Saved result differs from independent replay')
            manifest={'runId':rid,'db':str(pathlib.Path(e.DB).resolve()),'python':sys.executable,'challengeHash':scored['challengeHash'],'decisionHash':scored['decisionHash'],'binding':{'uid':bound['uid'],'hotkey':bound['hotkey'],'baselineUid':bound['baseline_uid'],'baselineHotkey':bound['baseline_hotkey']}}
            _write_json(folder/'manifest.json',manifest)
            if not file.exists():_write_json(file,state)
            mode='recover' if state.get('attempted') or state.get('txHash') else 'write'
            # No private material or signing operation occurs when release is absent.
            if mode=='write' and not network().get('writeWindow',{}).get('released'):
                state.update(status='waiting-window',reason='事项19 Alpha观测尚未明确释放，保留本局等待，不覆盖权重',updatedAt=now());_write_json(file,state)
            else:
                proc=subprocess.run(['node',str(ROOT/'chain/shelf-live.mjs'),mode,str(folder)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=260,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if proc.returncode and not file.exists():raise ValueError('SN707适配器失败')
                state=json.loads(file.read_text(encoding='utf-8'))
            with e.connect() as c:c.execute('UPDATE shelf_chain_jobs SET status=?,payload=? WHERE run_id=?',(state['status'],json.dumps(state,ensure_ascii=False),rid));c.commit()
    except Exception as error:print('SN707 dispatcher:',str(error),flush=True)
    finally:_job_lock.release()
def start(e):
    global _started
    if _started or pathlib.Path(e.DB).resolve()!=ROOT/'data/game.sqlite3':return
    _started=True
    def loop():
        while True:refresh_network();dispatch_once(e);time.sleep(15)
    threading.Thread(target=loop,name='SN707-read-and-serial-writer',daemon=True).start()
