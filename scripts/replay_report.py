"""Verify a downloaded JSON receipt without trusting its reported totals."""
import json, pathlib, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import server

report=json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
sid=report.get('scenarioId') or server.HASH_TO_ID.get(report['scenarioHash'])
assert sid in server.SCENARIOS and report['scenarioHash']==server.HASHES[sid], 'Scenario hash mismatch'
replayed=server.replay([r['order'] for r in report['result']['rows']],True,sid)
assert replayed==report['result'], 'Replay differs from receipt'
print(json.dumps({'verified':True,'passed':replayed['passed'],'totalCost':replayed['totalCost'],'fillRate':replayed['fillRate']}))
