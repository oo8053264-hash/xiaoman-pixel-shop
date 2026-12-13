"""Offline replay of the full three-shelf JSON receipt against frozen local real data."""
import json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import server,shelf_game as game,mining_guide as guide
report=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
assert report['challenge']==game.challenge(server),'Frozen challenge mismatch'
result=game.replay(server,[row['decision'] for row in report['result']['rows']],True)
assert result==report['result'],'Replay differs from report'
assert report['receiptHash']==guide.digest({k:v for k,v in report.items() if k not in ['receiptHash','nickname','training']}),'Receipt hash mismatch'
for sid,rows in report['sourceRows'].items():
    assert rows==[{k:r[k] for k in ['row_idx','dt','sale_amount','units']} for r in server.SCENARIOS[sid]['rows'][7:]],'Source rows differ'
print(json.dumps({'verified':True,'passed':result['passed'],'totalCost':result['totalCost'],'totals':result['totals']},ensure_ascii=True))
