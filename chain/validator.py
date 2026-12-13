"""Signed local data plane. Reuses the original private-demand replay, isolated SQLite."""
import argparse, datetime, hashlib, json, pathlib, sqlite3, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import server as game
from auth import verify,AuthError
DB=None;LOCK=threading.RLock();PUB=json.loads((ROOT/'evidence/chain/identities-public.json').read_text())
VALIDATOR=PUB['roles']['validator']['ss58'];MINERS={PUB['roles'][r]['ss58']:r for r in ['miner_steady','miner_heavy']};TRUSTED={k:'sr25519' for k in MINERS};TRUSTED[VALIDATOR]='sr25519'
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def conn():
    c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row;return c
def init():
    with conn() as c:c.executescript('''CREATE TABLE IF NOT EXISTS accepted_nonces(sender TEXT,nonce TEXT,payload_hash TEXT,body_hash TEXT,PRIMARY KEY(sender,nonce));
    CREATE TABLE IF NOT EXISTS rounds(id TEXT PRIMARY KEY,scenario TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS orders(round_id TEXT,hotkey TEXT,day INTEGER,qty INTEGER,nonce TEXT,headers TEXT,raw_body TEXT,created TEXT,PRIMARY KEY(round_id,hotkey,day));
    CREATE TABLE IF NOT EXISTS audit(at TEXT,sender TEXT,path TEXT,status INTEGER,detail TEXT);''')
def saved(c,rid,miner):return [x['qty'] for x in c.execute('SELECT * FROM orders WHERE round_id=? AND hotkey=? ORDER BY day',(rid,miner))]
def public_state(orders):
    complete=len(orders)==game.N;r=game.replay(orders,complete)
    return {'submitted':len(orders),'day':len(orders)+1 if not complete else game.N,'complete':complete,'stock':r['stock'],'pipeline':r['pipeline'],'rows':r['rows'],'totalCost':r['totalCost'],'fillRate':r['fillRate'],'passed':r['passed']}
def scoring(c,rid):
    out=[]
    for hotkey,role in MINERS.items():
        orders=saved(c,rid,hotkey)
        if len(orders)!=game.N:raise ValueError('Both authenticated miners must finish 14 days')
        result=game.replay(orders,True);out.append({'role':role,'hotkey':hotkey,'uid':None,'orders':orders,'result':result,'score':1/result['totalCost'] if result['passed'] else 0})
    total=sum(x['score'] for x in out)
    for x in out:x['normalizedWeight']=x['score']/total if total else 0
    maxw=max(x['normalizedWeight'] for x in out)
    for x in out:x['relativeU16Weight']=round(x['normalizedWeight']/maxw*65535) if maxw else 0
    return {'roundId':rid,'scenarioHash':game.SCENARIO_HASH,'environment':'local-signed-http-actual-replay','chainStatus':'not-submitted','netuid':None,'validatorHotkey':VALIDATOR,'formula':'Hard constraints and fill >=95%; qualified score=1/totalCost; normalize scores to sum 1; convert relative to maximum into u16','miners':out,'replayedAt':now()}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,status,data):
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/health':self.send(200,{'service':'xiaoman-signed-validator','validatorHotkey':VALIDATOR,'scenarioHash':game.SCENARIO_HASH,'networkRegistration':'chain evidence is separate'});return
        self.send(404,{'error':'Not found'})
    def do_POST(self):
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<=size<=4096:raise ValueError('Invalid body length')
            raw=self.rfile.read(size)
            with LOCK,conn() as c:
                c.execute('BEGIN IMMEDIATE')
                try:sender,message=verify(self.headers,raw,'POST',self.path,VALIDATOR,TRUSTED,c)
                except AuthError as e:
                    c.rollback();c.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(now(),self.headers.get('X-Bittensor-Hotkey',''),self.path,401,str(e)));c.commit();self.send(401,{'error':str(e)});return
                body=json.loads(raw);rid=body.get('roundId')
                if not isinstance(rid,str) or not 1<=len(rid)<=80:raise ValueError('Invalid round ID')
                if self.path=='/v1/task':
                    if sender not in MINERS:raise ValueError('Only configured test miners can take a task')
                    c.execute('INSERT OR IGNORE INTO rounds VALUES(?,?,?)',(rid,game.SCENARIO_HASH,now()))
                    result={'roundId':rid,'minerHotkey':sender,'validatorHotkey':VALIDATOR,'scenarioHash':game.SCENARIO_HASH,'history':[{'date':r['dt'],'units':r['units']} for r in game.SCENARIO['rows'][:7]],'params':game.P,'state':public_state(saved(c,rid,sender))}
                elif self.path=='/v1/order':
                    if sender not in MINERS or not c.execute('SELECT 1 FROM rounds WHERE id=?',(rid,)).fetchone():raise ValueError('Task not allocated')
                    orders=saved(c,rid,sender);day=body.get('day');qty=body.get('qty')
                    if type(day) is not int or day!=len(orders)+1 or len(orders)>=game.N:raise ValueError('Duplicate or out-of-order day')
                    if type(qty) is not int or not 0<=qty<=game.P['maxOrder']:raise ValueError('Invalid non-negative integer order')
                    result=game.replay(orders+[qty],len(orders)+1==game.N)
                    if result['violations']:raise ValueError('; '.join(result['violations']))
                    c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)',(rid,sender,day,qty,self.headers['X-Bittensor-Nonce'],json.dumps(dict(self.headers)),raw.decode(),now()))
                    result={'roundId':rid,'minerHotkey':sender,'state':public_state(orders+[qty])}
                elif self.path=='/v1/score':
                    if sender!=VALIDATOR:raise ValueError('Only the configured validator can request aggregate replay')
                    result=scoring(c,rid)
                else:raise ValueError('Unknown signed route')
                c.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(now(),sender,self.path,200,hashlib.sha256(message).hexdigest()));c.commit();self.send(200,result)
        except (ValueError,TypeError,KeyError) as e:self.send(400,{'error':str(e)})
        except Exception as e:print('Validator error:',repr(e),flush=True);self.send(500,{'error':'Internal validator error'})
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--port',type=int,default=8877);a.add_argument('--db',required=True);args=a.parse_args();DB=args.db
    if pathlib.Path(DB).resolve()==(ROOT/'data/game.sqlite3').resolve():raise RuntimeError('Refusing production game database')
    if ROOT in pathlib.Path(DB).resolve().parents:raise RuntimeError('Signed request credentials must be stored outside the project')
    pathlib.Path(DB).parent.mkdir(parents=True,exist_ok=True);init();print(f'Signed Validator http://127.0.0.1:{args.port} isolated DB={DB}',flush=True);ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
