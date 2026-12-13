"""Run screenshot fallback on an old DB COPY; never alter the delivered leaderboard."""
import contextlib,pathlib,socket,sqlite3,subprocess,sys,tempfile,time,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='xiaoman-guide-render-') as folder:
    db=pathlib.Path(folder)/'copy.sqlite3'
    with contextlib.closing(sqlite3.connect(ROOT/'data/game.sqlite3')) as source,contextlib.closing(sqlite3.connect(db)) as target:source.backup(target)
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    proc=subprocess.Popen([sys.executable,str(ROOT/'server.py'),'--db',str(db),'--port',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        for _ in range(100):
            try:urllib.request.urlopen(f'http://127.0.0.1:{port}/api/state',timeout=.2).close();break
            except OSError:time.sleep(.05)
        subprocess.run(['node','tests/guide_render_browser.js',f'http://127.0.0.1:{port}/'],cwd=ROOT,check=True)
    finally:proc.terminate();proc.wait(timeout=8);proc.stderr.close()
