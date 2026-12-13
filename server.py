"""Local-only replenishment prototype. Python 3.12 standard library, no dependencies."""
import argparse, datetime, hashlib, http.cookies, json, math, pathlib, re, secrets, sqlite3, sys
import mining_guide
import shelf_game
import network_archive
import pitch_mechanism
import shelf_chain
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

ROOT = pathlib.Path(__file__).resolve().parent
SCENARIO = json.loads((ROOT / 'data/scenario.json').read_text(encoding='utf-8'))
HISTORY = [r['units'] for r in SCENARIO['rows'][:7]]
DEMAND = [r['units'] for r in SCENARIO['rows'][7:]]
N = len(DEMAND)
P = {'days': N, 'lead': 2, 'initial': max(20, math.ceil(sum(HISTORY)/7)*3), 'maxOrder': 500, 'capacity': 2000, 'purchase': 2, 'fixed': 3, 'holding': .12, 'shortage': 8, 'terminal': 1, 'threshold': .95}
SCENARIO_HASH = hashlib.sha256(json.dumps(SCENARIO, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
DB = None
CATALOG = json.loads((ROOT/'data/scenario-catalog.json').read_text(encoding='utf-8')) if (ROOT/'data/scenario-catalog.json').exists() else [{'id':'fresh-01','file':'scenario.json','gameName':'小满草莓','sprite':'strawberry','gameAliasOnly':True}]
SCENARIOS = {e['id']:json.loads((ROOT/'data'/e['file']).read_text(encoding='utf-8')) for e in CATALOG}
HASHES = {sid:hashlib.sha256(json.dumps(meta,sort_keys=True,ensure_ascii=False).encode()).hexdigest() for sid,meta in SCENARIOS.items()}
HASH_TO_ID = {h:sid for sid,h in HASHES.items()}

def scenario_spec(scenario_id='fresh-01'):
    if scenario_id not in SCENARIOS:raise ValueError('未知商品场景')
    # Default globals remain compatible with the original signed Miner replay and old API.
    if scenario_id=='fresh-01':return SCENARIO,HISTORY,DEMAND,P,SCENARIO_HASH
    meta=SCENARIOS[scenario_id];history=[r['units'] for r in meta['rows'][:7]];demand=[r['units'] for r in meta['rows'][7:]]
    params={**P,'days':len(demand),'initial':max(20,math.ceil(sum(history)/7)*3)}
    return meta,history,demand,params,HASHES[scenario_id]

def connect():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    return c

def replay(orders, complete=False, scenario_id='fresh-01'):
    SCENARIO,HISTORY,DEMAND,P,SCENARIO_HASH=scenario_spec(scenario_id)
    N=len(DEMAND)
    stock = P['initial']; pipe = []; rows = []; violations = []
    costs = {'purchase': P['initial']*P['purchase'], 'fixed': 0, 'holding': 0, 'shortage': 0, 'terminal': 0}
    if len(orders) > N or complete and len(orders) != N:
        violations.append('提交天数必须等于 14 天')
    for d, q in enumerate(orders[:N]):
        if type(q) is not int or q < 0 or q > P['maxOrder']:
            violations.append(f'第 {d+1} 天订货量超出整数约束'); break
        arrival = sum(x['qty'] for x in pipe if x['day']==d)
        pipe = [x for x in pipe if x['day']!=d]
        opening = stock
        stock += arrival
        if stock > P['capacity']:
            violations.append(f'第 {d+1} 天到货后超过仓容')
        if stock + sum(x['qty'] for x in pipe) + q > P['capacity']:
            violations.append(f'第 {d+1} 天在库加已承诺在途超过预占仓容')
        if q:
            pipe.append({'day': d+P['lead'], 'qty': q})
        demand = DEMAND[d]; sold = min(stock, demand); lost = demand-sold; stock -= sold
        daily = {'purchase': q*P['purchase'], 'fixed': P['fixed'] if q else 0, 'holding': round(stock*P['holding'], 2), 'shortage': lost*P['shortage']}
        for k, v in daily.items(): costs[k] = round(costs[k]+v, 2)
        rows.append({'day': d+1, 'date': SCENARIO['rows'][7+d]['dt'], 'order':q, 'opening':opening, 'arrival':arrival, 'demand':demand, 'sold':sold, 'lost':lost, 'stock':stock, 'transit':sum(x['qty'] for x in pipe), 'dailyCost':round(sum(daily.values()),2), 'cumulative':round(sum(costs.values()),2), 'costs':daily})
    if complete:
        costs['terminal'] = (stock+sum(x['qty'] for x in pipe))*P['terminal']
    demand_total = sum(x['demand'] for x in rows); sold_total = sum(x['sold'] for x in rows)
    fill = sold_total/demand_total if demand_total else 1
    return {'rows':rows, 'stock':stock, 'pipeline':pipe, 'costs':costs, 'totalCost':round(sum(costs.values()),2), 'demandTotal':demand_total, 'soldTotal':sold_total, 'lostTotal':demand_total-sold_total, 'fillRate':fill, 'violations':violations, 'passed':complete and not violations and sold_total*100 >= demand_total*95, 'complete':complete}

def orders_for(c, run_id):
    saved = c.execute('SELECT day,qty FROM orders WHERE run_id=? ORDER BY day', (run_id,)).fetchall()
    if [r['day'] for r in saved] != list(range(len(saved))):
        raise ValueError('下单记录顺序异常')
    return [r['qty'] for r in saved]

def init_db():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,nickname TEXT NOT NULL,kind TEXT NOT NULL,scenario TEXT NOT NULL,created TEXT NOT NULL,completed TEXT,result TEXT,scenario_id TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(run_id TEXT NOT NULL,day INTEGER NOT NULL,qty INTEGER NOT NULL,created TEXT NOT NULL,PRIMARY KEY(run_id,day));''')
        unknown=[r[0] for r in c.execute('SELECT DISTINCT scenario FROM runs') if r[0] not in HASH_TO_ID]
        if unknown:raise RuntimeError('未知历史轨迹，拒绝重置记录: '+str(unknown))
        columns={r['name'] for r in c.execute('PRAGMA table_info(runs)')}
        if 'scenario_id' not in columns:
            backup_dir=pathlib.Path(DB).parent/'backups';backup_dir.mkdir(exist_ok=True)
            backup_path=backup_dir/(pathlib.Path(DB).stem+'-before-scenarios-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
            with sqlite3.connect(backup_path) as target:c.backup(target)
            c.execute('ALTER TABLE runs ADD COLUMN scenario_id TEXT')
            for h,sid in HASH_TO_ID.items():c.execute('UPDATE runs SET scenario_id=? WHERE scenario=? AND scenario_id IS NULL',(sid,h))
            print('SQLite scenario migration backed up to '+str(backup_path),flush=True)
        c.execute('CREATE TABLE IF NOT EXISTS report_access(viewer TEXT,scenario_id TEXT,PRIMARY KEY(viewer,scenario_id))')
        c.execute('CREATE TABLE IF NOT EXISTS browser_runs(viewer TEXT,run_id TEXT,PRIMARY KEY(viewer,run_id))')
        for sid in SCENARIOS:
            meta,history,demand,params,trajectory_hash=scenario_spec(sid)
            for key,name in [('daily','基线 · 固定日均'),('buffer','基线 · 四日库存')]:
                rid='baseline-'+key+'-'+trajectory_hash[:12]
                if c.execute('SELECT id FROM runs WHERE id=?',(rid,)).fetchone():continue
                c.execute('INSERT INTO runs(id,nickname,kind,scenario,created,completed,result,scenario_id) VALUES(?,?,?,?,?,?,?,?)',(rid,name,'baseline',trajectory_hash,now(),None,None,sid))
                orders=[]
                for d in range(len(demand)):
                    state=replay(orders,False,sid);known=history+demand[:d];mean=math.ceil(sum(known[-7:])/7)
                    qty=math.ceil(sum(history)/7) if key=='daily' else max(0,mean*4-state['stock']-sum(x['qty'] for x in state['pipeline']))
                    if d+params['lead']>=len(demand):qty=0
                    orders.append(min(params['maxOrder'],qty));c.execute('INSERT INTO orders VALUES(?,?,?,?)',(rid,d,orders[-1],now()))
                result=replay(orders,True,sid);c.execute('UPDATE runs SET completed=?,result=? WHERE id=?',(now(),json.dumps(result),rid))
        mining_guide.init(c)
        shelf_game.init(sys.modules[__name__],c)
        shelf_chain.init(c)

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def board(c, scenario_id='fresh-01'):
    out=[]
    for r in c.execute('SELECT * FROM runs WHERE scenario=? AND scenario_id=? AND completed IS NOT NULL',(HASHES[scenario_id],scenario_id)):
        # Rankings are recomputed from the saved server-side records, never a client score.
        result = replay(orders_for(c,r['id']),True,scenario_id)
        out.append({'id':r['id'],'scenarioId':scenario_id,'nickname':r['nickname'],'kind':r['kind'],'completed':r['completed'],'passed':result['passed'],'fillRate':result['fillRate'],'totalCost':result['totalCost']})
    out.sort(key=lambda r:(not r['passed'], r['totalCost'] if r['passed'] else -r['fillRate'],r['completed'],r['id']))
    rank=0
    for r in out:
        if r['passed']: rank+=1; r['rank']=rank
        else: r['rank']=None
    return out

def public_meta(scenario_id='fresh-01'):
    meta,history,demand,params,trajectory_hash=scenario_spec(scenario_id)
    visual=next(e for e in CATALOG if e['id']==scenario_id)
    return {**{k:v for k,v in meta.items() if k!='rows'}, **{k:visual[k] for k in ['gameName','sprite','gameAliasOnly']},'aliasNote':'游戏名与像素形象仅为昵称，匿名原始 SKU 品类未知','history':[{'date':r['dt'],'units':r['units']} for r in meta['rows'][:7]],'params':params,'commitment':trajectory_hash}

def session(c, rid):
    run=c.execute('SELECT * FROM runs WHERE id=?',(rid,)).fetchone() if rid else None
    if not run or run['kind']!='player':return None
    sid=run['scenario_id'];meta,history,demand,params,trajectory_hash=scenario_spec(sid)
    if run['scenario']!=trajectory_hash:raise ValueError('本局轨迹与商品不匹配')
    orders=orders_for(c,rid); result=replay(orders,bool(run['completed']),sid)
    day=len(orders)
    known=history+[r['demand'] for r in result['rows']]
    mean=math.ceil(sum(known[-7:])/7)
    result.update({'id':rid,'scenarioId':sid,'scenarioHash':trajectory_hash,'nickname':run['nickname'],'day':day+1 if day<len(demand) else len(demand),'submitted':day,'todayArrival':sum(x['qty'] for x in result['pipeline'] if x['day']==day),'recommendation':max(0,min(params['maxOrder'],mean*4-result['stock']-sum(x['qty'] for x in result['pipeline']))) if day+params['lead']<len(demand) else 0,'recentMean':mean})
    result['guide']=mining_guide.for_run(c,rid)
    return result

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def cookie_id(self,name='run'):
        ck=http.cookies.SimpleCookie()
        try: ck.load(self.headers.get('Cookie',''))
        except http.cookies.CookieError: return None
        return ck[name].value if name in ck else None
    def viewer(self,c):
        viewer=self.cookie_id('viewer') or secrets.token_urlsafe(24)
        current=session(c,self.cookie_id())
        if current:c.execute('INSERT OR IGNORE INTO browser_runs VALUES(?,?)',(viewer,current['id']))
        if current and current['complete']:c.execute('INSERT OR IGNORE INTO report_access VALUES(?,?)',(viewer,current['scenarioId']))
        return viewer
    def respond(self,status,data,cookie=None,viewer=None,shelf_cookie=None):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        if cookie: self.send_header('Set-Cookie',f'run={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000')
        if viewer:self.send_header('Set-Cookie',f'viewer={viewer}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000')
        if shelf_cookie:self.send_header('Set-Cookie',f'shelf_run={shelf_cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000')
        self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        parsed=urlsplit(self.path);path=parsed.path
        if path.startswith('/api/'):
            if path=='/api/network/proof':
                self.respond(200,network_archive.safe_project(sys.modules[__name__]));return
            with connect() as c:
                if path=='/api/shelf/chain/network':
                    self.respond(200,shelf_chain.network());return
                if path=='/api/shelf/chain/status':
                    viewer=self.viewer(c);rid=self.cookie_id('shelf_run')
                    owned=c.execute('SELECT 1 FROM browser_shelf_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone() if rid else None
                    c.commit();self.respond(200,shelf_chain.public_status(c,rid) if owned else None,viewer=viewer);return
                if path=='/api/pitch/facts':
                    self.respond(200,pitch_mechanism.facts(sys.modules[__name__],c));return
                if path=='/api/network/context':
                    viewer=self.viewer(c);classic=session(c,self.cookie_id());rid=self.cookie_id('shelf_run')
                    owned=c.execute('SELECT 1 FROM browser_shelf_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone() if rid else None
                    advanced=shelf_game.session(sys.modules[__name__],c,rid) if owned else None;c.commit()
                    self.respond(200,{'classic':network_archive.local_summary(classic,'classic'),'advanced':network_archive.local_summary(advanced,'three-shelf'),'autoChainSubmission':False},viewer=viewer);return
                if path.startswith('/api/shelf/'):
                    shelf_game.get(sys.modules[__name__],c,self,path);return
                if path=='/api/guide':
                    viewer=self.viewer(c);rid=parse_qs(parsed.query).get('runId',[None])[0]
                    task=mining_guide.latest(c,viewer,rid);c.commit()
                    self.respond(200,{'task':task,'mode':'local-training'},viewer=viewer);return
                if path in ['/api/state','/api/scenarios']:
                    current=session(c,self.cookie_id());sid=parse_qs(parsed.query).get('scenario',[current['scenarioId'] if current else 'fresh-01'])[0]
                    if sid not in SCENARIOS:self.respond(400,{'error':'未知商品场景'});return
                    viewer=self.viewer(c);c.commit()
                    recent=[{'id':r['id'],'nickname':r['nickname'],'scenarioId':r['scenario_id'],'complete':bool(r['completed']),'submitted':r['submitted']} for r in c.execute('SELECT r.*,COUNT(o.day) AS submitted FROM runs r JOIN browser_runs b ON b.run_id=r.id LEFT JOIN orders o ON o.run_id=r.id WHERE b.viewer=? GROUP BY r.id ORDER BY r.created DESC',(viewer,))]
                    unlocked=[r[0] for r in c.execute('SELECT scenario_id FROM report_access WHERE viewer=?',(viewer,))]
                    self.respond(200,{'meta':public_meta(sid),'session':current if current and current['scenarioId']==sid else None,'activeSession':{k:current[k] for k in ['id','nickname','scenarioId','complete','submitted']} if current else None,'scenarios':[public_meta(i) for i in SCENARIOS],'recentRuns':recent,'unlockedScenarios':unlocked,'leaderboard':board(c,sid)},viewer=viewer);return
                if path.startswith('/api/report/'):
                    rid=path.removeprefix('/api/report/')
                    run=c.execute('SELECT * FROM runs WHERE id=? AND completed IS NOT NULL',(rid,)).fetchone()
                    if not run: self.respond(404,{'error':'未找到成绩'}); return
                    viewer=self.viewer(c);sid=run['scenario_id'];allowed=c.execute('SELECT 1 FROM report_access WHERE viewer=? AND scenario_id=?',(viewer,sid)).fetchone();c.commit()
                    if not allowed:self.respond(403,{'error':'完成该商品挑战后才可查看其完整需求与重放报告'},viewer=viewer);return
                    meta,history,demand,params,trajectory_hash=scenario_spec(sid);result=replay(orders_for(c,rid),True,sid)
                    self.respond(200,{'nickname':run['nickname'],'kind':run['kind'],'scenarioId':sid,'scenarioHash':trajectory_hash,'meta':public_meta(sid),'validator':'server-replay-v1','constraints':['14 天逐日提交且顺序连续','订货量为 0–500 的整数','提前期 2 天，在库及在途预占仓容不超过 2,000 件','库存守恒，销量 ≤ 库存且销量 ≤ 需求','件数履约率 ≥ 95%'],'result':result,'guide':mining_guide.for_run(c,rid),'sourceRows':[{k:r[k] for k in ['row_idx','dt','sale_amount','units','stock_hour6_22_cnt','hours_stock_status']} for r in meta['rows'][7:]]},viewer=viewer); return
            self.respond(404,{'error':'接口不存在'}); return
        routes={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css'),'/pixel-scene.js':('pixel-scene.js','text/javascript'),'/guide.js':('guide.js','text/javascript'),'/guide.css':('guide.css','text/css'),'/shelf':('shelf.html','text/html'),'/shelf/':('shelf.html','text/html'),'/shelf.js':('shelf.js','text/javascript'),'/shelf.css':('shelf.css','text/css'),'/shelf-scene.js':('shelf-scene.js','text/javascript')}
        routes.update({'/network':('network.html','text/html'),'/network/':('network.html','text/html'),'/network.js':('network.js','text/javascript'),'/network.css':('network.css','text/css'),'/network-bridge.js':('network-bridge.js','text/javascript')})
        routes.update({'/pitch':('pitch.html','text/html'),'/pitch/':('pitch.html','text/html'),'/pitch.js':('pitch.js','text/javascript'),'/pitch.css':('pitch.css','text/css')})
        routes.update({'/shelf-chain.js':('shelf-chain.js','text/javascript'),'/shelf-chain.css':('shelf-chain.css','text/css')})
        if path not in routes: self.respond(404,{'error':'页面不存在'}); return
        name,mime=routes[path]; raw=(ROOT/'public'/name).read_bytes()
        self.send_response(200); self.send_header('Content-Type',mime+'; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-cache'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        # Only same-origin browser writes, bounded bodies and parameterized SQL.
        if self.headers.get('Origin') and self.headers['Origin']!=f'http://{self.headers.get("Host")}': self.respond(403,{'error':'来源不匹配'}); return
        try:
            size=int(self.headers.get('Content-Length',0))
            if size<1 or size>4096: raise ValueError('请求大小无效')
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict): raise ValueError('请求格式无效')
            with connect() as c:
                if self.path=='/api/pitch/calculate':
                    self.respond(200,pitch_mechanism.calculate(sys.modules[__name__],c,body));return
                c.execute('BEGIN IMMEDIATE')
                if self.path in ['/api/shelf/chain/submit','/api/shelf/chain/alpha']:
                    shelf_chain.enqueue(sys.modules[__name__],c,self,body);return
                if self.path.startswith('/api/shelf/'):
                    shelf_game.post(sys.modules[__name__],c,self,body);return
                if self.path.startswith('/api/guide/'):
                    mining_guide.handle(sys.modules[__name__],c,self,body);return
                if self.path=='/api/start':
                    nickname=body.get('nickname','')
                    if not isinstance(nickname,str) or not 1<=len(nickname.strip())<=16 or re.search(r'[\x00-\x1f]',nickname): raise ValueError('昵称需为 1–16 个可见字符')
                    sid=body.get('scenarioId','fresh-01')
                    if sid not in SCENARIOS:raise ValueError('未知商品场景')
                    viewer=self.viewer(c)
                    rid=secrets.token_urlsafe(24)
                    c.execute('INSERT INTO runs(id,nickname,kind,scenario,created,completed,result,scenario_id) VALUES(?,?,?,?,?,?,?,?)',(rid,nickname.strip(),'player',HASHES[sid],now(),None,None,sid))
                    c.execute('INSERT OR IGNORE INTO browser_runs VALUES(?,?)',(viewer,rid));c.commit()
                    self.respond(201,{'meta':public_meta(sid),'session':session(c,rid),'leaderboard':board(c,sid)},rid,viewer); return
                if self.path=='/api/resume':
                    viewer=self.viewer(c);rid=body.get('runId')
                    if not isinstance(rid,str) or not c.execute('SELECT 1 FROM browser_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone():self.respond(403,{'error':'该局不属于此浏览器的保存进度'});return
                    resumed=session(c,rid);sid=resumed['scenarioId'];c.commit()
                    self.respond(200,{'meta':public_meta(sid),'session':resumed,'leaderboard':board(c,sid)},rid,viewer);return
                if self.path=='/api/order':
                    rid=self.cookie_id(); state=session(c,rid)
                    if not state: self.respond(401,{'error':'请先开始挑战'}); return
                    if body.get('runId',rid)!=rid:self.respond(409,{'error':'本局已切换，旧页面的订单未提交'});return
                    sid=state['scenarioId'];meta,history,demand,params,trajectory_hash=scenario_spec(sid)
                    task=c.execute('SELECT t.* FROM guide_tasks t JOIN guide_progress p ON p.task_id=t.id WHERE p.run_id=?',(rid,)).fetchone()
                    if task:mining_guide.assert_rules(sys.modules[__name__],task)
                    if body.get('scenarioId',sid)!=sid:self.respond(409,{'error':'本局商品已锁定，请按原商品继续'});return
                    if state['complete']: raise ValueError('本局已完成，不能继续下单')
                    if type(body.get('day')) is not int or body['day']!=state['submitted']+1: self.respond(409,{'error':'进度已更新，请刷新后重试'}); return
                    q=body.get('qty')
                    if type(q) is not int or not 0<=q<=params['maxOrder']: raise ValueError('订货量必须为 0–500 的整数')
                    orders=orders_for(c,rid)+[q]; result=replay(orders,len(orders)==len(demand),sid)
                    if result['violations']: raise ValueError('；'.join(result['violations']))
                    c.execute('INSERT INTO orders VALUES(?,?,?,?)',(rid,len(orders)-1,q,now()))
                    viewer=self.viewer(c)
                    if len(orders)==len(demand):
                        c.execute('UPDATE runs SET completed=?,result=? WHERE id=?',(now(),json.dumps(result),rid))
                        c.execute('INSERT OR IGNORE INTO report_access VALUES(?,?)',(viewer,sid))
                    c.commit(); self.respond(200,{'session':session(c,rid),'leaderboard':board(c,sid)},viewer=viewer); return
                self.respond(404,{'error':'接口不存在'})
        except (ValueError,TypeError,json.JSONDecodeError) as e: self.respond(400,{'error':str(e)})
        except Exception as e:
            print('Request error:',repr(e),flush=True); self.respond(500,{'error':'服务暂时异常，请刷新后重试'})

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--port',type=int,default=8765); ap.add_argument('--db',default=str(ROOT/'data'/'game.sqlite3')); args=ap.parse_args()
    DB=args.db; pathlib.Path(DB).parent.mkdir(parents=True,exist_ok=True); init_db()
    shelf_chain.start(sys.modules[__name__])
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    print(f'Replenishment Challenge http://127.0.0.1:{args.port} DB={DB}',flush=True)
    server.serve_forever()
