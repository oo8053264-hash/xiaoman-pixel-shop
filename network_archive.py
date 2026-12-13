"""Read-only website projection of finalized PUBLIC chain evidence. No RPC or keys."""
import hashlib,json,math,pathlib,re
import mining_guide as guide
GENESIS='0x8f9cf856bf558a14440e75569c9e58594757048d7b3a84b5d25f6bd978263105'
ENDPOINT='wss://test.finney.opentensor.ai:443'
FILES=['funded-rollout-receipt.json','weights-readback.json']
def project(e,root=None):
    folder=pathlib.Path(root) if root else e.ROOT/'evidence/chain'
    raw={name:(folder/name).read_bytes() for name in FILES};a,r=[json.loads(raw[name]) for name in FILES]
    def require(ok):
        if not ok:raise ValueError('公开归档证据一致性检查未通过')
    def public_address(value):return isinstance(value,str) and re.fullmatch(r'[1-9A-HJ-NP-Za-km-z]{47,48}',value)
    require(a['status']=='public-testnet-finalized-and-independently-readback-confirmed' and r['status']=='finalized-and-readback-confirmed')
    require(a['network']['endpoint']==r['endpoint']==ENDPOINT and a['network']['genesis']==r['genesis']==GENESIS and a['network']['netuid']==r['netuid']==707)
    tx=r['receipt'];back=r['readback'];source=a['sourceOfScores']
    require(public_address(a['coldkey']) and public_address(r['validator']['hotkey']))
    require(type(a['network']['runtime']['specVersion']) is int)
    require(tx['status']=='finalized-success' and tx['environment']=='public-testnet' and tx['genesis']==GENESIS and tx['endpoint']==ENDPOINT)
    require(tx['call']['method']=='setWeights' and tx['call']['section']=='subtensorModule' and int(tx['call']['args']['netuid'])==707)
    require(any(v['section']=='system' and v['method']=='ExtrinsicSuccess' for v in tx['events']))
    require(any(v['section']=='subtensorModule' and v['method']=='WeightsSet' and v['data']==[707,0] for v in tx['events']))
    require(tx['finalizedHash']==back['atHash']==a['weights']['finalizedHash'] and tx['finalizedBlock']==back['block']==a['weights']['finalizedBlock'] and tx['txHash']==a['weights']['transactionHash'])
    require(a['weights']['readback']==back and r['submitted']['expectedStoredU16']==back['rawU16'])
    require([int(x.replace(',','')) for x in tx['call']['args']['weights']]==r['submitted']['weights'] and [int(x) for x in tx['call']['args']['dests']]==r['submitted']['dests'])
    require(a['validatorPermit'] is True and r['validatorPermit'] is True and r['validator']['uid']==0 and r['validator']['hotkey']==a['registered']['validator']['hotkey'])
    require(source['scenarioHash']==e.SCENARIO_HASH and source['audit']['passed']==77 and all(x['passed'] for x in source['audit']['checks']))
    stored=dict(back['rawU16']);total=sum(stored.values());miners=[]
    require(total>0 and set(stored)=={1,2} and all(type(uid) is int and type(value) is int and 0<=value<=65535 for uid,value in stored.items()))
    for m in r['miners']:
        require(type(m['uid']) is int and m['uid'] in [1,2] and public_address(m['hotkey']))
        result=e.replay(m['orders'],True);score=next(x for x in source['miners'] if x['uid']==m['uid'])
        require(result==m['result'] and result['passed'] and len(m['orders'])==14 and result['totalCost']==score['cost'] and m['hotkey']==score['hotkey'])
        require(stored[m['uid']]==score['relativeU16Weight'])
        normalized=next(x['weight'] for x in back['normalized'] if x['uid']==m['uid'])
        require(math.isclose(normalized,stored[m['uid']]/total,abs_tol=1e-12))
        miners.append({'uid':m['uid'],'hotkey':m['hotkey'],'role':m['role'],'submissions':14,'cost':result['totalCost'],'fillRate':result['fillRate'],'score':1/result['totalCost'],'scoreWeight':score['normalizedWeight'],'submittedU16':stored[m['uid']],'readbackU16':stored[m['uid']],'readbackWeight':normalized})
    require({m['uid'] for m in miners}=={1,2})
    score_total=sum(m['score'] for m in miners)
    require(all(math.isclose(m['scoreWeight'],m['score']/score_total,abs_tol=1e-12) for m in miners))
    require(all(abs(m['submittedU16']-round(m['score']/max(x['score'] for x in miners)*65535))<=1 for m in miners))
    require(tx['signer']==r['validator']['hotkey'])
    transactions=[]
    for label in ['create-subnet','register-miner_steady','register-miner_heavy','activate-owned-subnet','set-weights']:
        item=next(x for x in a['transactions'] if x['label']==label)
        require(item['status']=='finalized-success' and item['genesis']==GENESIS and item['environment']=='public-testnet' and any(v['section']=='system' and v['method']=='ExtrinsicSuccess' for v in item['events']))
        require(type(item['finalizedBlock']) is int and item['finalizedBlock']>0 and all(isinstance(item[k],str) and re.fullmatch(r'0x[0-9a-fA-F]{64}',item[k]) for k in ['txHash','finalizedHash']))
        transactions.append({k:item[k] for k in ['label','txHash','finalizedHash','finalizedBlock','finishedAt']})
    data={'verified':True,'kind':'archived-public-testnet-evidence','recordedAt':a['recordedAt'],'network':{'name':'Bittensor 公共测试网','netuid':707,'genesis':GENESIS,'endpoint':ENDPOINT,'recordedRuntimeSpec':a['network']['runtime']['specVersion']},
          'owner':{'coldkey':a['coldkey']},'validator':{'uid':0,'hotkey':r['validator']['hotkey'],'permitAtBlock':True},'miners':miners,
          'scenarioHash':source['scenarioHash'],'roundId':source['roundId'],'auditChecksPassed':source['audit']['passed'],
          'weights':{'txHash':tx['txHash'],'block':tx['finalizedBlock'],'blockHash':tx['finalizedHash'],'finalizedAt':tx['finishedAt'],'mode':'plaintext SetWeights','storedRawU16':back['rawU16'],'sameBlockReadback':True,'events':['subtensorModule.WeightsSet(707,0)','system.ExtrinsicSuccess']},
          'transactions':transactions,'explorer':'https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/'+str(tx['finalizedBlock']),'chainState':'https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/chainstate',
          'sourceFiles':[{'file':name,'sha256':hashlib.sha256(raw[name]).hexdigest()} for name in FILES],
          'liveRpcQueried':False,'currentGameSubmitted':False,'rewardPayoutVerified':False,
          'scope':'这是已终局确认实验的公开归档摘要，不是实时链头；普通挑战、引导和三货架新局不会自动上链；学习积分不是链上奖励。'}
    return {**data,'publicSummaryHash':guide.digest(data)}
