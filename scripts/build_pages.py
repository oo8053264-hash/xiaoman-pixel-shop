"""Curated static GitHub Pages release. Never copies runtime directories or credentials."""
import argparse,contextlib,datetime,hashlib,html,json,pathlib,re,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def write_json(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def safe(value):
    forbidden={'orders','sourceRows','sale_amount','signature','mnemonic','privateKey','seed','viewer','cookie','decision','inventoryBatches','pipeline','history7'}
    # Known-state I/O examples are allowed only in the pitch snapshot, examined separately.
    def check(v):
        if isinstance(v,dict):
            for k,x in v.items():
                if k in forbidden:raise ValueError('Private/raw field in release: '+k)
                check(x)
        elif isinstance(v,list):
            for x in v:check(x)
    check(value)
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--repo',default='xiaoman-pixel-shop');parser.add_argument('--snapshot-local',action='store_true');args=parser.parse_args()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}',args.repo):raise ValueError('Invalid Pages repository name')
    base='/'+args.repo+'/';output=ROOT/'docs';public=ROOT/'evidence/public';public.mkdir(parents=True,exist_ok=True)
    if args.snapshot_local:
        import server,pitch_mechanism,network_archive
        server.DB=ROOT/'data/game.sqlite3'
        with contextlib.closing(server.connect()) as c:facts=pitch_mechanism.facts(server,c)
        for group in facts['groups']:
            for sample in group['samples']:
                if sample['source']=='已完成本地玩家':sample['label']='已完成试玩样例（匿名）';sample['identity']='archived-local-player'
                elif sample['identity'].startswith('local-'):sample['identity']='archived-'+sample['id']
        proof=network_archive.project(server)
        raw=read(ROOT/'evidence/web-sn707/independent-chain-readback.json')
        web={k:raw[k] for k in ['verified','readOnly','checkedAt','endpoint','genesis','netuid','challengeHash','decisionHash','txHash','block','blockHash','extrinsicIndex','validatorHotkey','validatorUid','signerNonce','validatorPermitAtBlock','call','feeRao','miners','rawU16','normalized','events','runRewardVerified']}
        if not web['verified'] or web['block']!=8650702 or web['rawU16']!=[[1,65535],[2,65535]]:raise ValueError('Unexpected public web-run evidence')
        # Aggregate records only; no raw source rows, orders, browser identities or runtime files.
        safe(proof);safe(web);safe({k:v for k,v in facts.items() if k not in ['inputExample','outputExample']})
        if facts['inputExample']['day']!=1 or any(len(x)!=7 for x in facts['inputExample']['history7'].values()):raise ValueError('Only D1 known-state examples may be published')
        write_json(public/'pitch-facts.json',facts);write_json(public/'network-proof.json',proof);write_json(public/'web-chain-proof.json',web)
    for name in ['pitch-facts.json','network-proof.json','web-chain-proof.json']:
        if not (public/name).exists():raise ValueError('First create reviewed local snapshots with --snapshot-local')
    output.mkdir(exist_ok=True);assets=output/'assets';assets.mkdir(exist_ok=True);snapshots=output/'snapshots';snapshots.mkdir(exist_ok=True)
    for name in ['pitch-facts.json','network-proof.json','web-chain-proof.json']:write_json(snapshots/name,read(public/name))
    write_json(snapshots/'network-context.json',{'classic':None,'advanced':None,'autoChainSubmission':False,'scope':'static-public-archive'})
    def rewrite(text):
        for original,target in [('/api/pitch/facts',base+'snapshots/pitch-facts.json'),('/api/network/proof',base+'snapshots/network-proof.json'),('/api/network/context',base+'snapshots/network-context.json')]:text=text.replace(original,target)
        text=text.replace("fetch('/api/pitch/calculate',",'window.StaticDemo.request(')
        for name in ['style.css','pitch.css','network.css','pitch.js','network.js']:
            text=text.replace('/'+name,base+'assets/'+name)
        text=text.replace('href="/shelf"','href="http://127.0.0.1:8765/shelf" target="_blank" rel="noreferrer"')
        text=text.replace('href="/?guide=1"','href="http://127.0.0.1:8765/?guide=1" target="_blank" rel="noreferrer"')
        text=text.replace('href="/"','href="'+base+'"')
        text=re.sub(r'(["\'])/pitch(?=[?#"\'])',lambda m:m[1]+base+'pitch/',text)
        text=re.sub(r'(["\'])/network(?=[?#"\'])',lambda m:m[1]+base+'network/',text)
        return text
    for name in ['style.css','pitch.css','network.css']:(assets/name).write_text((ROOT/'public'/name).read_text(encoding='utf8'),encoding='utf8')
    pitch=rewrite((ROOT/'public/pitch.js').read_text(encoding='utf8'))
    pitch=pitch.replace('服务端真实回放计算','已复算快照进行本地分配演示').replace('正在读取真实回放与机制参数','正在读取发布时已核验快照')
    pitch=pitch.replace('同一评测窗口','同一评测窗口（发布时快照）').replace('本页接口重新回放','发布前已复算')
    (assets/'pitch.js').write_text(pitch,encoding='utf8')
    network=rewrite((ROOT/'public/network.js').read_text(encoding='utf8'))
    network=network.replace('会在本页接口重新回放核对','已经在发布前由服务端重放核对；本静态页只读取汇总快照').replace('本页读取归档并重放核对','静态页读取发布时已核验归档')
    network=network.replace('重新核对公开证据与评分','重新读取发布快照').replace('已重新核对归档、保存订单的评分与同块读回。','已读取发布时核验快照，未实时查询RPC或重新服务端复算。').replace('你这局的链路','本机游戏入口')
    network=network.replace('这个浏览器还没有正在进行的本地补货任务。可以先当Owner发布任务，再以Miner身份经营。','线上静态页不读取本机玩家记录。完整游戏需在启动8765服务的电脑上打开。')
    (assets/'network.js').write_text(network,encoding='utf8')
    for source,target in [('static-demo.js','static-demo.js'),('site.css','site.css'),('web-proof.js','web-proof.js')]:
        (assets/target).write_text((ROOT/'deploy/github-pages'/source).read_text(encoding='utf8'),encoding='utf8')
    banner='<aside class="publish-banner">GitHub Pages · 静态路演与公开凭证归档 ｜ 奖励为快照分配演示，不运行游戏后端或签名 ｜ <a href="'+base+'chain/">查看网页实战已确认交易 ↗</a></aside>'
    for route,name in [('pitch','pitch.html'),('network','network.html')]:
        text=rewrite((ROOT/'public'/name).read_text(encoding='utf8'))
        text=text.replace('<head>','<head><base href="'+base+'">').replace('</head>','<link rel="stylesheet" href="'+base+'assets/site.css"></head>')
        if route=='pitch':text=text.replace('<script defer src="'+base+'assets/pitch.js">','<script defer src="'+base+'assets/static-demo.js"></script><script defer src="'+base+'assets/pitch.js">')
        text=text.replace('<nav>','<nav><a href="'+base+'chain/">网页实战凭证</a>').replace('实际试玩','本机游戏').replace('经典挑战','路演首页')
        text=re.sub(r'(<body[^>]*>)',lambda m:m[0]+banner,text,count=1)
        folder=output/route;folder.mkdir(exist_ok=True);(folder/'index.html').write_text(text,encoding='utf8')
        if route=='pitch':(output/'index.html').write_text(text,encoding='utf8')
    folder=output/'chain';folder.mkdir(exist_ok=True)
    (folder/'index.html').write_text('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><base href="'+base+'"><title>小满像素铺 · 网页实战链凭证</title><link rel="stylesheet" href="assets/style.css"><link rel="stylesheet" href="assets/site.css"><script defer src="assets/web-proof.js"></script></head><body>'+banner+'<main class="publish-proof" id="web-proof">正在读取已确认公开凭证…</main></body></html>',encoding='utf8')
    (output/'.nojekyll').write_text('',encoding='utf8')
    manifest={'kind':'static-roadshow-public-archive','repository':args.repo,'base':base,'generatedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'backendHosted':False,'privateKeysIncluded':False,'sourceSnapshots':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(public.glob('*.json'))}}
    write_json(output/'release.json',manifest);print(json.dumps({'output':str(output),'base':base,'files':len(list(output.rglob('*.*'))),'snapshots':manifest['sourceSnapshots']}))
if __name__=='__main__':main()
