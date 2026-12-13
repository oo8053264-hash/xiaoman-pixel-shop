"""Read-only regression/evidence audit, never launches signing or resubmits a job."""
import contextlib,json,pathlib,sqlite3,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,shelf_chain as sc,mining_guide as guide
OUT=ROOT/'evidence/web-sn707';rid=json.loads((OUT/'browser-run.json').read_text(encoding='utf8'))['runId'];server.DB=ROOT/'data/game.sqlite3';checks=[]
def check(label,ok):checks.append({'check':label,'passed':bool(ok)});assert ok,label
backup=sorted((ROOT/'data/backups').glob('web-sn707-*/before.sqlite3'))[-1]
with contextlib.closing(sqlite3.connect(backup)) as old,contextlib.closing(server.connect()) as c:
    for table, in old.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        before=old.execute('SELECT * FROM '+table).fetchall();current=[tuple(x) for x in c.execute('SELECT * FROM '+table)]
        check('all old '+table+' records preserved',all(x in current for x in before))
    actual=sc.score(server,c,rid);state=sc.public_status(c,rid);job=state['job'];proof=json.loads((OUT/'independent-chain-readback.json').read_text(encoding='utf8'))
    check('run is completed real league decisions',len(c.execute('SELECT * FROM shelf_decisions WHERE run_id=?',(rid,)).fetchall())==14)
    check('frozen actual replay and stored result agree',actual['storedResultMatches'] and actual['passed'] and actual['decisionHash']==proof['decisionHash'])
    check('live actual and same-window control have true cost6404.72',all(s['cost']==6404.72 and s['weight']==.5 for s in actual['samples']))
    check('on-chain same-run job persisted confirmed',job['status']=='readback-confirmed' and c.execute('SELECT status FROM shelf_chain_jobs WHERE run_id=?',(rid,)).fetchone()[0]=='readback-confirmed')
    check('one job, one archived transaction only',c.execute('SELECT COUNT(*) FROM shelf_chain_jobs WHERE run_id=?',(rid,)).fetchone()[0]==1 and len(list((ROOT/'evidence/chain').glob('tx-shelf-'+rid+'-*.json')))==1)
    check('new exact tx final block8650702',proof['verified'] and proof['block']==8650702 and proof['txHash']==job['txHash'])
    check('independent canonical block and event match',proof['blockHash']==job['receipt']['finalizedHash'] and any(e['method']=='ExtrinsicSuccess' for e in proof['events']))
    check('actual Validator hotkey nonce2 and permit',proof['signerNonce']==2 and proof['validatorPermitAtBlock'] and proof['validatorUid']==0)
    check('registered UID1 and2 match frozen bindings',[m['uid'] for m in proof['miners']]==[state['seat']['uid'],state['seat']['baseline_uid']]==[1,2])
    check('expected u16 and independent readback agree',proof['rawU16']==job['readback']['rawU16']==[[1,65535],[2,65535]])
    check('normalized weights are separate from reward claim',[m['weight'] for m in proof['normalized']]==[.5,.5] and not proof['runRewardVerified'])
    check('all required progress transitions have actual events',all(x in [e['status'] for e in job['events']] for x in ['replayed','queued','broadcast','finalized','readback-confirmed']))
    check('release explicitly authorized before signing',json.loads((ROOT/'data/sn707-write-window.json').read_text())['authorizedAt']<job['receipt']['startedAt'])
    check('Alpha is separately queried without fabricated run reward',job['alpha']['status']=='read-only-snapshot' and not job['alpha']['attributionVerified'] and job['alpha']['runReward'] is None)
    check('fee preserved as actual test-chain fee',proof['feeRao']=='0')
    check('browser desktop/mobile full game evidence passes',json.loads((OUT/'browser-validation.json').read_text())['passed']==10)
    check('no signer lock remains after finalization',not (ROOT/'data/sn707-validator.lock').exists())
    check('SQLite tables are additive only',all(c.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?',('table',t)).fetchone() for t in ['runs','orders','shelf_runs','shelf_decisions','guide_tasks','guide_progress']))
(OUT/'evidence-audit.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'backup':str(backup),'runId':rid},ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':len(checks),'txHash':proof['txHash'],'block':proof['block']}))
