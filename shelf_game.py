"""Three-shelf league: batch FIFO, perishability, shared space/cash and two delivery modes."""
import math, json, secrets, datetime, re
import mining_guide as guide
import shelf_chain
IDS=['fresh-01','fresh-02','fresh-03']
RULES={'version':'three-shelf-v1','days':14,'threshold':.95,'capacity':600,'cash':1800,'salePrice':4,
       'purchase':2,'holding':.06,'shortage':8,'spoilage':.5,'terminal':.5,'maxQty':200,
       'normal':{'lead':2,'capacity':240,'fixed':3,'perUnit':0},'express':{'lead':1,'capacity':160,'fixed':6,'perUnit':.9},
       'life':{'fresh-01':3,'fresh-02':5,'fresh-03':3}}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def challenge(e):
    data={'rules':RULES,'scenarios':{sid:e.HASHES[sid] for sid in IDS},'alignment':'按各窗口第1–14天对齐的模拟联赛组合，不是原始同一时段观测'}
    return {**data,'hash':guide.digest(data)}
def normalize(decision):
    if not isinstance(decision,dict) or set(decision)!=set(IDS):raise ValueError('每日需同时提交三个货架的完整配货决定')
    for sid,item in decision.items():
        if not isinstance(item,dict) or set(item)!=set(['qty','shipping']):raise ValueError('配货需包含数量与配送方式')
        if type(item['qty']) is not int or not 0<=item['qty']<=RULES['maxQty']:raise ValueError('每个货架订货量需为0–200整数')
        if item['shipping'] not in ['normal','express']:raise ValueError('请选择普通或加急配送')
    return decision
def empty_decision():return {sid:{'qty':0,'shipping':'normal'} for sid in IDS}
def initial(e):return {sid:e.scenario_spec(sid)[3]['initial'] for sid in IDS}
def quote(state,decision):
    normalize(decision);counts={m:sum(x['qty'] for x in decision.values() if x['shipping']==m) for m in ['normal','express']}
    purchase=sum(x['qty']*RULES['purchase'] for x in decision.values());shipping={m:sum((RULES[m]['fixed']+RULES[m]['perUnit']*x['qty']) if x['qty'] and x['shipping']==m else 0 for x in decision.values()) for m in ['normal','express']}
    committed=sum(sum(b['qty'] for b in arr) for arr in state['batches'].values())+sum(p['qty'] for p in state['pipeline']);new_qty=sum(counts.values());charge=round(purchase+sum(shipping.values()),2)
    errors=[]
    for m in counts:
        if counts[m]>RULES[m]['capacity']:errors.append(('普通' if m=='normal' else '加急')+'运力超出上限'+str(RULES[m]['capacity']))
    if committed+new_qty>RULES['capacity']:errors.append('在库、在途与新增订单合计超过600个共享仓位')
    if charge>state['cash']+.00001:errors.append('周转资金不足，减少数量或改用普通配送')
    return {'purchase':purchase,'shipping':shipping,'total':charge,'cashAfter':round(state['cash']-charge,2),'committed':committed,'newQty':new_qty,'spaceAfter':committed+new_qty,'transport':counts,'errors':errors}
