"""Public release boundary and static/server allocation comparison. Read-only DB."""
import contextlib,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import server,pitch_mechanism as p
server.DB=ROOT/'data/game.sqlite3';work=ROOT/'.publish-work';work.mkdir(exist_ok=True);facts=json.loads((ROOT/'evidence/public/pitch-facts.json').read_text(encoding='utf8'));vectors=[]
with contextlib.closing(server.connect()) as c:
    for group in facts['groups']:
        for selected in [group['defaultIds'],[s['id'] for s in group['samples'] if not s['passed']],[]]:
            for pool in [0,1,999,1000,2000,10000]:
                for method in ['weighted','winner']:
                    body={'group':group['id'],'selected':selected,'pool':pool,'method':method};vectors.append({'body':body,'expected':p.calculate(server,c,body)})
(work/'allocation-vectors.json').write_text(json.dumps(vectors),encoding='utf8');subprocess.run(['node','tests/pages_allocation.cjs'],cwd=ROOT,check=True)
all_files=[x for x in (ROOT/'docs').rglob('*') if x.is_file()]
assert all(x.suffix in ['.html','.js','.css','.json',''] or x.name=='.nojekyll' for x in all_files)
assert not any(x.suffix in ['.sqlite3','.dpapi','.log','.key','.pem'] for x in all_files)
for filename in ['network-proof.json','web-chain-proof.json']:
    value=json.loads((ROOT/'docs/snapshots'/filename).read_text(encoding='utf8'));serialized=json.dumps(value)
    assert all('"'+key+'"' not in serialized for key in ['orders','sourceRows','sale_amount','signature','privateKey','seed','viewer','cookie','runId'])
assert '已完成试玩样例（匿名）' in (ROOT/'docs/snapshots/pitch-facts.json').read_text(encoding='utf8')
assert all('ghp_' not in x.read_text(encoding='utf8') and 'github_pat_' not in x.read_text(encoding='utf8') for x in all_files)
print(json.dumps({'staticFiles':len(all_files),'privateRuntimeFilesIncluded':0,'allocationVectors':len(vectors)}))
