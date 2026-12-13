"""Audit actual signed HTTP records, independent costs and public read evidence."""
import hashlib,json,math,os,pathlib,sqlite3,sys,urllib.request
from decimal import Decimal
import sr25519
from nacl.signing import VerifyKey
from scalecodec.utils.ss58 import ss58_decode
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'chain'))
from auth import payload
checks=[]
def check(name,value):
    if not value:raise AssertionError(name)
    checks.append({'check':name,'passed':True})

pub=json.loads((ROOT/'evidence/chain/identities-public.json').read_text(encoding='utf-8'));app=json.loads((ROOT/'evidence/chain/application-round.json').read_text(encoding='utf-8'));scenario=json.loads((ROOT/'data/scenario.json').read_text(encoding='utf-8'))
db=pathlib.Path(os.environ['LOCALAPPDATA'])/'OrcaReplenishmentTestnet/task-b57298-application.sqlite3'
check('authentication database outside project',ROOT not in db.resolve().parents)
c=sqlite3.connect(db);c.row_factory=sqlite3.Row
check('isolated authentication database integrity',c.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
for miner in app['miners']:
    saved=c.execute('SELECT * FROM orders WHERE round_id=? AND hotkey=? ORDER BY day',(app['roundId'],miner['hotkey'])).fetchall()
    check(miner['role']+' fourteen actual signed submissions',len(saved)==14 and [r['day'] for r in saved]==list(range(1,15)))
    for r in saved:
        headers={k.lower():v for k,v in json.loads(r['headers']).items()};raw=r['raw_body'].encode();signed=payload('POST','/v1/order',raw,headers['x-bittensor-nonce'],miner['hotkey'],pub['roles']['validator']['ss58'])
        check(miner['role']+' saved signature verifies day '+str(r['day']),sr25519.verify(bytes.fromhex(headers['x-bittensor-signature'][2:]),signed,bytes.fromhex(ss58_decode(miner['hotkey']))))
        check(miner['role']+' original signed body matches saved quantity day '+str(r['day']),json.loads(raw)=={'roundId':app['roundId'],'day':r['day'],'qty':r['qty']})
    # Cost reconstruction is independent of game.replay and uses raw source demand.
    demands=[r['units'] for r in scenario['rows'][7:]];history=[r['units'] for r in scenario['rows'][:7]];initial=max(20,math.ceil(sum(history)/7)*3);stock=initial;sold=0;lost=0;holding=Decimal(0);orders=[r['qty'] for r in saved]
    for i,d in enumerate(demands):
        stock+=orders[i-2] if i>=2 else 0;sales=min(stock,d);stock-=sales;sold+=sales;lost+=d-sales;holding+=Decimal(stock)*Decimal('.12')
    expected={'purchase':(initial+sum(orders))*2,'fixed':sum(q>0 for q in orders)*3,'holding':float(holding),'shortage':lost*8,'terminal':stock+sum(orders[-2:])}
    check(miner['role']+' independently reconstructed costs',expected==miner['result']['costs'] and round(sum(expected.values()),2)==miner['result']['totalCost'])
    check(miner['role']+' fulfillment and constraints',miner['result']['soldTotal']==sold and miner['result']['demandTotal']==sum(demands) and not miner['result']['violations'] and miner['result']['passed'])
    check(miner['role']+' UID not fabricated before registration',miner['uid'] is None)
check('normalized scores sum to one',abs(sum(m['normalizedWeight'] for m in app['miners'])-1)<1e-12)
check('lower qualified cost receives greater score',app['miners'][0]['result']['totalCost']<app['miners'][1]['result']['totalCost'] and app['miners'][0]['normalizedWeight']>app['miners'][1]['normalizedWeight'])
check('all six signed HTTP negative cases really rejected',all(s==401 for s in app['negativeTests'].values()) and len(app['negativeTests'])==6)
check('no local HTTP score mislabeled on-chain',app['chainStatus']=='not-submitted' and app['netuid'] is None)
check('public endpoint is exclusively the test endpoint',pub['endpoint']=='wss://test.finney.opentensor.ai:443')
probe=json.loads((ROOT/'evidence/chain/public-probe.json').read_text(encoding='utf-8'));check('same pinned public test genesis read',probe['genesis']==pub['expectedGenesis'])
check('subnet cost decoded as bare little-endian u64',int.from_bytes(bytes.fromhex(probe['subnetRegistrationCost']['raw'][2:]),'little')==int(probe['subnetRegistrationCost']['rao']))
# Normative v11 btauth/1 deterministic ED25519 fixture, verify only; no dev key is used on chain.
sender='5FA9nQDVg267DEd8m1ZypXLBnvN7SFxYwV7ndqSYGiN9TTpu';receiver='5FHneW46xGXgs5mUiveU4sbTyGBzmstUspZC92UhjJM694ty';body=b'{"prompt": "hello"}'
check('v11 official fixture raw-body digest',hashlib.sha256(body).hexdigest()=='341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc')
message='\n'.join(['btauth/1','ed25519','POST','/generate?stream=false',hashlib.sha256(body).hexdigest(),'1752076800000000000',sender,receiver]).encode()
signature=bytes.fromhex('1a6b631988bf1f7ea093ab9d5acf61f05c316d0b0e428b24b487b75a5f6ee0e1a56a26918fdf871b6cf09437e6588023a4ce423cf622621b2a7feee17612f704')
VerifyKey(bytes.fromhex(ss58_decode(sender))).verify(message,signature);check('v11 official ED25519 signature vector',True)
with urllib.request.urlopen('http://127.0.0.1:8765/api/state') as r:game=json.load(r)
old=json.loads((ROOT/'evidence/final-leaderboard.json').read_text(encoding='utf-8'));existing={r['id'] for r in game['leaderboard']};check('all delivered player and baseline history retained',all(r['id'] in existing for r in old))
check('local game still responds',game['meta']['commitment']==app['scenarioHash'])
out={'passed':len(checks),'checks':checks,'applicationRound':app['roundId'],'scope':'signed HTTP application audit; see funded-rollout-receipt.json for chain finality','chainTransactionsClaimed':0,'validatorPort':8877,'gamePort':8765}
(ROOT/'evidence/chain/application-validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'passed':len(checks),'realSignedSubmissions':28,'onChainSubmission':'chain receipt is checked separately'}))