def replay(e,decisions,complete=False):
    init=initial(e);batches={sid:[{'qty':init[sid],'born':0,'expires':RULES['life'][sid]-1}] for sid in IDS};pipe=[];rows=[]
    costs={'purchase':sum(init.values())*2,'normal':0,'express':0,'holding':0,'shortage':0,'spoilage':0,'terminal':0};cash=RULES['cash']-costs['purchase'];totals={sid:{'sold':0,'demand':0,'lost':0,'spoilage':0} for sid in IDS};violations=[]
    if len(decisions)>14 or complete and len(decisions)!=14:violations.append('需完整逐日提交14天')
    for day,decision in enumerate(decisions[:14]):
        opening={sid:sum(b['qty'] for b in batches[sid]) for sid in IDS};q=quote({'batches':batches,'pipeline':pipe,'cash':cash},decision)
        if q['errors']:violations.extend('第'+str(day+1)+'天：'+x for x in q['errors']);break
        daily={'purchase':q['purchase'],'normal':round(q['shipping']['normal'],2),'express':round(q['shipping']['express'],2),'holding':0,'shortage':0,'spoilage':0};cash=round(cash-q['total'],2)
        arrived=[p for p in pipe if p['due']==day];pipe=[p for p in pipe if p['due']!=day]
        for p in arrived:batches[p['sku']].append({'qty':p['qty'],'born':day,'expires':day+RULES['life'][p['sku']]-1})
        for sid,x in decision.items():
            if x['qty']:pipe.append({'sku':sid,'qty':x['qty'],'shipping':x['shipping'],'ordered':day,'due':day+RULES[x['shipping']]['lead']})
        shelves={}
        for sid in IDS:
            demand=e.SCENARIOS[sid]['rows'][day+7]['units'];arrival=sum(p['qty'] for p in arrived if p['sku']==sid);available=sum(b['qty'] for b in batches[sid]);sold=min(available,demand);left=sold
            for b in sorted(batches[sid],key=lambda x:x['born']):take=min(left,b['qty']);b['qty']-=take;left-=take
            spoiled=sum(b['qty'] for b in batches[sid] if b['expires']<=day);batches[sid]=[b for b in batches[sid] if b['qty'] and b['expires']>day];stock=sum(b['qty'] for b in batches[sid]);lost=demand-sold
            totals[sid]['sold']+=sold;totals[sid]['demand']+=demand;totals[sid]['lost']+=lost;totals[sid]['spoilage']+=spoiled
            daily['holding']+=stock*RULES['holding'];daily['shortage']+=lost*RULES['shortage'];daily['spoilage']+=spoiled*RULES['spoilage'];cash=round(cash+sold*RULES['salePrice'],2)
            shelves[sid]={'opening':opening[sid],'arrival':arrival,'demand':demand,'sold':sold,'lost':lost,'spoilage':spoiled,'stock':stock,'batches':[dict(b) for b in batches[sid]],'sourceDate':e.SCENARIOS[sid]['rows'][day+7]['dt']}
        daily={k:round(v,2) for k,v in daily.items()}
        for k,v in daily.items():costs[k]=round(costs[k]+v,2)
        rows.append({'day':day+1,'decision':decision,'arrivals':arrived,'shelves':shelves,'cash':cash,'costs':daily,'dailyCost':round(sum(daily.values()),2),'cumulative':round(sum(costs.values()),2),'pipeline':[dict(p) for p in pipe]})
    if complete:costs['terminal']=round((sum(sum(b['qty'] for b in a) for a in batches.values())+sum(p['qty'] for p in pipe))*RULES['terminal'],2)
    for t in totals.values():t['fillRate']=t['sold']/t['demand'] if t['demand'] else 1;t['passed']=complete and t['sold']*100>=t['demand']*95
    return {'rows':rows,'batches':batches,'pipeline':pipe,'cash':cash,'costs':costs,'totalCost':round(sum(costs.values()),2),'totals':totals,'complete':complete,'violations':violations,'passed':complete and len(rows)==14 and not violations and all(t['passed'] for t in totals.values()),'soldTotal':sum(t['sold'] for t in totals.values()),'demandTotal':sum(t['demand'] for t in totals.values()),'lostTotal':sum(t['lost'] for t in totals.values())}

def policy(e,decisions,kind='buffer',factor=2):
    state=replay(e,decisions);day=len(decisions);cart=empty_decision()
    if day>=13:return cart
    choices=[]
    for sid in IDS:
        known=[r['units'] for r in e.SCENARIOS[sid]['rows'][:7]]+[r['shelves'][sid]['demand'] for r in state['rows']]
        peak=max(known[-7:]);mean=math.ceil(sum(known[-7:])/7);stock=sum(b['qty'] for b in state['batches'][sid]);today=sum(p['qty'] for p in state['pipeline'] if p['sku']==sid and p['due']==day);position=stock+sum(p['qty'] for p in state['pipeline'] if p['sku']==sid)
        if kind=='daily':mode='normal';qty=mean if day<12 else 0
        else:
            mode='normal' if stock+today>=peak*2 else 'express';target=math.ceil(peak*(factor+1 if mode=='normal' else factor));qty=max(0,target-position)
            if day+RULES[mode]['lead']>=14:qty=0
        choices.append((position/max(1,peak),sid,min(200,qty),mode))
    for _,sid,qty,mode in sorted(choices):
        for number in range(qty,-1,-1):
            trial={k:dict(v) for k,v in cart.items()};trial[sid]={'qty':number,'shipping':mode}
            if not quote(state,trial)['errors']:cart=trial;break
    return cart

