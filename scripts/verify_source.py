"""Audit the retained real rows against downloaded public source pages."""
import datetime, decimal, hashlib, json, pathlib
root=pathlib.Path(__file__).resolve().parents[1]
scenario=json.loads((root/'data/scenario.json').read_text(encoding='utf-8'))
pages=json.loads((root/'data/source-pages.json').read_text(encoding='utf-8'))
source={item['row_idx']:item['row'] for page in pages for item in page['payload']['rows']}
rows=scenario['rows']
assert len(rows)==21
for i,row in enumerate(rows):
    original={k:v for k,v in row.items() if k not in ['row_idx','units']}
    assert original==source[row['row_idx']]
    assert row['stock_hour6_22_cnt']==0 and not any(row['hours_stock_status'][6:22])
    assert row['store_id']==scenario['store'] and row['product_id']==scenario['product']
    assert row['units']==int((decimal.Decimal(str(row['sale_amount']))*100).quantize(decimal.Decimal('1'),rounding=decimal.ROUND_HALF_UP))
    if i: assert (datetime.date.fromisoformat(row['dt'])-datetime.date.fromisoformat(rows[i-1]['dt'])).days==1
result={'verified':True,'source':scenario['source'],'license':scenario['license'],'sourcePages':len(pages),'downloadedRows':len(source),'retainedRows':21,'rowIndices':[r['row_idx'] for r in rows],'store':scenario['store'],'product':scenario['product'],'historyStart':scenario['historyStart'],'challengeStart':scenario['start'],'challengeEnd':scenario['end'],'operatingHours':'06:00–22:00, night availability not required','conversion':scenario['conversion'],'imputedOrSyntheticRows':0,'scenarioHash':hashlib.sha256(json.dumps(scenario,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
(root/'evidence/provenance-validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'verified':True,'retainedRows':21,'imputedOrSyntheticRows':0}))
