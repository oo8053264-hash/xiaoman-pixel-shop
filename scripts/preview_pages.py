"""Serve only the reviewed docs/ directory under the GitHub project prefix."""
import argparse,pathlib,urllib.parse
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=pathlib.Path(__file__).resolve().parents[1]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8766);p.add_argument('--repo',default='xiaoman-pixel-shop');a=p.parse_args();prefix='/'+a.repo+'/'
    class Handler(SimpleHTTPRequestHandler):
        def translate_path(self,path):
            path=urllib.parse.unquote(urllib.parse.urlsplit(path).path)
            if not path.startswith(prefix):return str(ROOT/'docs/.not-a-route')
            target=(ROOT/'docs'/path[len(prefix):]).resolve()
            if not target.is_relative_to(ROOT/'docs'):return str(ROOT/'docs/.not-a-route')
            return str(target)
        def log_message(self,*args):pass
    print('Static preview http://127.0.0.1:'+str(a.port)+prefix,flush=True);ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