def decisions_for(c,rid):
    rows=c.execute('SELECT day,decision FROM shelf_decisions WHERE run_id=? ORDER BY day',(rid,)).fetchall()
    if [r['day'] for r in rows]!=list(range(len(rows))):raise ValueError('三货架逐日决策顺序异常')
    return [json.loads(r['decision']) for r in rows]
def init(e,c):
    c.executescript('''CREATE TABLE IF NOT EXISTS shelf_challenges(hash TEXT PRIMARY KEY,snapshot TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS shelf_runs(id TEXT PRIMARY KEY,nickname TEXT NOT NULL,kind TEXT NOT NULL,challenge TEXT NOT NULL,created TEXT NOT NULL,completed TEXT,phase TEXT NOT NULL,result TEXT,training TEXT,task_id TEXT NOT NULL,identity TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS shelf_decisions(run_id TEXT NOT NULL,day INTEGER NOT NULL,decision TEXT NOT NULL,created TEXT NOT NULL,PRIMARY KEY(run_id,day));
    CREATE TABLE IF NOT EXISTS browser_shelf_runs(viewer TEXT NOT NULL,run_id TEXT NOT NULL,PRIMARY KEY(viewer,run_id));
    CREATE TRIGGER IF NOT EXISTS shelf_challenge_immutable BEFORE UPDATE ON shelf_challenges BEGIN SELECT RAISE(ABORT,'League challenge is immutable'); END;''')
    frozen=challenge(e);h=frozen['hash'];old=c.execute('SELECT snapshot FROM shelf_challenges WHERE hash=?',(h,)).fetchone()
    if old and json.loads(old[0])!=frozen:raise RuntimeError('联赛固定规则不匹配，拒绝覆盖')
    c.execute('INSERT OR IGNORE INTO shelf_challenges VALUES(?,?)',(h,json.dumps(frozen,ensure_ascii=False)))
    for kind,label in [('daily','基线 · 普通日均配货'),('buffer','基线 · 稳供混合配送')]:
        rid='shelf-'+kind+'-'+h[:12]
        if c.execute('SELECT 1 FROM shelf_runs WHERE id=?',(rid,)).fetchone():continue
        decisions=[]
        for d in range(14):decisions.append(policy(e,decisions,kind,3))
        result=replay(e,decisions,True)
        c.execute('INSERT INTO shelf_runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',(rid,label,'baseline',h,now(),now(),'night',json.dumps(result),None,'owner-fixed-'+h[:12],'local-shelf-'+kind))
        for d,x in enumerate(decisions):c.execute('INSERT INTO shelf_decisions VALUES(?,?,?,?)',(rid,d,json.dumps(x),now()))
def board(e,c):
    h=challenge(e)['hash'];rows=[]
    for r in c.execute('SELECT * FROM shelf_runs WHERE challenge=? AND completed IS NOT NULL',(h,)):
        result=replay(e,decisions_for(c,r['id']),True)
        rows.append({'id':r['id'],'nickname':r['nickname'],'kind':r['kind'],'passed':result['passed'],'totals':result['totals'],'totalCost':result['totalCost'],'completed':r['completed']})
    rows.sort(key=lambda r:(not r['passed'],r['totalCost'] if r['passed'] else -min(t['fillRate'] for t in r['totals'].values()),r['completed'],r['id']))
    rank=0
    for r in rows:
        if r['passed']:rank+=1;r['rank']=rank
        else:r['rank']=None
    return rows
def session(e,c,rid):
    run=c.execute('SELECT * FROM shelf_runs WHERE id=? AND kind=?',(rid,'player')).fetchone() if rid else None
    if not run:return None
    if run['challenge']!=challenge(e)['hash']:raise ValueError('该联赛版本已冻结，当前引擎版本不匹配，保留记录并暂停')
    decisions=decisions_for(c,rid);result=replay(e,decisions,bool(run['completed']))
    return {**result,'id':rid,'nickname':run['nickname'],'identity':run['identity'],'taskId':run['task_id'],'challengeHash':run['challenge'],'phase':run['phase'],'submitted':len(decisions),'day':min(14,len(decisions)+1),'plan':policy(e,decisions,'buffer',3) if len(decisions)<14 else empty_decision(),'training':json.loads(run['training']) if run['training'] else None,'chain':shelf_chain.public_status(c,rid)}
