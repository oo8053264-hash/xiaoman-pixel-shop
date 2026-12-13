"""Run policies using only the seven-day history and revealed past demand."""
import json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import shelf_game as g,server
results=[]
for kind in ['daily','buffer']:
    for factor in [1.5,2,2.5,3]:
        decisions=[]
        for day in range(14):decisions.append(g.policy(server,decisions,kind,factor))
        r=g.replay(server,decisions,True)
        results.append({'kind':kind,'factor':factor,'passed':r['passed'],'totalCost':r['totalCost'],'totals':r['totals'],'decisions':decisions,'result':r})
        print(kind,factor,r['passed'],r['totalCost'],[(sid,round(x['fillRate'],4),x['spoilage']) for sid,x in r['totals'].items()])
(ROOT/'evidence/three-shelf/calibration.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
