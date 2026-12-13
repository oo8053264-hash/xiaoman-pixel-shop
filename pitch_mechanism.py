"""Read-only roadshow facts and illustrative reward allocation from real saved replays."""
import math
import mining_guide as guide, network_archive, shelf_game

def sample(label,sid,result,source,identity=None,sku_totals=None):
    value={k:result[k] for k in ['complete','violations','soldTotal','demandTotal','fillRate','totalCost']}
    return {'id':sid,'label':label,'identity':identity or sid,'source':source,'result':value,'skuTotals':sku_totals or [],'passed':not value['violations'] and value['complete'] and value['soldTotal']*100>=value['demandTotal']*95}

def facts(e,c):
    proof=network_archive.safe_project(e);classic=[]
    if proof['verified']:
        for m in proof['miners']:
            r={'complete':True,'violations':[],'soldTotal':sum(e.DEMAND),'demandTotal':sum(e.DEMAND),'fillRate':m['fillRate'],'totalCost':m['cost']}
            classic.append(sample('SN707 Miner UID '+str(m['uid']),'uid-'+str(m['uid']),r,'已确认测试链实验',identity='SN707 / UID '+str(m['uid'])))
    for kind,label in [('buffer','四日库存 · 本地对照'),('daily','固定日均 · 本地基线')]:
        row=c.execute('SELECT * FROM runs WHERE id=?',('baseline-'+kind+'-'+e.SCENARIO_HASH[:12],)).fetchone()
        if row:classic.append(sample(label,'classic-'+kind,e.replay(e.orders_for(c,row['id']),True),'同轨迹真实重放'))
    league=[];h=shelf_game.challenge(e)['hash']
    for row in c.execute('SELECT * FROM shelf_runs WHERE challenge=? AND completed IS NOT NULL ORDER BY created',(h,)):
        if row['kind']=='player' and any(s['source']=='已完成本地玩家' for s in league):continue
        r=shelf_game.replay(e,shelf_game.decisions_for(c,row['id']),True);key='league-'+('player' if row['kind']=='player' else 'buffer' if '-buffer-' in row['id'] else 'daily')
        totals=[{'id':sid,'sold':t['sold'],'demand':t['demand'],'fillRate':t['fillRate'],'passed':t['passed']} for sid,t in r['totals'].items()]
        league.append(sample(row['nickname'],key,shelf_game.weight_result(r),'已完成本地玩家' if row['kind']=='player' else '同轨迹真实重放',identity=row['identity'],sku_totals=totals))
    initial=shelf_game.replay(e,[]);base=c.execute("SELECT id FROM shelf_runs WHERE kind='baseline' AND id LIKE 'shelf-buffer-%' AND challenge=?",(h,)).fetchone()
    first=shelf_game.decisions_for(c,base['id'])[0] if base else shelf_game.policy(e,[],'buffer',3)
    groups=[{'id':'classic','title':'经典单品 · 与SN707同一轨迹','hash':e.SCENARIO_HASH,'samples':classic,'defaultIds':[s['id'] for s in classic if s['id']!='classic-daily']},
            {'id':'league','title':'三货架联赛 · 每款独立过门槛','hash':h,'samples':league,'defaultIds':[s['id'] for s in league]}]
    return {'groups':groups,'rules':{'classic':e.P,'league':shelf_game.RULES},
            'sources':[{'id':sid,'store':e.SCENARIOS[sid]['store'],'sku':e.SCENARIOS[sid]['product'],'start':e.SCENARIOS[sid]['start'],'end':e.SCENARIOS[sid]['end'],'source':e.SCENARIOS[sid]['source'],'license':e.SCENARIOS[sid]['license']} for sid in shelf_game.IDS],
            'network':{'confirmed':proof['verified'],'netuid':707 if proof['verified'] else None,'block':proof['weights']['block'] if proof['verified'] else None,'rewardPayoutVerified':False},
            'inputExample':{'taskId':'<本局冻结任务ID>','challengeHash':h,'day':1,'inventoryBatches':initial['batches'],'pipeline':[],'cashAvailable':initial['cash'],'history7':{sid:[r['units'] for r in e.SCENARIOS[sid]['rows'][:7]] for sid in shelf_game.IDS},'shipping':{'normal':2,'express':1}},
            'outputExample':{'runId':'<本地会话ID>','challengeHash':h,'day':1,'decision':first},
            'implementation':{'localGame':True,'deterministicReplay':True,'signatureAuditChecks':77 if proof['verified'] else 0,'publicWeightsConfirmed':proof['verified'],'hiddenHoldout':False,'multiValidatorProduction':False,'commercialCustomersVerified':False,'realPayoutVerified':False},
            'scope':'候选均取自实际同场景回放；演示样本集合与积分预算不等于已部署链上奖励池，不改变原榜单。'}

def allocate(rows,pool):
    points=[{'id':r['id'],'points':math.floor(r['weight']*pool),'fraction':r['weight']*pool%1} for r in rows]
    remaining=pool-sum(x['points'] for x in points) if any(r['weight']>0 for r in rows) else 0
    for row in sorted(points,key=lambda x:(-x['fraction'],x['id']))[:remaining]:row['points']+=1
    return {r['id']:r['points'] for r in points}

def calculate(e,c,body):
    pool=body.get('pool',1000);group_id=body.get('group','classic');method=body.get('method','weighted');selected=body.get('selected')
    if type(pool) is not int or not 0<=pool<=10000:raise ValueError('演示预算需为0–10000整数学习积分')
    if method not in ['weighted','winner']:raise ValueError('未知分配演示方式')
    data=facts(e,c);group=next((g for g in data['groups'] if g['id']==group_id),None)
    if not group:raise ValueError('未知评测窗口')
    if not isinstance(selected,list) or len(selected)>8 or any(not isinstance(x,str) for x in selected) or len(set(selected))!=len(selected):raise ValueError('请选择不重复的实际候选方案')
    known={s['id']:s for s in group['samples']}
    if any(s not in known for s in selected):raise ValueError('候选不属于同一冻结窗口')
    chosen=[known[s] for s in selected];preview=guide.weight_preview(chosen);rows=preview['rows']
    if method=='winner':
        good=[r for r in rows if r['eligible']];best=min((r['cost'] for r in good),default=None);winners=[r for r in good if r['cost']==best]
        for r in rows:r['weight']=1/len(winners) if r in winners else 0
    points=allocate(rows,pool)
    for r in rows:
        r['points']=points[r['id']];original=known[r['id']];r['source']=original['source'];r['skuTotals']=original['skuTotals']
        if r['skuTotals'] and not r['eligible']:r['reason']='至少一个货架未达95%或硬约束未通过'
    allocated=sum(points.values())
    return {'group':group_id,'challengeHash':group['hash'],'method':method,'methodLabel':'合格逆成本加权（本原型规则）' if method=='weighted' else '赢家通吃对比（未采用，不改变现有规则）',
            'pool':pool,'allocated':allocated,'unallocated':pool-allocated,'rows':rows,'mode':preview['mode'],'isTeachingExample':True,'chainSubmitted':False,'realTokenAmount':None,
            'formula':'先完整且通过硬约束，满足件数/需求件数≥95%；s_i=1/C_i；w_i=s_i/Σs；演示积分=R×w_i，整数用最大余数分配。',
            'fallback':'合格零成本方案平分，其他为0；无合格方案不分配，预算留空；无效成本为0权重。',
            'scope':'只读路演计算，不登记成绩、不写链、不代表Yuma或真实奖励比例。'}