def meta(e):return {'challenge':challenge(e),'products':[e.public_meta(sid) for sid in IDS],'rules':RULES,'initial':initial(e),'cashMeaning':'资金只扣采购及配送、销售4/件回款；持有、缺货、损耗和期末费计评分成本，不重复扣周转现金；销售收入不冲减成本排名。'}
def public_state(e,c,viewer,rid):
    owned=c.execute('SELECT 1 FROM browser_shelf_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone() if rid else None
    s=session(e,c,rid) if owned else None
    return {'meta':meta(e),'session':s,'leaderboard':board(e,c),'recentRuns':[dict(r) for r in c.execute('SELECT r.id,r.nickname,r.completed,r.phase FROM shelf_runs r JOIN browser_shelf_runs b ON b.run_id=r.id WHERE b.viewer=? ORDER BY r.created DESC',(viewer,))]}
def weight_result(r):
    return {'complete':r['complete'],'violations':r['violations']+([] if r['passed'] else ['逐货架95%履约未通过']),'soldTotal':r['soldTotal'],'demandTotal':r['demandTotal'],'fillRate':r['soldTotal']/r['demandTotal'] if r['demandTotal'] else 1,'totalCost':r['totalCost']}
def receipt(e,c,run):
    r=replay(e,decisions_for(c,run['id']),True);samples=[{'id':'miner','identity':run['identity'],'label':'你的三货架 Miner','result':weight_result(r)}]
    for b in c.execute("SELECT * FROM shelf_runs WHERE challenge=? AND kind='baseline' ORDER BY id",(run['challenge'],)):
        br=replay(e,decisions_for(c,b['id']),True);samples.append({'id':b['id'],'identity':b['identity'],'label':b['nickname'],'result':weight_result(br)})
    value={'runId':run['id'],'taskId':run['task_id'],'challenge':challenge(e),'meta':meta(e),'validator':'three-shelf-server-replay-v1','replayedAt':now(),'result':r,'storedResultMatches':r==json.loads(run['result']),'weights':guide.weight_preview(samples),'localOnly':True,'chainSubmitted':False,
           'sourceRows':{sid:[{k:row[k] for k in ['row_idx','dt','sale_amount','units']} for row in e.SCENARIOS[sid]['rows'][7:]] for sid in IDS}}
    chain=shelf_chain.public_status(c,run['id'])
    if chain:value.update({'chain':chain,'localOnly':False,'chainSubmitted':bool(chain['job'] and chain['job']['status']=='readback-confirmed')})
    return {**value,'receiptHash':guide.digest(value)}
def get(e,c,handler,path):
    viewer=handler.viewer(c);rid=handler.cookie_id('shelf_run')
    if path=='/api/shelf/state':c.commit();handler.respond(200,public_state(e,c,viewer,rid),viewer=viewer);return
    if path.startswith('/api/shelf/report/'):
        target=path.removeprefix('/api/shelf/report/');run=c.execute('SELECT * FROM shelf_runs WHERE id=? AND completed IS NOT NULL',(target,)).fetchone()
        allowed=c.execute('SELECT 1 FROM shelf_runs r JOIN browser_shelf_runs b ON b.run_id=r.id WHERE b.viewer=? AND r.completed IS NOT NULL AND r.challenge=?',(viewer,challenge(e)['hash'])).fetchone()
        if not allowed:handler.respond(403,{'error':'完成三货架联赛后才能查看完整真实轨迹'});return
        if not run or run['challenge']!=challenge(e)['hash']:handler.respond(404,{'error':'未找到本版本成绩'});return
        c.commit();handler.respond(200,{'nickname':run['nickname'],**receipt(e,c,run),'training':json.loads(run['training']) if run['training'] else None},viewer=viewer);return
    handler.respond(404,{'error':'联赛接口不存在'})
def post(e,c,handler,body):
    viewer=handler.viewer(c);path=handler.path;rid=handler.cookie_id('shelf_run')
    if path=='/api/shelf/start':
        mode=body.get('networkMode','local')
        if mode not in ['local','sn707']:raise ValueError('未知实战模式')
        if mode=='sn707':shelf_chain.require_origin(handler)
        name=body.get('nickname','')
        if not isinstance(name,str) or not 1<=len(name.strip())<=16 or re.search(r'[\x00-\x1f]',name):raise ValueError('昵称需为1–16个可见字符')
        rid=secrets.token_urlsafe(24);h=challenge(e)['hash']
        c.execute('INSERT INTO shelf_runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',(rid,name.strip(),'player',h,now(),None,'morning',None,None,'shelf-task-'+secrets.token_hex(6),'local-shelf-miner-'+secrets.token_hex(4)))
        if mode=='sn707':shelf_chain.bind(e,c,rid)
        c.execute('INSERT INTO browser_shelf_runs VALUES(?,?)',(viewer,rid));c.commit();handler.respond(201,public_state(e,c,viewer,rid),viewer=viewer,shelf_cookie=rid);return
    if path=='/api/shelf/resume':rid=body.get('runId')
    owned=c.execute('SELECT 1 FROM browser_shelf_runs WHERE viewer=? AND run_id=?',(viewer,rid)).fetchone() if isinstance(rid,str) else None
    if not owned:handler.respond(403,{'error':'请先开始或恢复本浏览器的三货架联赛'});return
    run=c.execute('SELECT * FROM shelf_runs WHERE id=?',(rid,)).fetchone();s=session(e,c,rid)
    if body.get('runId',rid)!=rid or body.get('challengeHash',run['challenge'])!=run['challenge']:handler.respond(409,{'error':'联赛或席位已变更，旧页面未提交'});return
    if path=='/api/shelf/order':
        if s['complete'] or s['phase']!='morning' or type(body.get('day')) is not int or body['day']!=s['day']:handler.respond(409,{'error':'先查看当日账单并继续，或刷新恢复正确营业日'});return
        x=normalize(body.get('decision'));q=quote(s,x)
        if q['errors']:raise ValueError('；'.join(q['errors']))
        decisions=decisions_for(c,rid)+[x];r=replay(e,decisions,len(decisions)==14)
        if r['violations']:raise ValueError('；'.join(r['violations']))
        c.execute('INSERT INTO shelf_decisions VALUES(?,?,?,?)',(rid,len(decisions)-1,json.dumps(x),now()))
        c.execute('UPDATE shelf_runs SET phase=?,completed=?,result=? WHERE id=?',('night',now() if len(decisions)==14 else None,json.dumps(r) if len(decisions)==14 else None,rid))
    elif path=='/api/shelf/quote':handler.respond(200,quote(s,body.get('decision')),viewer=viewer);return
    elif path=='/api/shelf/continue':
        if s['complete'] or s['phase']!='night':handler.respond(409,{'error':'当前不能进入下一天'});return
        c.execute("UPDATE shelf_runs SET phase='morning' WHERE id=?",(rid,))
    elif path=='/api/shelf/replay':
        if not s['complete']:raise ValueError('完成14天后才能独立复算')
        old=json.loads(run['training']) if run['training'] else {};r=receipt(e,c,run);t={**old,'receipt':r,'validated':r['replayedAt']}
        if old.get('completed'):t['points']=guide.learning_settlement(r['weights'],old['completed'])
        c.execute('UPDATE shelf_runs SET training=? WHERE id=?',(json.dumps(t),rid))
    elif path in ['/api/shelf/weights','/api/shelf/settle']:
        t=json.loads(run['training']) if run['training'] else None
        if not t:raise ValueError('先点击Validator真实复算')
        if path.endswith('/weights'):t['weights_seen']=t.get('weights_seen') or now()
        else:
            if not t.get('weights_seen'):raise ValueError('先查看按Miner身份分配的权重')
            if (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(t['weights_seen'])).total_seconds()<3:handler.respond(409,{'error':'3秒本地模拟周期尚未结束'});return
            t['completed']=t.get('completed') or now();t['points']=guide.learning_settlement(t['receipt']['weights'],t['completed'])
        c.execute('UPDATE shelf_runs SET training=? WHERE id=?',(json.dumps(t),rid))
    elif path!='/api/shelf/resume':handler.respond(404,{'error':'联赛接口不存在'});return
    c.commit();handler.respond(200,public_state(e,c,viewer,rid),viewer=viewer,shelf_cookie=rid if path.endswith('/resume') else None)