def safe_project(e):
    try:return project(e)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,ZeroDivisionError,StopIteration):return {'verified':False,'kind':'archive-unavailable','message':'公开归档暂不可用或一致性校验未通过，未标记上链成功','liveRpcQueried':False,'currentGameSubmitted':False,'rewardPayoutVerified':False}

def local_summary(s,kind):
    if not s:return None
    guide_task=s.get('guide') or {};training=s.get('training') or {};progress=guide_task.get('progress') or {}
    chain=s.get('chain');job=chain.get('job') or {} if chain else {};confirmed=job.get('status')=='readback-confirmed'
    return {'kind':kind,'path':'/shelf' if kind=='three-shelf' else '/','id':s['id'],'nickname':s['nickname'],
            'identity':s.get('identity') or progress.get('identity') or '本地昵称席位（非链上UID）',
            'taskId':s.get('taskId') or guide_task.get('id'),'submitted':s['submitted'],'complete':s['complete'],'passed':s['passed'],
            'totalCost':s['totalCost'],'validatorReplayed':bool(training or guide_task.get('receipt') or s['complete']),
            'weightsViewed':bool(training.get('weights_seen') or progress.get('weights_seen')),
            'learningCompleted':bool(training.get('completed') or progress.get('completed')),'submittedToChain':confirmed,
            'scope':('SN707平台测试席位；本局链状态：'+job.get('status','尚未请求提交')) if chain else '本地训练记录，不自动关联SN707的链上UID，不自动提交权重。'}
