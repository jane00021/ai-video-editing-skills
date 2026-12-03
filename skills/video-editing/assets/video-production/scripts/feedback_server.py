"""Loopback review server: range media, catalog previews and atomic local feedback."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import argparse, datetime, hashlib, json, os, re, threading, uuid
from feedback_validation import validate, FeedbackError

def read(p): return json.loads(Path(p).read_text('utf-8-sig'))
def atomic(p, data):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8'); os.replace(tmp,p)

def serve(run, port):
    run=Path(run).resolve(); folder=run/'review'; manifest=read(folder/'manifest.json')
    private=read(folder/'server-assets.json'); lock=threading.Lock(); latest=run/'feedback/latest.json'
    catalog={x['uid']:x for x in private['library']}
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*a,**k): self.span=None; super().__init__(*a,directory=str(run),**k)
        def log_message(self,*a): pass
        def response(self,status,data):
            raw=json.dumps(data,ensure_ascii=False).encode('utf8'); self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            route=urlparse(self.path)
            if route.path=='/api/feedback':
                with lock: self.response(200,read(latest) if latest.exists() else {'revision':0,'data':None})
            elif route.path=='/api/library-preview':
                uid=parse_qs(route.query).get('uid',[''])[0]; item=catalog.get(uid)
                if not item or not item.get('previewPath'): self.send_error(404,'No library preview'); return
                p=Path(item['previewPath'])
                if not p.is_file(): self.send_error(404); return
                try:
                    with self.media(p) as f: self.copyfile(f,self.wfile)
                except (BrokenPipeError, ConnectionResetError): pass
            else: super().do_GET()
        def do_POST(self):
            if urlparse(self.path).path!='/api/feedback': self.send_error(404); return
            # Browser writes originate from this exact loopback page; no external Origin accepted.
            origin=self.headers.get('Origin')
            if origin and origin!=f'http://127.0.0.1:{port}': self.response(403,{'error':'Origin mismatch'}); return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 1024*1024: raise FeedbackError('反馈大小无效')
                data=validate(json.loads(self.rfile.read(length)),manifest)
                # A page remains bound to its immutable output, even if run-state moves on.
                output=Path(private['outputPath'])
                if hashlib.sha256(output.read_bytes()).hexdigest()!=manifest['outputSha256']: raise FeedbackError('当前视频已变化，请重新建立审核页')
                with lock:
                    previous=read(latest) if latest.exists() else {'revision':0}
                    if data['expectedRevision']!=previous['revision']:
                        self.response(409,{'error':'另一标签页已保存新反馈，请刷新后合并','revision':previous['revision']}); return
                    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
                    record={'schemaVersion':1,'revision':previous['revision']+1,'submittedAt':stamp,'status':'submitted-not-applied',
                            'styleId':manifest['styleId'],'styleVersion':manifest['styleVersion'],'source':private['source'],
                            'baseline':{'outputPath':private['outputPath'],'outputSha256':manifest['outputSha256'],'reviewId':manifest['reviewId']},
                            'roleColors':{k:v['color'] for k,v in manifest['roles'].items()},'data':data,
                            'meaning':'User revision requests; save is not rendered-film approval or automatic style publication.'}
                    history=run/'feedback/history'/f'{record["revision"]:04}-{uuid.uuid4().hex}.json'; atomic(history,record); atomic(latest,record)
                    state_path=run/'run-state.json'; state=read(state_path)
                    state['feedback']={'path':str(latest),'revision':record['revision'],'outputSha256':manifest['outputSha256'],'status':'submitted-not-applied'}
                    state['reviewState']='feedback-submitted'; atomic(state_path,state)
                    self.response(200,{'revision':record['revision'],'submittedAt':stamp,'saved':True})
            except (ValueError, TypeError, KeyError, FeedbackError) as exc: self.response(400,{'error':str(exc)})
        def media(self,p):
            size=p.stat().st_size; start=0; end=size-1; code=200
            value=self.headers.get('Range')
            if value:
                m=re.fullmatch(r'bytes=(\d*)-(\d*)',value)
                if not m or not any(m.groups()): raise ValueError('Invalid range')
                start=int(m[1]) if m[1] else max(0,size-int(m[2])); end=min(size-1,int(m[2])) if m[1] and m[2] else size-1; code=206
                if start>=size or end<start: raise ValueError('Invalid range')
            f=p.open('rb'); f.seek(start); self.span=end-start+1
            self.send_response(code); self.send_header('Content-Type',self.guess_type(str(p))); self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Length',str(self.span))
            if code==206: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.end_headers(); return f
        def send_head(self):
            p=Path(self.translate_path(self.path))
            if p.is_file():
                try: return self.media(p)
                except ValueError: self.send_error(416); return None
            return super().send_head()
        def copyfile(self,source,out):
            if self.span is None: return super().copyfile(source,out)
            left=self.span
            while left:
                chunk=source.read(min(left,256*1024))
                if not chunk: break
                out.write(chunk); left-=len(chunk)
    print(json.dumps({'url':f'http://127.0.0.1:{port}/review/','run':str(run)},ensure_ascii=False),flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--run',type=Path,required=True); ap.add_argument('--port',type=int,required=True)
    a=ap.parse_args(); serve(a.run,a.port)
