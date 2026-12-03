"""Shared, style-independent production routing. Does not auto-edit a film."""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,os,re,shutil,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from resource_paths import read_bindings
from execution_policy import active_ids,scoped,module as policy_module
ROOT=Path(__file__).resolve().parents[1]
# Small audio arrays do not benefit from a machine-wide BLAS worker pool. Respect explicit user settings.
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,x):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def emit(v):print(json.dumps(v,ensure_ascii=False,indent=2))
def run_script(script,args):
 return subprocess.run([sys.executable,'-X','utf8',str(script),*map(str,args)],env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'},check=True)
def editing_machine():
 spec=importlib.util.spec_from_file_location('production_editing_state',ROOT/'scripts/editing_state.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def state_guard(run,stage):
 if run is None or not (Path(run)/'analysis/editing-state.json').is_file():raise ValueError('Missing editing state; use an independent initialized run, never bypass the skill by omitting state')
 plan=read(Path(run)/'analysis/selection-plan.json')
 return editing_machine().guard(Path(run),stage,active_ids(plan))

def upfront():
 spec=importlib.util.spec_from_file_location('upfront_production',ROOT/'scripts/preproduction.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def registry():return read(ROOT/'registry.json')
def style(sid):
 reg=registry()
 if sid not in reg['styles']:raise ValueError('Unknown style '+sid+'; use styles to list exact names')
 item=reg['styles'][sid];p=(ROOT/item['profile']).resolve()
 if not p.is_relative_to(ROOT/'styles') or sha(p)!=item['sha256']:raise ValueError('Style profile identity mismatch')
 d=read(p)
 if d['styleId']!=sid or d['version']!=item['version']:raise ValueError('Style registry/profile mismatch')
 return p,d
def file_records(obj):
 if isinstance(obj,dict):
  if 'path'in obj and 'sha256'in obj:yield obj
  for x in obj.values():yield from file_records(x)
 elif isinstance(obj,list):
  for x in obj:yield from file_records(x)
def check_style(p,d):
 checked=[]
 for f in file_records(d):
  x=Path(f['path']);x=x if x.is_absolute() else p.parent/x
  if not x.is_file() or sha(x)!=f['sha256']:raise ValueError('Style asset missing/hash mismatch: '+str(x))
  checked.append(str(x))
 return checked
def sound_module():
 spec=importlib.util.spec_from_file_location('shared_sound_knowledge',ROOT/'scripts/sound_knowledge.py')
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def check(sid=None):
 reg=registry();ids=[sid] if sid else list(reg['styles']);styles=[]
 for i in ids:
  p,d=style(i);styles.append({'id':i,'version':d['version'],'status':d['status'],'resourcesChecked':len(check_style(p,d))})
 b=read_bindings(ROOT/'resources.json');missing=[]
 for f in [b['motion']['catalog'],b['sfx']['manifest'],b['sfx']['mixer'],b['fonts']['manifest']]:
  if not Path(f).is_file():missing.append(f)
 # Source identities, not a claim that every library renderer is callable.
 assets=read(b['sfx']['manifest'])['assets'];sfxroot=Path(b['sfx']['root'])
 for a in assets:
  p=(sfxroot/a['path']).resolve()
  if not p.is_relative_to(sfxroot) or not p.is_file() or sha(p)!=a['sha256']:missing.append(str(p))
 tools={t:shutil.which(t) for t in b['tools']}
 result={'productionVersion':reg['productionVersion'],'styles':styles,'sfxAssets':len(assets),'tools':tools,'missing':missing,'sharedBindings':str(ROOT/'resources.json'),'nativeRendering':'contract-specific; current run must invoke selected actual routes','directListening':False}
 if missing or any(v is None for v in tools.values()):raise ValueError(json.dumps(result,ensure_ascii=False))
 return result
def pin_method(out):
 # Published bridge is also carried by the unified skill; its root resolves the common method registry.
 helper=ROOT/'scripts/editorial_methods.py'
 run_script(helper,['bootstrap','--run',out])
def init(args):
 out=args.run.resolve()
 if out.exists():raise FileExistsError('Use an independent run directory: '+str(out))
 sp,d=style(args.style);check_style(sp,d)
 if not args.source.is_file():raise FileNotFoundError(args.source)
 override=read(args.overrides) if args.overrides else {}
 allowed={'roles','visualTokens','editingPreferences'}
 if set(override)-allowed:raise ValueError('Episode overrides may change roles, visualTokens or editingPreferences only; never approval/version/runtime')
 for name in ['inputs','analysis','assets','native-calls','renders','qa','preview','deliverables','archive']:(out/name).mkdir(parents=True,exist_ok=True)
 dst=out/'inputs'/args.source.name;shutil.copy2(args.source,dst)
 materials=[]
 for source in args.material:
  if not source.is_file():raise FileNotFoundError(source)
  target=out/'inputs'/source.name
  if target.exists():target=out/'inputs'/(sha(source)[:12]+'-'+source.name)
  shutil.copy2(source,target);materials.append({'path':str(target),'sha256':sha(target),'originalPath':str(source.resolve())})
 snap=out/'analysis/style';shutil.copytree(sp.parent,snap)
 pinned=read(snap/'profile.json')
 def merge(base,patch):
  for k,v in patch.items():
   if isinstance(v,dict) and isinstance(base.get(k),dict):merge(base[k],v)
   else:base[k]=copy.deepcopy(v)
 effective=copy.deepcopy(pinned);merge(effective,override)
 save(out/'analysis/style-overrides.json',override)
 save(out/'analysis/style-profile.json',effective)
 # Resolve relative style assets against frozen style snapshot, not process cwd.
 resolved=copy.deepcopy(effective)
 for f in file_records(resolved):
  p=Path(f['path'])
  if not p.is_absolute():f['path']=str((snap/p).resolve())
 check_style(out/'analysis/style-profile.json',resolved)
 save(out/'analysis/style-resolved.json',resolved)
 save(out/'analysis/resource-bindings.json',read_bindings(ROOT/'resources.json'))
 policy=read(ROOT/'policies/portrait-speech-established-v1.json')
 save(out/'analysis/caption-placement.json',policy)
 design=snap/read(snap/'profile.json')['designIdentity']['path']
 save(out/'analysis/style-review.json',{'styleId':args.style,'profileSha256':sha(snap/'profile.json'),'designContractSha256':sha(design),'viewedEvidence':[],'dimensions':{},'status':'not-reviewed; read selected design reference and actual panel before native selection'})
 save(out/'analysis/selection-plan.json',{'styleId':args.style,'scope':args.scope,'sourceSha256':sha(dst),'wholeRecordingUnderstood':False,'exportMode':None,'derivedExports':[],'beats':[],'status':'empty; editorial choices are required before rendering'})
 if getattr(args,'previous_segment',None):
  previous_ref=policy_module('execution_policy').record(args.previous_segment)
  complete=policy_module('segment_policy').completed(out,previous_ref,sha(dst))
  previous_plan=read(complete['plan']['path']);sequence=copy.deepcopy(previous_plan['segmentExecution'])
  ix=next(i for i,s in enumerate(sequence['segments']) if s['id']==complete['segmentId'])
  if ix+1>=len(sequence['segments']):raise ValueError('All declared segments already complete; assemble or explicitly revise the scope')
  sequence['segments'][ix].update(status='complete',completionReceipt=previous_ref)
  sequence['segments'][ix+1]['status']='active';sequence['activeSegmentId']=sequence['segments'][ix+1]['id']
  plan=read(out/'analysis/selection-plan.json');plan.update(segmentExecution=sequence,durationSeconds=sequence['segments'][ix+1]['timelineRange'][1]-sequence['segments'][ix+1]['timelineRange'][0]);save(out/'analysis/selection-plan.json',plan)
 pin_method(out)
 m=sound_module();sound=m.bootstrap(out)
 # Source-code/runtime pin records hashes; resources remain common read-only dependencies.
 snapshot=out/'analysis/production-runtime';snapshot.mkdir()
 for folder in ['scripts','references','policies']:shutil.copytree(ROOT/folder,snapshot/folder,ignore=shutil.ignore_patterns('__pycache__'))
 for f in ['registry.json','resources.json']:shutil.copy2(ROOT/f,snapshot/f)
 source_files={p.relative_to(ROOT).as_posix():sha(p) for folder in ['scripts','references','policies'] for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 source_files['resources.json']=sha(ROOT/'resources.json')
 source_files['registry.json']=sha(ROOT/'registry.json')
 save(out/'analysis/production-version.json',{'version':registry()['productionVersion'],'source':str(ROOT),'files':source_files,'runtimeSnapshot':str(snapshot),'renderSourcesReadOnly':True,'resourcesAreShared':True})
 state={'workspaceRoot':str(Path.cwd().resolve()),'executionPolicyVersion':2,'schemaVersion':2,'state':'intake','styleId':args.style,'styleVersion':d['version'],'styleProfileSha256':sha(sp),'methodVersion':read(out/'analysis/editorial-methods.json')['version'],'requestedScope':args.scope,'durationSeconds':args.seconds,'source':{'path':str(dst),'sha256':sha(dst),'originalPath':str(args.source.resolve())},'styleStatus':d['status'],'currentFilmApproved':False,'styleSnapshot':'analysis/style','episodeOverrides':'analysis/style-overrides.json','sharedProduction':'analysis/production-version.json','newContentMustReplan':True,'soundKnowledge':sound,'limits':'Initialization and snapshots only; no semantic editing, render, audition or user approval performed'}
 if args.scope=='pilot' and args.seconds is None:state['durationSeconds']=d['workflow'].get('defaultPilotSeconds')
 state['materials']=materials
 state['editorialRegressionVersion']=1
 save(out/'run-state.json',state)
 policy_module('feedback_transfer').bootstrap(out)
 editing_machine().init(out,[])
 policy_module('rule_conditions').project_book(out)
 save(out/'run-manifest.json',{'schemaVersion':1,'runRoot':str(out),'sourceInputs':[state['source']],'files':[]})
 return {'runRoot':str(out),'style':args.style,'scope':args.scope,'methodVersion':state['methodVersion'],'status':'initialized-only'}
def resume(out):
 out=out.resolve();state=read(out/'run-state.json');frozen=out/'analysis/style/profile.json'
 from jsonschema import validate
 validate(state,read(ROOT/'references/run-state.schema.json'))
 if sha(frozen)!=state['styleProfileSha256']:raise ValueError('Pinned style profile changed')
 pinned=read(out/'analysis/production-version.json');code=out/'analysis/production-runtime'
 for rel,digest in pinned['files'].items():
  if sha(code/rel)!=digest:raise ValueError('Pinned runtime changed: '+rel)
 check_style(out/'analysis/style-resolved.json',read(out/'analysis/style-resolved.json'))
 for item in [state['source'],*state.get('materials',[])]:
  if sha(item['path'])!=item['sha256']:raise ValueError('Pinned input changed: '+item['path'])
 return {'run':str(out),'style':state['styleId'],'styleVersion':state['styleVersion'],'methodVersion':state['methodVersion'],'productionVersion':pinned['version'],'runtimeEntrypoint':str(code/'scripts/production.py'),'status':'resume-pinned-snapshot; current style registry not applied'}
def native(uid):
 b=read_bindings(ROOT/'resources.json');entries=read(b['motion']['catalog'])['entries'];matches=[e for e in entries if e['uid']==uid]
 if len(matches)!=1:raise ValueError('UID must resolve exactly once: '+uid)
 e=matches[0]
 return {'uid':uid,'source':e['source'],'root':e.get('root'),'entrypoint':e.get('entrypoint'),'contractPath':e.get('contractPath'),'recipePath':e.get('recipePath'),'metadata':e.get('metadata',{}),'catalogSha256':sha(b['motion']['catalog']),'status':'inspected-route-not-current-render-proof'}
def encode(video,audio,output,crf,copy_picture=False):
 if not 0<=crf<=51:raise ValueError('CRF must be between 0 and 51')
 if output.exists():raise FileExistsError(output)
 def probe(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
 v=probe(video);a=probe(audio);vs=next(s for s in v['streams'] if s['codec_type']=='video')
 if not any(s['codec_type']=='audio' for s in a['streams']):raise ValueError('Explicit final PCM/mix input must contain audio')
 vd=float(v['format']['duration']);ad=float(a['format']['duration'])
 if abs(vd-ad)>.1:raise ValueError('Video/audio duration mismatch; align intentionally before encoding')
 output.parent.mkdir(parents=True,exist_ok=True)
 picture_args=['-c:v','copy'] if copy_picture else ['-c:v','libx264','-threads','2','-profile:v','high','-pix_fmt','yuv420p','-crf',str(crf)]
 cmd=['ffmpeg','-v','error','-threads','2','-filter_threads','1','-i',str(video),'-i',str(audio),'-map','0:v:0','-map','1:a:0',*picture_args,'-c:a','aac','-ar','48000','-b:a','320k','-movflags','+faststart',str(output)]
 subprocess.run(cmd,check=True);subprocess.run(['ffmpeg','-v','error','-i',str(output),*(['-map','0:a:0'] if copy_picture else []),'-f','null','-'],check=True)
 result={'sourceVideo':record(video),'sourceAudio':record(audio),'output':record(output),'probe':probe(output),'command':cmd,'fullDecode':not copy_picture,'audioFullDecode':True,'directListening':False,'continuousViewing':False,'scope':'explicit final encode; no rescale, source detail restoration or perceptual approval claimed'}
 if copy_picture:
  spec=importlib.util.spec_from_file_location('copy_picture_identity',ROOT/'scripts/audio_revision_review.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  old=m.picture_identity(video);new=m.picture_identity(output)
  if old!=new:raise ValueError('Audio-only mux changed picture packets or codec configuration')
  result['pictureReuse']={'method':'compressed-packet-and-codec-identity','before':old,'after':new,'unchanged':True,'approvalInherited':False}
 save(output.with_suffix('.encoding.json'),result);return result
def publish_style(profile):
 d=read(profile)
 from jsonschema import validate
 validate(d,read(ROOT/'references/style-profile.schema.json'))
 sid=d['styleId'];version=d['version']
 if not re.fullmatch('[a-z][a-z0-9-]{1,63}',sid) or not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('Invalid style identity/version')
 for key in ['roles','visualTokens','editingPreferences','status','workflow']:
  if key not in d:raise ValueError('Missing '+key)
 if not isinstance(d['roles'],dict) or not d['roles'] or not isinstance(d['visualTokens'].get('palette'),dict) or not d['visualTokens']['palette']:raise ValueError('Register concrete role specifications and palette; unknown drafts stay in design run')
 if not any(list(file_records(role.get('fonts',{}))) for role in d['roles'].values() if isinstance(role,dict)):raise ValueError('At least one actual font path/hash role is required')
 if d['status'].get('visual')=='draft':raise ValueError('Draft style stays in its design run; record concrete decisions/status before registering')
 check_style(profile,d)
 banned={'nativeMapping','nativeMappings','talkingStyleExample','beatSheet','transcript','events','cues','groupSequence','trialOutputs','demoPresenter'}
 def scan(x):
  if isinstance(x,dict):
   if set(x)&banned:raise ValueError('Episode/test field in style pack: '+str(set(x)&banned))
   for v in x.values():scan(v)
  elif isinstance(x,list):
   for v in x:scan(v)
 scan(d)
 for f in file_records(d):
  if f is d.get('designIdentity'):
   design_path=Path(f['path']);design_path=design_path if design_path.is_absolute() else profile.parent/design_path
   design=read(design_path)
   if design.get('styleId')!=sid or not design.get('principles'):raise ValueError('Design contract must belong to selected style and describe identity')
   scan(design)
   for key in ['panel','reference']:
    item=design.get(key,{})
    if not item.get('path') or not item.get('sha256') or not Path(item['path']).is_file() or sha(item['path'])!=item['sha256']:raise ValueError('Concrete design '+key+' provenance required')
   continue
  if Path(f['path']).suffix.lower() not in {'.ttf','.otf','.ttc','.woff','.woff2','.png','.jpg','.jpeg','.webp','.svg'}:
   raise ValueError('Style packs accept reusable fonts and still backgrounds/textures; episode or demo video stays in its design run')
 reg=registry();target=ROOT/'styles'/sid
 if sid in reg['styles']:
  if tuple(map(int,version.split('.')))<=tuple(map(int,reg['styles'][sid]['version'].split('.'))):raise ValueError('Increment style version; existing release is immutable')
  history=ROOT/'style-history'/sid/reg['styles'][sid]['version']
  if history.exists():raise FileExistsError(history)
  history.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(target,history)
 # Stage only referenced reusable assets; never copy the whole design run.
 import tempfile
 staged=Path(tempfile.mkdtemp(prefix='style-',dir=ROOT/'styles'));packed=copy.deepcopy(d)
 for f in file_records(packed):
  p=Path(f['path']);p=p if p.is_absolute() else profile.parent/p
  dest=staged/'assets'/(f['sha256'][:16]+p.suffix.lower());dest.parent.mkdir(exist_ok=True);shutil.copy2(p,dest);f['path']=dest.relative_to(staged).as_posix()
 save(staged/'profile.json',packed)
 if target.exists():
  # All old files are retained in history. Avoid deleting a directory that other jobs might be using.
  retired=ROOT/'retired-style-paths'/sid/reg['styles'][sid]['version']
  retired.parent.mkdir(parents=True,exist_ok=True);target.rename(retired)
 staged.rename(target)
 reg['styles'][sid]={'profile':f'styles/{sid}/profile.json','version':version,'sha256':sha(target/'profile.json')}
 temp=ROOT/'registry.json.tmp';save(temp,reg);temp.replace(ROOT/'registry.json')
 return {'registered':sid,'version':version,'approval':d['status'],'publishedOnlyReferencedResources':True}
def main():
 if len(sys.argv)>1 and sys.argv[1]=='state':
  run_script(ROOT/'scripts/editing_state.py',sys.argv[2:]);return
 ap=argparse.ArgumentParser(description=__doc__);sp=ap.add_subparsers(dest='command',required=True)
 sp.add_parser('styles')
 p=sp.add_parser('state');p.add_argument('args',nargs=argparse.REMAINDER)
 p=sp.add_parser('check');p.add_argument('--style')
 p=sp.add_parser('init');p.add_argument('--style',required=True);p.add_argument('--run',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--material',type=Path,action='append',default=[]);p.add_argument('--scope',choices=['full','pilot','revision'],required=True);p.add_argument('--seconds',type=float);p.add_argument('--overrides',type=Path);p.add_argument('--previous-segment',type=Path)
 p=sp.add_parser('native-inspect');p.add_argument('--uid',required=True)
 p=sp.add_parser('resume');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('render-native');p.add_argument('--uid',required=True);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--instance',type=Path,required=True);p.add_argument('--bindings',type=Path)
 p=sp.add_parser('execution-contract');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('refresh-feedback');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('assembly-preflight');p.add_argument('--run',type=Path,required=True);p.add_argument('--receipts',type=Path,required=True)
 p=sp.add_parser('complete-segment');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('preflight');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('compile-sound');p.add_argument('--run',type=Path,required=True)
 p=sp.add_parser('mix');p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=Path,required=True);p.add_argument('--assets-root',type=Path)
 p=sp.add_parser('encode');p.add_argument('--video',type=Path,required=True);p.add_argument('--audio',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--crf',type=int,default=16);p.add_argument('--run',type=Path);p.add_argument('--purpose',choices=['pilot','delivery'],default='delivery')
 p.add_argument('--copy-picture',action='store_true',help='Audio-only revision: retain exact compressed picture packets, no visual redraw/redecode')
 p=sp.add_parser('tool');p.add_argument('name',choices=['compare-export','audit-native','check-resources','validate-panel','build-panel','caption-audit','motion-audit','manifest','package-run','sound','sfx','sound-mix','feedback-panel','feedback-server','feedback-plan']);p.add_argument('args',nargs=argparse.REMAINDER)
 p=sp.add_parser('register-style');p.add_argument('--profile',type=Path,required=True)
 p=sp.add_parser('validate-edit-plan');p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path)
 p=sp.add_parser('review-render');p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path)
 a=ap.parse_args()
 if a.command=='styles':emit([{'id':sid,**{k:v for k,v in style(sid)[1].items() if k in ['version','displayName','status']}}for sid in registry()['styles']])
 elif a.command=='check':emit(check(a.style))
 elif a.command=='init':emit(init(a))
 elif a.command=='resume':emit(resume(a.run))
 elif a.command=='native-inspect':emit(native(a.uid))
 elif a.command=='render-native':
  state_guard(a.instance,'choreographed')
  upfront().require(a.instance,uid=a.uid,input_file=a.input)
  n=native(a.uid)
  if n['source']!='commercial':raise ValueError('This CLI adapter handles commercial only. Read the native contract for this source; no invented universal render command.')
  job=read(a.input)
  if job.get('group_id')!=a.uid.split(':',1)[1]:raise ValueError('Requested UID and native job group_id differ')
  if a.output.exists():raise FileExistsError(a.output)
  if not isinstance(job.get('config'),dict):raise ValueError('Native public envelope requires group_id and config; inspect native schema')
  instance=a.instance.resolve();output=a.output.resolve()
  if not output.is_relative_to(instance):raise ValueError('Output must stay inside independent instance')
  if instance.is_relative_to(Path(n['root']).resolve()):raise ValueError('Native source engine is read-only')
  derived=instance/'plans'/(output.stem+'-route-input.json')
  if derived.exists():raise FileExistsError(derived)
  job['output']=str(output);save(derived,job)
  adapter=Path(n['root'])/'adapter.py'
  args=['render-group','--input',derived,'--instance',instance]
  if a.bindings:args+=['--bindings',a.bindings]
  run_script(adapter,args)
  save(a.output.with_suffix('.route.json'),{**n,'adapter':record(adapter),'input':record(a.input),'derivedInput':record(derived),'output':record(a.output),'scope':'native CLI invocation; visual and auditory quality still need review'})
 elif a.command=='execution-contract':emit(policy_module('execution_contract').build(a.run))
 elif a.command=='refresh-feedback':emit(policy_module('feedback_transfer').bootstrap(a.run))
 elif a.command=='assembly-preflight':emit(policy_module('segment_policy').assembly_inputs(a.run,read(a.receipts)))
 elif a.command=='complete-segment':emit(policy_module('segment_policy').seal(a.run))
 elif a.command=='preflight':emit(upfront().require(a.run))
 elif a.command=='compile-sound':emit(upfront().compile_sound(a.run))
 elif a.command=='mix':
  state_guard(a.run,'choreographed');upfront().require(a.run,request=a.input)
  run_script(Path(read_bindings(ROOT/'resources.json')['sfx']['mixer']),['--root',a.assets_root or read_bindings(ROOT/'resources.json')['sfx']['root'],'--input',a.input,'--output',a.output])
 elif a.command=='state':run_script(ROOT/'scripts/editing_state.py',a.args)
 elif a.command=='encode':
  gate_run=a.run or (a.output.resolve().parent.parent if a.output.parent.name=='deliverables' else None)
  state_guard(gate_run,'choreographed' if a.purpose=='pilot' else 'pilot_checked')
  upfront().require(gate_run)
  if a.copy_picture and read(gate_run/'run-state.json').get('revisionKind')!='audio-only':raise ValueError('copy-picture requires an explicit audio-only revision scope')
  plan=read(gate_run/'analysis/selection-plan.json');seg=next(s for s in plan['segmentExecution']['segments'] if s['id']==plan['segmentExecution']['activeSegmentId'])
  expected=seg['timelineRange'][1]-seg['timelineRange'][0]
  actual=float(json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-of','json',str(a.video)]))['format']['duration'])
  if abs(actual-expected)>.1:raise ValueError('Encoder input is outside active semantic segment duration')
  result=encode(a.video,a.audio,a.output,a.crf,a.copy_picture);emit(result)
  run=a.run or (a.output.resolve().parent.parent if a.output.parent.name=='deliverables' else None)
  if run is not None and (run/'run-state.json').is_file():
   # Preserve run provenance. Encoding is not editorial approval.
   state=read(run/'run-state.json');state.update({'output':str(a.output.resolve()),'sha256':sha(a.output),'state':'rendered-pending-review'});save(run/'run-state.json',state)
   qpath=run/'qa/verification.json';q=read(qpath) if qpath.is_file() else {};q.update({'output':str(a.output.resolve()),'sha256':sha(a.output),'fullDecode':result['fullDecode'],'audioFullDecode':True,'pictureReuse':result.get('pictureReuse'),'encodingReceipt':record(a.output.with_suffix('.encoding.json'))});save(qpath,q)
   apath=run/'analysis/audio-plan.json';audio=read(apath) if apath.is_file() else {};audio['finalMixInput']=record(a.audio.resolve());save(apath,audio)
   # Record unresolved evidence automatically; do not turn pending review into a new user-approval gate.
   spec=importlib.util.spec_from_file_location('production_render_review',ROOT/'scripts/review_render.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
   report=m.review(run);save(run/'qa/delivery-review.json',report);emit({'completeExecutionEvidence':report['completeExecutionEvidence'],'unresolvedEvidence':len(report['issues']),'review':str(run/'qa/delivery-review.json')})
 elif a.command=='register-style':emit(publish_style(a.profile.resolve()))
 elif a.command=='validate-edit-plan':
  args=['--run',a.run]
  if a.output:args+=['--output',a.output]
  run_script(ROOT/'scripts/validate_edit_plan.py',args)
 elif a.command=='review-render':
  args=['--run',a.run]
  if a.output:args+=['--output',a.output]
  run_script(ROOT/'scripts/review_render.py',args)
 else:
  names={'compare-export':'compare_export.py','audit-native':'audit_native_catalog.py','check-resources':'check_resources.py','validate-panel':'validate_panel.py','build-panel':'build_review_panel.py','caption-audit':'caption_safe_zone.py','motion-audit':'motion_variety.py','manifest':'manifest_run.py','package-run':'package_run.py','sound':'sound_knowledge.py','sfx':'sfx_library.py','sound-mix':'sound_mix_audit.py','feedback-panel':'build_feedback_review.py','feedback-server':'feedback_server.py','feedback-plan':'feedback_resolution.py'}
  args=a.args[1:] if a.args[:1]==['--'] else a.args
  if a.name=='compare-export':
   raise SystemExit(subprocess.call([sys.executable,'-X','utf8',str(ROOT/'scripts'/names[a.name]),*args]))
  run_script(ROOT/'scripts'/names[a.name],args)
def record(p):return {'path':str(p),'sha256':sha(p)}
if __name__=='__main__':main()
