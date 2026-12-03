"""Refresh/search/verify the full local SFX library, never a fixed candidate whitelist."""
from pathlib import Path
from resource_paths import read_bindings
import argparse,json,hashlib,shutil,subprocess,copy,importlib.util
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import numpy as np

SKILL=Path(__file__).resolve().parents[1]
bindings=read_bindings(SKILL/'resources.json')
BUNDLE=Path(bindings['sfx']['root'])
LIVE=Path(bindings['sfx']['upstreamRoot'])
USER=Path(bindings['sfx']['userSourceRoot'])
MEDIA={'.mp3','.wav','.ogg','.flac','.m4a','.aac','.wma'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def signal(p):
 z=subprocess.run(['ffmpeg','-v','error','-i',str(p),'-ar','48000','-ac','2','-f','f32le','pipe:1'],capture_output=True,check=True)
 if z.stderr:raise RuntimeError(z.stderr.decode(errors='replace'))
 x=np.frombuffer(z.stdout,np.float32).reshape(-1,2);assert len(x) and np.isfinite(x).all()
 mono=x.mean(axis=1);nz=np.flatnonzero(abs(mono)>max(float(abs(mono).max())*.02,.0001))
 return {'decoded_duration_seconds':len(x)/48000,'full_decode':True,'peak':float(abs(x).max()),'monoPeak':float(abs(mono).max()),'audibleSignalStartEstimate':float(nz[0]/48000) if len(nz) else 0,'direct_audition':False}
def tags(a):
 n=a['name'];t=[a.get('candidate_category','other')]
 for words,ts in [(['警告'],['warning','警告','告诫']),(['正确','任务完成','答对'],['confirmation','正确','确认']),(['晕倒','尴尬','尖叫','落荒'],['emotion','崩溃','反应']),(['紧张','悬疑','恐怖'],['tension','情绪','紧张']),(['弹簧','挤压'],['bounce','回弹','挤压']),(['嗖','woosh','唰'],['motion','移动']),(['打字'],['typing','书写'])]:
  if any(w in n for w in words):t+=ts
 return sorted(set(t+a.get('user_semantic_roles',[])))

def refresh(audit):
 audit.mkdir(parents=True,exist_ok=True);source=LIVE if (LIVE/'runtime-assets.json').exists() else BUNDLE
 old=read(BUNDLE/'runtime-assets.json');save(audit/'bundle-before.json',old)
 data=copy.deepcopy(read(source/'runtime-assets.json'));assets=data['assets'];excluded=set(data.get('exclusion_policy',{}).get('sha256',[]));removed=USER/'removed-sounds.json'
 if removed.exists():excluded|={x['sha256'] for x in read(removed).get('removed',[]) if x.get('sha256')}
 discarded=USER/'_废弃'
 if discarded.exists():excluded|={sha(p) for p in discarded.rglob('*') if p.is_file() and p.suffix.lower() in MEDIA}
 seen={x['sha256']:x for x in assets};changes=[]
 for x in assets:
  p=source/x['path']
  if not p.is_file() or sha(p)!=x['sha256']:raise ValueError('Missing/mismatched source: '+str(p))
  dst=BUNDLE/x['path'];dst.parent.mkdir(parents=True,exist_ok=True)
  if p.resolve()!=dst.resolve():shutil.copy2(p,dst)
  x['provenance_catalog']=str(source/'runtime-assets.json')
 if USER.exists():
  for p in sorted(USER.rglob('*')):
   if p.suffix.lower() not in MEDIA or any(z in ['_废弃'] for z in p.parts):continue
   h=sha(p)
   if h in excluded:continue
   if h in seen:
    z=seen[h];z['aliases']=sorted(set(z.get('aliases',[])+[p.stem]));z['user_source_path']=str(p);continue
   meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]));st=next(x for x in meta['streams'] if x['codec_type']=='audio');dst=BUNDLE/'assets/user-library'/(h[:16]+p.suffix.lower());dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst)
   z={'id':'sfx-'+h[:16],'name':p.stem,'sha256':h,'bytes':p.stat().st_size,'path':dst.relative_to(BUNDLE).as_posix(),'duration_seconds':float(meta['format']['duration']),'sample_rate':int(st['sample_rate']),'channels':st['channels'],'codec':st['codec_name'],'candidate_category':'reaction' if '晕倒' in p.stem else 'other','classification_basis':'filename candidate only; not directly auditioned','direct_audition':False,'user_source_path':str(p),'rights':{'origin':'user-provided local library','local_use':'user-authorized','redistribution':'not verified'}};z.update(signal(p));assets.append(z);seen[h]=z;changes.append(z['id'])
 annotations_path=BUNDLE/'user-semantic-annotations.json'
 annotations=read(annotations_path).get('assets',[]) if annotations_path.is_file() else []
 overrides=[]
 for note in annotations:
  h=note['sha256'];existing=seen.get(h)
  if note.get('user_reauthorized'):
   excluded.discard(h);overrides.append(h)
  if not existing and note.get('runtime_candidate_enabled'):
   src=Path(note['source_path']);assert src.is_file() and sha(src)==h
   meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(src)]));st=next(x for x in meta['streams'] if x['codec_type']=='audio')
   dst=BUNDLE/'assets/user-confirmed'/(h+src.suffix.lower());dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
   existing={'id':'sfx-'+h[:16],'name':note['name'],'sha256':h,'bytes':src.stat().st_size,'path':dst.relative_to(BUNDLE).as_posix(),'duration_seconds':float(meta['format']['duration']),'sample_rate':int(st['sample_rate']),'channels':st['channels'],'codec':st['codec_name'],'candidate_category':'user-semantic-candidate','classification_basis':'explicit user feedback; scene-specific suitability still requires context','direct_audition':False,'source_path':str(src),'source_kind':note.get('source_kind'),'standalone_effect_verified':False,'rights':{'origin':'user-provided local file or tutorial excerpt','local_use':'user-authorized','redistribution':'not verified'},**signal(src)}
   assets.append(existing);seen[h]=existing
  if existing:
   existing.update(user_semantic_roles=note['semantic_roles'],user_feedback=note['feedback'],user_feedback_source=note['feedback_source'],user_reauthorized=bool(note.get('user_reauthorized')),source_kind=note.get('source_kind',existing.get('source_kind')))
 assets=[x for x in assets if x['sha256'] not in excluded]
 for x in assets:x['search_tags']=tags(x)
 assert len({x['id'] for x in assets})==len(assets)==len({x['sha256'] for x in assets})
 data.update(assets=assets,counts={'total':len(assets),'user_provided':sum('user-library' in x['path'] for x in assets),'official_cc0':sum('kenney' in x['path'] for x in assets),'user_trimmed_tutorial':sum('tutorial-manual' in x['path'] for x in assets),'user_confirmed_candidates':sum('user-confirmed' in x['path'] for x in assets)},refreshedUtc=datetime.now(timezone.utc).isoformat(),scope='current callable local SFX candidate inventory; not a whole-machine or isolated-audio suitability claim')
 data['exclusion_policy']={'sha256':sorted(excluded),'user_reauthorized_sha256':sorted(overrides),'note':'Honor explicit removals except the exact sources subsequently reauthorized by the user. Contextual bans do not globally remove an entire sound family.'}
 save(BUNDLE/'runtime-assets.json',data)
 if source!=BUNDLE:
  for name in ['音效匹配方法.md','音效使用指南.md','教程音画搭配索引.md','动作音效映射.json','observed-recipes.json','user-trimmed.json','缺项与补充.json']:
   if (source/name).exists():shutil.copy2(source/name,BUNDLE/name)
 summary=read(BUNDLE/'library-summary.json');proof_path=Path(summary.get('complete_native_call_verification','__missing__'));valid=False
 if proof_path.is_file():
  proof=read(proof_path)
  expected={(x['id'],x['sha256']) for x in assets}
  proven={(x['id'],x['sha256']) for x in proof.get('records',[])}
  valid=(expected==proven and proof.get('allFullDecodesPassed') is True and proof.get('allActuallyLoadedByNativeMixer') is True and proof.get('nativeMixerSha256')==sha(BUNDLE/'mix.py') and all((BUNDLE/x['path']).is_file() and sha(BUNDLE/x['path'])==x['sha256'] for x in assets))
 summary.update(counts=data['counts'],all_assets_full_decode=valid,native_call_verification_current=valid,note='Current ID/SHA set and mixer match the complete technical verification; no direct audition.' if valid else 'Run sfx_library.py verify for the current library identity set; historical102 header is not the current runtime inventory.')
 if not valid:summary.pop('complete_native_call_verification',None)
 save(BUNDLE/'library-summary.json',summary)
 ex=read(BUNDLE/'export-manifest.json');ex['include']=sorted(set(ex['include']+['音效匹配方法.md','user-trimmed.json','user-semantic-annotations.json']));ex['current_runtime_counts']=data['counts'];save(BUNDLE/'export-manifest.json',ex)
 result={'liveSource':str(source),'bundle':str(BUNDLE),'before':len(old['assets']),'now':len(assets),'addedIds':sorted({x['id'] for x in assets}-{x['id'] for x in old['assets']}),'counts':data['counts'],'excludedSourceHashes':sorted(excluded),'directListening':False}
 knowledge_script=SKILL/'scripts/sound_knowledge.py'
 if knowledge_script.is_file():
  spec=importlib.util.spec_from_file_location('xixi_sound_knowledge_refresh',knowledge_script);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);result['soundKnowledge']=module.build()['coverage']
 save(audit/'refresh.json',result);return result

