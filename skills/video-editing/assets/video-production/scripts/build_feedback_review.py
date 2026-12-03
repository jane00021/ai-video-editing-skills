"""Build an editable pilot review from a real clean plate, actual tracks and native catalog."""
from pathlib import Path
from urllib.parse import quote
import argparse, hashlib, json, os, shutil, subprocess
ROOT=Path(__file__).resolve().parents[1]
def read(p): return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d): Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
def build(run,clean,tracks,catalog):
    run=Path(run).resolve(); folder=run/'review'; folder.mkdir(exist_ok=True)
    state=read(run/'run-state.json'); output=Path(state['output']); output=output if output.is_absolute() else run/output
    if not output.is_file(): raise ValueError('Current encoded output required')
    clean=Path(clean).resolve(); track_path=Path(tracks).resolve(); spec=read(track_path)
    def url(p):
        p=Path(p).resolve()
        if not p.is_relative_to(run): raise ValueError('Review media must be inside project')
        return '/'+quote(p.relative_to(run).as_posix(),safe='/')
    def probe(p):
        d=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)])); v=next(x for x in d['streams'] if x['codec_type']=='video')
        return {'width':int(v['width']),'height':int(v['height']),'duration':float(v['duration'])}
    v=probe(output); cv=probe(clean)
    if cv['width']!=v['width'] or cv['height']!=v['height'] or abs(cv['duration']-v['duration'])>.04: raise ValueError('Clean plate geometry/duration must match current encoding')
    if spec.get('outputSha256')!=sha(output): raise ValueError('Tracks must bind current encoded output SHA')
    roles={}; fonts=folder/'fonts'; fonts.mkdir(exist_ok=True)
    for key,raw in spec['roles'].items():
        p=Path(raw['fontPath']); digest=sha(p); dest=fonts/(digest[:16]+p.suffix.lower())
        if not dest.exists(): shutil.copy2(p,dest)
        roles[key]={k:raw[k] for k in ['label','family','size','color']}; roles[key]['fontUrl']=url(dest); roles[key]['fontSha256']=digest
        shadow=next((t.get('shadow',{}) for t in spec['tracks'] if t['role']==key),{})
        color=shadow.get('color','#111111a0'); opacity=int(color[7:9],16)/255 if len(color)==9 else 1
        roles[key]['fontStyle']={'bold':False,'italic':False,'shadowEnabled':True,'shadowColor':color[:7],
            'shadowOpacity':round(opacity,3),'shadowBlur':shadow.get('blur',1.5),'shadowX':shadow.get('dx',0),'shadowY':shadow.get('dy',1),
            'outlineWidth':0,'outlineColor':'#111111','letterSpacing':0,**raw.get('fontStyle',{})}
    for track in spec['tracks']:
        if track['role'] not in roles or not 0<=track['start']<track['end']<=v['duration']+.04: raise ValueError('Invalid current text track')
    library=[]; private=[]
    for entry in read(catalog)['entries']:
        if entry['kind'] not in ('visual','subtitle','recipe'): continue
        previews=[p for p in entry.get('previews',[]) if p.get('path') and Path(p['path']).is_file()]
        library.append({'uid':entry['uid'],'name':entry['name'],'kind':{'visual':'picture','subtitle':'subtitle','recipe':'combo'}[entry['kind']],
                        'purpose':entry.get('purpose',''),'hasPreview':bool(previews)})
        private.append({'uid':entry['uid'],'previewPath':previews[0]['path'] if previews else None})
    digest=sha(output); reviewid=hashlib.sha256((str(run)+digest+sha(clean)+sha(track_path)).encode()).hexdigest()[:24]
    if (folder/'manifest.json').exists() and (run/'feedback/latest.json').exists() and read(folder/'manifest.json')['reviewId']!=reviewid:
        raise ValueError('Submitted feedback exists for previous baseline; create an independent revision instead of replacing its review')
    manifest={'schemaVersion':1,'typographySchemaVersion':2,'reviewId':reviewid,'title':spec.get('title','样片集中反馈'),'styleId':state['styleId'],'styleVersion':state['styleVersion'],
              'outputSha256':digest,'videoUrl':url(output),'cleanVideoUrl':url(clean),'width':v['width'],'height':v['height'],'durationSeconds':v['duration'],
              'roles':roles,'tracks':spec['tracks'],'segments':spec['segments'],'library':library,
              'previewScope':'Clean native picture plate plus live browser font preview; native subtitle motion and exact raster/shadow metrics require rerender. Group selection is a request, not automatic compatibility certification.'}
    write(folder/'manifest.json',manifest); write(folder/'server-assets.json',{'outputPath':str(output),'source':state['source'],'library':private})
    for p in (ROOT/'scripts/feedback_ui').iterdir():
        if p.is_file(): shutil.copy2(p,folder/p.name)
    code=folder/'tools'; code.mkdir(exist_ok=True)
    for name in ['feedback_server.py','feedback_validation.py','feedback_resolution.py']:
        shutil.copy2(ROOT/'scripts'/name,code/name)
    write(folder/'tooling.json',{'extension':'editable-pilot-feedback','runtimeVersion':read(ROOT/'registry.json')['productionVersion'],
         'files':{p.name:sha(p) for p in [*code.glob('*.py'),folder/'index.html',folder/'review.js',folder/'style.css']},
         'cleanPlateSha256':sha(clean),'tracksSha256':sha(track_path),'catalogSha256':sha(catalog),
         'scope':'Supplemental review tools only; existing render-runtime/style snapshots unchanged.'})
    state['reviewState']='feedback-ready'
    state['review']={'path':str(folder/'index.html'),'reviewId':reviewid,'outputSha256':digest,'tooling':str(folder/'tooling.json')}
    write(run/'run-state.json',state)
    return {'page':str(folder/'index.html'),'reviewId':reviewid,'groups':len(library),'roles':len(roles),'tracks':len(spec['tracks'])}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--run',type=Path,required=True); ap.add_argument('--clean-video',type=Path,required=True)
    ap.add_argument('--tracks',type=Path,required=True); ap.add_argument('--catalog',type=Path,required=True); a=ap.parse_args()
    print(json.dumps(build(a.run,a.clean_video,a.tracks,a.catalog),ensure_ascii=False))
