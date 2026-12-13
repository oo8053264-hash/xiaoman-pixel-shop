"""Fetch real source rows, retain an in-stock continuous series, never impute demand."""
import concurrent.futures, datetime, decimal, hashlib, json, pathlib, urllib.request, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEST = ROOT / 'data'
DEST.mkdir(exist_ok=True)
BASE = 'https://datasets-server.huggingface.co/rows?dataset=Dingdong-Inc%2FFreshRetailNet-50K&config=default&split=train&offset={}&length=100'

def fetch(offset):
    url = BASE.format(offset)
    raw = urllib.request.urlopen(url, timeout=60).read()
    return {'url': url, 'sha256': hashlib.sha256(raw).hexdigest(), 'payload': json.loads(raw)}

if __name__ == '__main__':
    if (DEST / 'source-pages.json').exists() and '--refresh' not in sys.argv:
        pages = json.loads((DEST / 'source-pages.json').read_text(encoding='utf-8'))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            pages = list(pool.map(fetch, range(0, 1800, 100)))
    (DEST / 'source-pages.json').write_text(json.dumps(pages, ensure_ascii=False), encoding='utf-8')
    rows = [item for page in pages for item in page['payload']['rows']]
    run = []
    selected = None
    for item in rows:
        row = item['row']
        good = row['stock_hour6_22_cnt'] == 0 and not any(row['hours_stock_status'][6:22])
        continuous = not run or (row['store_id'], row['product_id']) == (run[-1]['row']['store_id'], run[-1]['row']['product_id']) and (datetime.date.fromisoformat(row['dt']) - datetime.date.fromisoformat(run[-1]['row']['dt'])).days == 1
        if not good or not continuous:
            run = []
        if good:
            run.append(item)
        if len(run) >= 21 and sum(x['row']['sale_amount'] for x in run[:7]) > 0:
            selected = run[:21]
            break
    if not selected:
        raise RuntimeError('No continuous fully in-stock 21-day window in downloaded rows')
    def units(v):
        return int((decimal.Decimal(str(v)) * 100).quantize(decimal.Decimal('1'), rounding=decimal.ROUND_HALF_UP))
    meta = {'id':'fresh-01', 'title':'生鲜单品 · 14 日补货挑战', 'dataset':'Dingdong-Inc/FreshRetailNet-50K', 'source':'https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K', 'license':'CC BY 4.0', 'licenseUrl':'https://creativecommons.org/licenses/by/4.0/', 'attribution':'Dingdong-Inc (2025), FreshRetailNet-50K', 'split':'train', 'store':selected[0]['row']['store_id'], 'product':selected[0]['row']['product_id'], 'historyStart':selected[0]['row']['dt'], 'start':selected[7]['row']['dt'], 'end':selected[-1]['row']['dt'], 'conversion':'游戏需求 = ROUND_HALF_UP(sale_amount × 100)。原始销量已由发布方全局归一化；游戏件数不是原始实际件数。', 'selection':'按下载的原始行序，选首个 21 天连续、同店同商品、stock_hour6_22_cnt=0 且 hours_stock_status[6:22] 全为 0 的营业时段有货窗口；不要求夜间有货。前 7 天作已知历史，后 14 天作挑战；不填补、不合成。', 'retrieved':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'rows':[{'row_idx':i['row_idx'], **i['row'], 'units':units(i['row']['sale_amount'])} for i in selected]}
    (DEST / 'scenario.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in meta.items() if k!='rows'},ensure_ascii=False))
    print('History:', [r['units'] for r in meta['rows'][:7]], 'Challenge:',[r['units'] for r in meta['rows'][7:]])
