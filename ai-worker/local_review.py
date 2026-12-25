"""One-game private upload, bound to the loopback interface only."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
from threading import Lock, Thread
from urllib.parse import unquote

from game import review_game
from reel import render


def server(folder, settings, port=0, limit=32*1024**3):
    folder = folder.resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError('Use a new private directory outside the website')
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    token = secrets.token_hex(32)
    lock = Lock()
    state = dict(status='waiting')
    job = folder/'job'
    downloads = {'/studio.json':job/'studio.json','/review.mp4':job/'reel'/'review.mp4',
                 '/sources.json':job/'reel'/'sources.json'}

    def process(video):
        try:
            result = review_game(video,job,**settings)
            if result['points']:
                render(video,result,job/'reel')
            with lock:
                state.update(status='complete',frames=len(result['points']),groups=len(result['review_groups']))
        except Exception as error:
            with lock:
                state.update(status='failed')
            print('Local processing failed:',type(error).__name__,str(error),flush=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def headers_for(self,status,size,mime):
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(size))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()

        def respond(self,status,body=b'',mime='text/plain'):
            self.headers_for(status,len(body),mime)
            self.wfile.write(body)

        def authorized(self):
            return (self.headers.get('Host')==host and self.headers.get('Origin',origin)==origin
                    and hmac.compare_digest(self.headers.get('Authorization','').encode(),
                                            ('Bearer '+token).encode()))

        def do_GET(self):
            if self.headers.get('Host')!=host:
                return self.respond(403)
            static = {'/':('upload.template','text/html; charset=utf-8'),
                      '/upload.js':('upload.js','text/javascript'),
                      '/upload.css':('upload.css','text/css')}
            if self.path in static:
                name,mime = static[self.path]
                return self.respond(200,Path(__file__).with_name(name).read_bytes(),mime)
            if not self.authorized():
                return self.respond(403)
            with lock:
                snapshot = dict(state)
            if self.path=='/status':
                snapshot['number'] = settings['number']
                snapshot['stages'] = [name for name in ('person','dense','digits','redetected','studio')
                                      if (job/(name+'.json')).is_file()]
                return self.respond(200,json.dumps(snapshot).encode(),'application/json')
            path = downloads.get(self.path)
            if snapshot['status']!='complete' or path is None or not path.is_file():
                return self.respond(404)
            with path.open('rb') as file:
                self.headers_for(200,path.stat().st_size,'application/octet-stream')
                shutil.copyfileobj(file,self.wfile)

        def do_POST(self):
            if self.path!='/game' or not self.authorized():
                return self.respond(403)
            try:
                size = int(self.headers['Content-Length'])
                name = unquote(self.headers['X-File-Name'],errors='strict')
                if (not 0<size<=limit or size>=shutil.disk_usage(folder).free or
                        self.headers.get('Transfer-Encoding') or len(name.encode())>240
                        or any(ord(c)<32 or c in '/\\\\' for c in name)
                        or Path(name).suffix.lower() not in ('.mp4','.mov','.mkv','.m4v','.webm')):
                    raise ValueError
            except (ValueError,TypeError):
                return self.respond(400)
            with lock:
                if state['status']!='waiting':
                    return self.respond(409)
                state.update(status='uploading')
            video = folder/name
            try:
                with video.open('xb') as file:
                    while size:
                        data = self.rfile.read(min(1024*1024,size))
                        if not data:
                            raise ValueError('Incomplete upload')
                        file.write(data)
                        size -= len(data)
            except (ValueError,OSError):
                with lock:
                    state.update(status='failed')
                return self.respond(400)
            with lock:
                state.update(status='processing')
            Thread(target=process,args=(video,),daemon=False).start()
            self.respond(202)

    http = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    host = '127.0.0.1:'+str(http.server_port)
    origin = 'http://'+host
    return http,origin+'/#'+token


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--number',default='19')
    parser.add_argument('--stride',type=int,default=10)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--digits',type=Path)
    parser.add_argument('--jersey-weights',type=Path)
    args = vars(parser.parse_args())
    folder = args.pop('folder')
    if any(not p.is_file() for p in (args['weights'],args['digits'],args['jersey_weights']) if p):
        parser.error('Missing local model file')
    http,url = server(folder,args)
    with http:
        print('Open this private URL on this computer only. Keep it secret.',flush=True)
        print(url,flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