def verify(audit):
 audit.mkdir(parents=True,exist_ok=True);data=read(BUNDLE/'runtime-assets.json');assets=data['assets']
 def inspect(x):
  p=BUNDLE/x['path'];assert p.is_file() and sha(p)==x['sha256'];return {'id':x['id'],'name':x['name'],'sha256':x['sha256'],**signal(p)}
 with ThreadPoolExecutor(max_workers=4) as pool:records=list(pool.map(inspect,assets))
 byid={x['id']:x for x in records};spec=importlib.util.spec_from_file_location('native_full_sfx_audit',BUNDLE/'mix.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);mhash=sha(BUNDLE/'mix.py');receipts=[];tested=[]
 for begin in range(0,len(assets),16):
  chunk=assets[begin:begin+16];events=[]
  for j,x in enumerate(chunk):
   d=min(x['duration_seconds'],byid[x['id']]['decoded_duration_seconds']);start=max(0,min(d-.06,byid[x['id']]['audibleSignalStartEstimate']-.01));length=min(.2,d-start)
   events.append({'asset_id':x['id'],'anchor_seconds':j*.32,'source_start_seconds':start,'trim_duration_seconds':length,'gain_db':-30,'pan':0})
  req=audit/f'call-{begin//16:02d}.json';out=audit/f'call-{begin//16:02d}.wav';save(req,{'duration_seconds':len(chunk)*.32+.1,'events':events});r=m.render(req,out,BUNDLE);receipts.append(str(out.with_suffix('.json')));tested.extend(x['asset_id'] for x in r['events'])
 long=max(assets,key=lambda x:x['duration_seconds']);duration=min(long['duration_seconds'],byid[long['id']]['decoded_duration_seconds']);req=audit/'long-full.json';save(req,{'duration_seconds':duration+.1,'events':[{'asset_id':long['id'],'anchor_seconds':0,'trim_duration_seconds':duration,'gain_db':-30}]});r=m.render(req,audit/'long-full.wav',BUNDLE)
 assert set(tested)=={x['id'] for x in assets} and len(tested)==len(assets);assert sha(BUNDLE/'mix.py')==mhash
 result={'assetCount':len(assets),'allFilesExistAndShaMatch':True,'allFullDecodesPassed':True,'allActuallyLoadedByNativeMixer':True,'nativeCalls':len(receipts)+1,'nativeReceipts':receipts+[str(audit/'long-full.json')],'longSoundFullDurationCall':{'id':long['id'],'name':long['name'],'duration':duration},'nativeMixer':str(BUNDLE/'mix.py'),'nativeMixerSha256':mhash,'records':records,'directListening':False,'scope':'File access, exact identity, full decode, real mixer load and duration support; not semantic suitability or auditory approval.'};save(audit/'verification.json',result)
 summary=read(BUNDLE/'library-summary.json');summary.update(all_assets_full_decode=True,native_call_verification_current=True,complete_native_call_verification=str(audit/'verification.json'),note='Current complete library fully decoded and loaded by native mixer; no direct audition.');save(BUNDLE/'library-summary.json',summary);return {k:v for k,v in result.items() if k!='records'}

def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['refresh','list','verify']);p.add_argument('--audit-dir',type=Path);p.add_argument('--query',default='');a=p.parse_args()
 if a.command in ['refresh','verify']:
  if not a.audit_dir:p.error('--audit-dir is required; use a fresh verification directory for mixer receipts')
  out=refresh(a.audit_dir) if a.command=='refresh' else verify(a.audit_dir)
 else:
  assets=read(BUNDLE/'runtime-assets.json')['assets'];q=a.query.casefold();knowledge_path=SKILL/'references/sound-knowledge.json';knowledge={x['id']:x for x in read(knowledge_path).get('profiles',[])} if knowledge_path.is_file() else {};out=[]
  for x in assets:
   profile=knowledge.get(x['id'],{});profile=profile if profile.get('sha256')==x['sha256'] else {}
   corpus=[x['id'],x['name'],x.get('aliases',[]),x.get('search_tags',[]),x.get('user_semantic_roles',[]),profile.get('roleWords',[])]
   if not q or q in json.dumps(corpus,ensure_ascii=False).casefold():
    out.append({**{k:x.get(k) for k in ['id','name','aliases','search_tags','user_semantic_roles','source_kind','duration_seconds','path','source_recipe_id','direct_audition']},'expressionRoles':profile.get('roles',{}),'useWhen':profile.get('useWhen',[]),'evidenceKinds':profile.get('evidenceKinds',[])})
 print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
