"""Local teaching workflow only. No SDK, keys, network RPC or chain writes."""
import datetime, decimal, hashlib, json, math, re, secrets

RULE_VERSION = 'replenishment-v1'
WEIGHT_VERSION = 'eligible-inverse-cost-v1'
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(value):
    # JSON numbers must survive a browser JSON.parse/stringify round trip (1.0 becomes 1).
    def canonical(v):
        if isinstance(v,dict):return {k:canonical(x) for k,x in v.items()}
        if isinstance(v,list):return [canonical(x) for x in v]
        if isinstance(v,float) and math.isfinite(v) and v.is_integer():return int(v)
        return v
    return hashlib.sha256(json.dumps(canonical(value),sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS guide_tasks(
      id TEXT PRIMARY KEY,viewer TEXT NOT NULL,scenario_id TEXT NOT NULL,published TEXT NOT NULL,snapshot TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS guide_progress(
      task_id TEXT PRIMARY KEY,run_id TEXT UNIQUE NOT NULL,identity TEXT NOT NULL,joined TEXT NOT NULL,
      validated TEXT,weights_seen TEXT,completed TEXT,receipt TEXT);
    CREATE TRIGGER IF NOT EXISTS guide_task_immutable BEFORE UPDATE ON guide_tasks
      BEGIN SELECT RAISE(ABORT,'Published training task is immutable'); END;''')

def snapshot(engine,sid):
    meta,history,demand,p,h=engine.scenario_spec(sid)
    data={'ruleVersion':RULE_VERSION,'weightVersion':WEIGHT_VERSION,'scenarioId':sid,'scenarioHash':h,
          'params':p,'learningCycleSeconds':3,'learningPointsPool':100,'objective':'先完整14天和硬约束，再满足件数/需求件数≥95%，合格后总成本越低越好',
          'scope':'同商品、同真实轨迹、同初始库存、同费用；不同场景不混排'}
    return {**data,'ruleHash':digest(data)}

def assert_rules(engine,task):
    stored=json.loads(task['snapshot'])
    if stored!=snapshot(engine,task['scenario_id']):raise ValueError('任务固定版本与当前引擎不一致，保留订单并暂停，不静默改规则')

def task_public(c,task):
    if not task:return None
    progress=c.execute('SELECT * FROM guide_progress WHERE task_id=?',(task['id'],)).fetchone()
    p={k:progress[k] for k in ['run_id','identity','joined','validated','weights_seen','completed']} if progress else None
    return {'id':task['id'],'published':task['published'],'owner':'local-owner-'+task['id'][-6:],
            'localOnly':True,'snapshot':json.loads(task['snapshot']),'progress':p,
            'receipt':json.loads(progress['receipt']) if progress and progress['receipt'] else None}

def for_run(c,rid):
    t=c.execute('SELECT t.* FROM guide_tasks t JOIN guide_progress p ON p.task_id=t.id WHERE p.run_id=?',(rid,)).fetchone()
    return task_public(c,t)

def latest(c,viewer,rid=None):
    t=c.execute('SELECT t.* FROM guide_tasks t JOIN guide_progress p ON p.task_id=t.id WHERE t.viewer=? AND p.run_id=?',(viewer,rid)).fetchone() if rid else None
    if not t:t=c.execute('SELECT * FROM guide_tasks WHERE viewer=? ORDER BY published DESC LIMIT 1',(viewer,)).fetchone()
    return task_public(c,t)

def weight_preview(samples):
    """Eligibility before reciprocal cost. No chain UID, quantization or reward amount."""
    out=[]
    for s in samples:
        r=s['result'];cost=r['totalCost']
        valid=isinstance(cost,(int,float)) and not isinstance(cost,bool) and math.isfinite(cost) and cost>=0
        eligible=bool(r['complete'] and not r['violations'] and r['soldTotal']*100>=r['demandTotal']*95 and valid)
        reason='合格' if eligible else '成本无效，降级为零权重' if not valid else '硬约束未通过' if r['violations'] or not r['complete'] else '履约不足95%'
        out.append({'id':s['id'],'identity':s.get('identity',s['id']),'label':s['label'],'eligible':eligible,'reason':reason,'cost':cost if valid else None,
                    'sold':r['soldTotal'],'demand':r['demandTotal'],'fillRate':r['fillRate'],'businessScore':0,'weight':0})
    eligible=[r for r in out if r['eligible']]
    zero=[r for r in eligible if r['cost']==0]
    mode='no-eligible' if not eligible else 'zero-cost-tie' if zero else 'inverse-cost'
    with decimal.localcontext() as ctx:
        ctx.prec=40
        if zero:
            for r in zero:r['businessScore']=1;r['weight']=float(decimal.Decimal(1)/len(zero))
        elif eligible:
            base=min(decimal.Decimal(str(r['cost'])) for r in eligible)
            values={r['id']:base/decimal.Decimal(str(r['cost'])) for r in eligible}
            total=sum(values.values())
            for r in eligible:r['businessScore']=float(1/decimal.Decimal(str(r['cost'])));r['weight']=float(values[r['id']]/total)
    return {'version':WEIGHT_VERSION,'mode':mode,'rows':out,'sum':sum(r['weight'] for r in out),
            'rule':'本原型：先过95%与硬约束，合格者业务分数=1/总成本，再在此小样本内归一化；失败权重为0。',
            'fallback':'若有合格零成本方案，仅零成本方案平分；无合格方案时全部为0，不强行均分；成本非有限或为负则剔除。',
            'scope':'local-preview-only','chainSubmitted':False,'rewardAmount':None}

def learning_settlement(weights,settled_at):
    rows=[{'identity':r['identity'],'label':r['label'],'points':math.floor(r['weight']*100),'remainder':r['weight']*100%1} for r in weights['rows']]
    left=100-sum(r['points'] for r in rows) if weights['sum'] else 0
    for row in sorted(rows,key=lambda r:(-r['remainder'],r['identity']))[:left]:row['points']+=1
    return {'settledAt':settled_at,'pool':100 if weights['sum'] else 0,'rows':[{k:v for k,v in r.items() if k!='remainder'} for r in rows],
            'rule':'按本地相对权重分配100学习积分，向下取整后按余数分配；无合格方案则不分配。仅教学示意，不是Yuma、币值或真实奖励比例。','chainSubmitted':False}

def replay_receipt(engine,c,task,progress):
    assert_rules(engine,task);sid=task['scenario_id'];rid=progress['run_id']
    run=c.execute('SELECT * FROM runs WHERE id=?',(rid,)).fetchone()
    if not run['completed']:raise ValueError('完成14天后才能使用 Validator 复算，未来需求仍在服务端')
    actual=engine.replay(engine.orders_for(c,rid),True,sid)
    if run['scenario']!=json.loads(task['snapshot'])['scenarioHash']:raise ValueError('订单轨迹与任务不符')
    samples=[{'id':'miner','identity':progress['identity'],'label':'你的 Miner 方案','runId':rid,'orders':engine.orders_for(c,rid),'result':actual}]
    for b in c.execute("SELECT * FROM runs WHERE scenario_id=? AND kind='baseline' ORDER BY id",(sid,)):
        orders=engine.orders_for(c,b['id'])
        samples.append({'id':b['id'],'label':b['nickname'],'runId':b['id'],'orders':orders,'result':engine.replay(orders,True,sid)})
    # A real policy replay on this exact window; not a fabricated demand or leaderboard entry.
    samples.append({'id':'zero-order-control','label':'零补货对照（当场复算，不入榜）','runId':None,'orders':[0]*14,'result':engine.replay([0]*14,True,sid)})
    weights=weight_preview(samples);passed=[x for x in weights['rows'] if x['eligible']]
    excluded=[x for x in weights['rows'] if not x['eligible'] and x['cost'] is not None and any(x['cost']<y['cost'] for y in passed)]
    data={'taskId':task['id'],'runId':rid,'identity':progress['identity'],'ruleHash':json.loads(task['snapshot'])['ruleHash'],
          'scenarioId':sid,'scenarioHash':run['scenario'],'validator':'local-server-replay-v1','replayedAt':now(),
          'storedResultMatches':json.loads(run['result'])==actual,'samples':samples,'weights':weights,
          'cheaperExcluded':[x['id'] for x in excluded],'localOnly':True,'chainSubmitted':False}
    if progress['completed']:data['learningSettlement']=learning_settlement(weights,progress['completed'])
    return {**data,'receiptHash':digest(data)}

def handle(engine,c,handler,body):
    viewer=handler.viewer(c);path=handler.path
    if path=='/api/guide/publish':
        sid=body.get('scenarioId')
        if not isinstance(sid,str) or sid not in engine.SCENARIOS:raise ValueError('请选择已有商品挑战')
        tid='task-'+secrets.token_hex(8)
        c.execute('INSERT INTO guide_tasks VALUES(?,?,?,?,?)',(tid,viewer,sid,now(),json.dumps(snapshot(engine,sid),ensure_ascii=False)))
        c.commit();t=c.execute('SELECT * FROM guide_tasks WHERE id=?',(tid,)).fetchone()
        handler.respond(201,{'task':task_public(c,t)},viewer=viewer);return
    tid=body.get('taskId')
    task=c.execute('SELECT * FROM guide_tasks WHERE id=? AND viewer=?',(tid,viewer)).fetchone() if isinstance(tid,str) else None
    if not task:handler.respond(403,{'error':'任务不属于本浏览器训练进度'},viewer=viewer);return
    assert_rules(engine,task)
    p=c.execute('SELECT * FROM guide_progress WHERE task_id=?',(tid,)).fetchone()
    if path=='/api/guide/join':
        if not p:
            nickname=body.get('nickname','训练店长')
            if not isinstance(nickname,str) or not 1<=len(nickname.strip())<=16 or re.search(r'[\x00-\x1f]',nickname):raise ValueError('昵称需为1–16个可见字符')
            rid=secrets.token_urlsafe(24);sid=task['scenario_id']
            c.execute('INSERT INTO runs(id,nickname,kind,scenario,created,completed,result,scenario_id) VALUES(?,?,?,?,?,?,?,?)',(rid,nickname.strip(),'player',engine.HASHES[sid],now(),None,None,sid))
            c.execute('INSERT INTO browser_runs VALUES(?,?)',(viewer,rid))
            c.execute('INSERT INTO guide_progress(task_id,run_id,identity,joined) VALUES(?,?,?,?)',(tid,rid,'local-miner-'+secrets.token_hex(4),now()))
        else:rid=p['run_id'];sid=task['scenario_id']
        c.commit();handler.respond(200,{'task':task_public(c,task),'meta':engine.public_meta(sid),'session':engine.session(c,rid),'leaderboard':engine.board(c,sid)},rid,viewer);return
    if not p:raise ValueError('请先以 Miner 加入任务')
    if path=='/api/guide/replay':
        receipt=replay_receipt(engine,c,task,p)
        c.execute('UPDATE guide_progress SET validated=?,receipt=? WHERE task_id=?',(receipt['replayedAt'],json.dumps(receipt,ensure_ascii=False),tid))
    elif path=='/api/guide/weights':
        if not p['validated']:raise ValueError('请先点击 Validator 复算')
        c.execute('UPDATE guide_progress SET weights_seen=COALESCE(weights_seen,?) WHERE task_id=?',(now(),tid))
    elif path=='/api/guide/complete':
        if not p['weights_seen']:raise ValueError('先查看本局实际权重，再对照协议激励')
        due=datetime.datetime.fromisoformat(p['weights_seen'])+datetime.timedelta(seconds=3)
        if datetime.datetime.now(datetime.timezone.utc)<due:handler.respond(409,{'error':'本地3秒模拟周期尚未结束','settlesAt':due.isoformat()},viewer=viewer);return
        settled=p['completed'] or now();receipt=json.loads(p['receipt']);receipt['learningSettlement']=learning_settlement(receipt['weights'],settled)
        receipt['receiptHash']=digest({k:v for k,v in receipt.items() if k!='receiptHash'})
        c.execute('UPDATE guide_progress SET completed=?,receipt=? WHERE task_id=?',(settled,json.dumps(receipt,ensure_ascii=False),tid))
    else:handler.respond(404,{'error':'引导接口不存在'});return
    c.commit();handler.respond(200,{'task':task_public(c,task)},viewer=viewer)
