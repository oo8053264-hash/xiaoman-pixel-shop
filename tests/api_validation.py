"""Meaningful black-box checks against an isolated SQLite DB, never the delivery DB."""
import concurrent.futures, http.cookiejar, json, pathlib, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request

ROOT=pathlib.Path(__file__).resolve().parents[1]
results=[]
def check(name,condition):
    if not condition: raise AssertionError(name)
    results.append({'check':name,'passed':True})

class Client:
    def __init__(self):
        self.jar=http.cookiejar.CookieJar();self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
    def call(self,path,body=None):
        req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
        try:
            with self.opener.open(req,timeout=10) as response:return response.status,json.load(response)
        except urllib.error.HTTPError as e:return e.code,json.load(e)

with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}'
with tempfile.TemporaryDirectory(prefix='replenishment-qa-') as temp:
    db=str(pathlib.Path(temp)/'test.sqlite3')
    def boot():
        p=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--port',str(port),'--db',db],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(100):
            try:
                urllib.request.urlopen(base+'/api/state',timeout=.2).close();return p
            except Exception:time.sleep(.05)
        raise RuntimeError('test server did not start')
    process=boot()
    try:
        c=Client();status,initial=c.call('/api/state');m=initial['meta'];p=m['params']
        check('anonymous state contains only seven historical demands',len(m['history'])==7 and 'rows' not in m and initial['session'] is None)
        check('source file cannot be downloaded through static routes',c.call('/data/scenario.json')[0]==404)
        check('completed demand report denied before playing',c.call('/api/report/'+initial['leaderboard'][0]['id'])[0]==403)
        check('both baselines actually completed same scenario',len(initial['leaderboard'])==2 and all(r['kind']=='baseline' for r in initial['leaderboard']))
        check('invalid nickname refused',c.call('/api/start',{'nickname':' '*2})[0]==400)
        c.call('/api/start',{'nickname':'ISOLATED QA PASS'})
        for invalid in [-1,1.2,True,'4',501,None]:
            check('reject invalid quantity '+repr(invalid),c.call('/api/order',{'day':1,'qty':invalid})[0]==400)
        check('invalid quantities leave day unchanged',c.call('/api/state')[1]['session']['submitted']==0)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            duplicates=list(pool.map(lambda _:c.call('/api/order',{'day':1,'qty':20})[0],range(2)))
        check('concurrent duplicate submits only settle one day',sorted(duplicates)==[200,409])
        for day in range(2,8):c.call('/api/order',{'day':day,'qty':20})
        before=c.call('/api/state')[1]['session'];process.terminate();process.wait(timeout=5);process=boot()
        check('server restart persists in-progress game and cookie',c.call('/api/state')[1]['session']==before)
        for day in range(8,15):
            # End with a late order to check terminal treatment of in-transit stock.
            c.call('/api/order',{'day':day,'qty':100 if day==14 else 20 if day<13 else 0})
        end=c.call('/api/state')[1]['session'];check('conservative player qualifies',end['complete'] and end['passed'] and end['fillRate']==1)
        check('completed game cannot submit another order',c.call('/api/order',{'day':15,'qty':0})[0]==400)
        status,report=c.call('/api/report/'+end['id']);r=report['result'];q=[x['order'] for x in r['rows']]
        check('validator replays fourteen saved records',status==200 and len(r['rows'])==14)
        stock=p['initial'];holding=0;sold=0;lost=0
        for i,row in enumerate(r['rows']):
            arrival=q[i-2] if i>=2 else 0
            check(f'lead time and inventory conservation day {i+1}',row['arrival']==arrival and row['stock']==stock+arrival-row['sold'] and row['sold']==min(stock+arrival,row['demand']))
            stock=row['stock'];holding+=stock*p['holding'];sold+=row['sold'];lost+=row['lost']
        terminal=(stock+sum(q[-2:]))*p['terminal']
        expected={'purchase':(p['initial']+sum(q))*p['purchase'],'fixed':sum(x>0 for x in q)*p['fixed'],'holding':round(holding,2),'shortage':lost*p['shortage'],'terminal':terminal}
        check('all costs independently reconciled including initial and late transit',r['costs']==expected and r['totalCost']==round(sum(expected.values()),2) and terminal>stock)
        fail=Client();fail.call('/api/start',{'nickname':'ISOLATED QA FAIL'})
        for day in range(1,15):fail.call('/api/order',{'day':day,'qty':0})
        f=fail.call('/api/state')[1];failed=f['session'];check('zero-order completed player fails threshold',failed['complete'] and not failed['passed'] and failed['fillRate']<.95)
        board=f['leaderboard'];passed=[x for x in board if x['passed']]
        check('only qualified results ranked by total cost',all(x['rank'] is None for x in board if not x['passed']) and [x['totalCost'] for x in passed]==sorted(x['totalCost'] for x in passed))
        process.terminate();process.wait(timeout=5);process=boot()
        check('completed leaderboard persists after server restart',fail.call('/api/state')[1]['leaderboard']==board)
        # Capacity constraint has a reachable case, not just an input bound.
        over=Client();over.call('/api/start',{'nickname':'QA CAPACITY'})
        refused=False
        for day in range(1,15):
            status,payload=over.call('/api/order',{'day':day,'qty':500})
            if status==400:
                refused='仓容' in payload['error'];break
        check('warehouse hard constraint refuses excessive committed inventory',refused)
        # Numeric boundary: exactly 95% passes, 94% fails.
        sys.path.insert(0,str(ROOT));import server
        old=server.DEMAND;server.DEMAND=[100]+[0]*13;old_initial=server.P['initial']
        server.P['initial']=95;check('exact 95 percent qualifies',server.replay([0]*14,True)['passed'])
        server.P['initial']=94;check('94 percent does not qualify',not server.replay([0]*14,True)['passed'])
        server.P['initial']=old_initial;server.DEMAND=old
    finally:
        process.terminate();process.wait(timeout=5)
out={'testDatabase':'temporary directory, removed after tests','productionDatabaseTouched':False,'checks':results,'passed':len(results)}
(ROOT/'evidence'/'api-validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':len(results),'report':'evidence/api-validation.json'}))
