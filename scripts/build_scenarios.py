"""Extract additional anonymous SKUs from retained/official rows without changing fresh-01."""
import concurrent.futures,datetime,decimal,hashlib,json,pathlib,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1];DATA=ROOT/'data'
def fetch(offset):
    url=f'https://datasets-server.huggingface.co/rows?dataset=Dingdong-Inc%2FFreshRetailNet-50K&config=default&split=train&offset={offset}&length=100'
    raw=urllib.request.urlopen(url,timeout=60).read()
    return {'url':url,'sha256':hashlib.sha256(raw).hexdigest(),'payload':json.loads(raw)}
def units(value):return int((decimal.Decimal(str(value))*100).quantize(decimal.Decimal(1),rounding=decimal.ROUND_HALF_UP))
def windows(pages):
    items=sorted({i['row_idx']:i for p in pages for i in p['payload']['rows']}.values(),key=lambda i:i['row_idx'])
    runs=[];run=[]
    for item in items:
        r=item['row'];good=r['stock_hour6_22_cnt']==0 and not any(r['hours_stock_status'][6:22])
        continuous=not run or (r['store_id'],r['product_id'])==(run[-1]['row']['store_id'],run[-1]['row']['product_id']) and (datetime.date.fromisoformat(r['dt'])-datetime.date.fromisoformat(run[-1]['row']['dt'])).days==1
        if not good or not continuous:run=[]
        if good:run.append(item)
        if len(run)>=21:
            candidate=run[-21:];values=[units(x['row']['sale_amount']) for x in candidate]
            if 5<=sum(values[:7])/7<=150 and max(values)<=500 and sum(values[7:])>0:
                runs.append(candidate)
    return runs
if __name__=='__main__':
    original=json.loads((DATA/'scenario.json').read_text(encoding='utf8'));before=hashlib.sha256((DATA/'scenario.json').read_bytes()).hexdigest()
    pages=json.loads((DATA/'source-pages.json').read_text(encoding='utf8'));extra_file=DATA/'source-pages-extra.json'
    extra=json.loads(extra_file.read_text(encoding='utf8')) if extra_file.exists() else []
    def choose():
        found=[];used={original['product']};trajectories={tuple(r['units'] for r in original['rows'][7:])}
        for window in windows(pages+extra):
            sku=window[0]['row']['product_id'];trajectory=tuple(units(x['row']['sale_amount']) for x in window[7:])
            if sku not in used and trajectory not in trajectories:
                found.append(window);used.add(sku);trajectories.add(trajectory)
                if len(found)==2:break
        return found
    selected=choose();seen={i['row_idx'] for p in pages+extra for i in p['payload']['rows']}
    for start in range(1800,9000,900):
        if len(selected)==2:break
        offsets=[i for i in range(start,start+900,100) if i not in seen]
        if not offsets:continue
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for page in pool.map(fetch,offsets):
                extra.append(page);extra_file.write_text(json.dumps(extra,ensure_ascii=False),encoding='utf8');print('Fetched',page['payload']['rows'][0]['row_idx'],flush=True)
        extra_file.write_text(json.dumps(extra,ensure_ascii=False),encoding='utf8');seen.update(i['row_idx'] for p in extra for i in p['payload']['rows']);selected=choose()
        print('Additional eligible SKUs:',len(selected),flush=True)
    if len(selected)!=2:raise RuntimeError('Could not find two additional real in-stock SKU windows')
    folder=DATA/'scenarios';folder.mkdir(exist_ok=True)
    catalog=[{'id':'fresh-01','file':'scenario.json','gameName':'小满草莓','sprite':'strawberry','gameAliasOnly':True}]
    for index,(window,name,sprite) in enumerate(zip(selected,['晨光牛奶','元气番茄'],['milk','tomato']),2):
        sid=f'fresh-0{index}';rows=[{'row_idx':i['row_idx'],**i['row'],'units':units(i['row']['sale_amount'])} for i in window]
        meta={**{k:v for k,v in original.items() if k not in ['id','title','store','product','historyStart','start','end','selection','retrieved','rows']},'id':sid,'title':name+' · 14 日补货挑战','store':rows[0]['store_id'],'product':rows[0]['product_id'],'historyStart':rows[0]['dt'],'start':rows[7]['dt'],'end':rows[-1]['dt'],'selection':'按下载原始行号顺序选择不同匿名 SKU 的 21 天连续营业有货窗口：stock_hour6_22_cnt=0 且 hours_stock_status[6:22] 全 0；前 7 天历史，后 14 天挑战，不补齐不合成。选择时仅限制游戏量级（历史日均 5–150 游戏件、窗口日需求不超过 500），不改变原始轨迹。','retrieved':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rows':rows}
        target=folder/(sid+'.json')
        if target.exists():
            existing=json.loads(target.read_text(encoding='utf8'))
            if existing['rows']!=rows:raise RuntimeError('Refusing to replace an existing scenario trajectory')
        else:target.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
        catalog.append({'id':sid,'file':'scenarios/'+sid+'.json','gameName':name,'sprite':sprite,'gameAliasOnly':True})
        print(json.dumps({'id':sid,'sku':meta['product'],'start':meta['start'],'end':meta['end'],'history':[r['units'] for r in rows[:7]],'challenge':[r['units'] for r in rows[7:]]},ensure_ascii=True))
    (DATA/'scenario-catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf8')
    assert hashlib.sha256((DATA/'scenario.json').read_bytes()).hexdigest()==before
    print('Preserved fresh-01 byte-for-byte; catalog ready',flush=True)
