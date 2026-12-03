"""Read-only binding audit; optional isolated native mixer smoke test."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from resource_paths import read_bindings
from fontTools.ttLib import TTFont

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def audit(bindings, smoke_dir=None):
    b=read_bindings(bindings);errors=[];files=[]
    def check(p,expected=None):
        p=Path(p)
        if not p.is_file():errors.append('missing file '+str(p));return False
        digest=sha(p);files.append({'path':str(p),'sha256':digest})
        if expected and expected!=digest:errors.append('hash mismatch '+str(p));return False
        return True
    for section,key in [('motion','catalog'),('motion','server'),('fonts','manifest'),('sfx','manifest'),('sfx','mixer')]:check(b[section][key])
    motion=[];fonts=[];sfx=[];bgm=[]
    if Path(b['motion']['catalog']).is_file():motion=read(b['motion']['catalog'])['entries']
    if Path(b['fonts']['manifest']).is_file():
        for item in read(b['fonts']['manifest'])['fonts']:
            p=Path(b['fonts']['root'])/item['relative_path']
            if check(p,item['sha256']):
                faces=[]
                for face in item['faces']:
                    idx=face['face_index'];ft=TTFont(p,fontNumber=idx,lazy=True)
                    faces.append({'index':idx,'family':ft['name'].getDebugName(1),'face':ft['name'].getDebugName(2),'weight':ft['OS/2'].usWeightClass,'sampleMissing':[ch for ch in '画面和字幕' if ord(ch) not in (ft.getBestCmap() or {})]});ft.close()
                fonts.append({'path':str(p),'sha256':item['sha256'],'faces':faces})
    if Path(b['sfx']['manifest']).is_file():
        for item in read(b['sfx']['manifest'])['assets']:
            p=Path(b['sfx']['root'])/item['path']
            if check(p,item['sha256']):sfx.append({**item,'absolutePath':str(p)})
    for name in ['bgm','sfx']:
        key='root' if name=='bgm' else 'userSourceRoot'
        if not Path(b[name][key]).is_dir():errors.append('missing directory '+b[name][key])
    if Path(b['bgm']['root']).is_dir():
        for p in sorted(Path(b['bgm']['root']).iterdir()):
            if p.suffix.lower() in ['.mp3','.wav','.m4a','.flac','.ogg'] and check(p):bgm.append({'path':str(p),'sha256':sha(p)})
    tools={x:shutil.which(x) for x in b['tools']}
    errors += ['tool missing '+x for x,p in tools.items() if not p]
    smoke={'status':'not-run','directListening':False}
    if smoke_dir and sfx and not errors:
        out=Path(smoke_dir).resolve();out.mkdir(parents=True,exist_ok=True)
        if (out/'native-smoke.wav').exists():raise FileExistsError('Use a fresh smoke directory')
        asset=next((x for x in sfx if x.get('duration_seconds',0)>.25),sfx[0])
        req={'duration_seconds':.4,'events':[{'asset_id':asset['id'],'anchor_seconds':.05,'source_start_seconds':0,'trim_duration_seconds':.2,'gain_db':-18}]}
        request=out/'request.json';request.write_text(json.dumps(req),encoding='utf8')
        command=[sys.executable,b['sfx']['mixer'],'--root',b['sfx']['root'],'--input',str(request),'--output',str(out/'native-smoke.wav')]
        cp=subprocess.run(command,capture_output=True,text=True,encoding='utf8',errors='replace')
        smoke={'status':'passed' if cp.returncode==0 else 'failed','command':command,'exitCode':cp.returncode,'outputTail':cp.stdout[-1000:],'errorTail':cp.stderr[-1000:],'directListening':False}
        if cp.returncode:errors.append('native mixer smoke failed')
        else:smoke['receipt']={'path':str(out/'native-smoke.json'),'sha256':sha(out/'native-smoke.json')}
    return {'schemaVersion':'1.0','bindings':{'path':str(Path(bindings).resolve()),'sha256':sha(bindings)},'resolved':b,'errors':errors,'status':'passed' if not errors else 'failed','counts':{'motionEntries':len(motion),'fontFiles':len(fonts),'fontFaces':sum(len(f['faces']) for f in fonts),'sfx':len(sfx),'bgm':len(bgm)},'motionCatalog':{'path':b['motion']['catalog'],'sha256':sha(b['motion']['catalog']) if Path(b['motion']['catalog']).is_file() else None},'tools':tools,'fonts':fonts,'sfx':sfx,'bgm':bgm,'checkedFiles':files,'mixerSmoke':smoke,'scope':'File hashes/internal font metadata/tools checked; motion execution needs selected group receipts. Mixer smoke is technical only, not audition or semantic scoring.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bindings',type=Path,default=Path(__file__).resolve().parents[1]/'resources.json');p.add_argument('--output',type=Path,required=True);p.add_argument('--smoke-dir',type=Path);a=p.parse_args()
    result=audit(a.bindings,a.smoke_dir);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({k:result[k] for k in ['status','counts','errors','mixerSmoke']},ensure_ascii=False));sys.exit(bool(result['errors']))
