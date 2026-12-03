"""Front-load editorial choices; bind every beat to picture/caption/emotion/sound/music before batch work."""
from pathlib import Path
import subprocess
import argparse,hashlib,importlib.util,json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import active_ids,scoped,invalidate,acknowledge_repairs,path as resolve_path
ROOT=Path(__file__).resolve().parent

def module(name):
 s=importlib.util.spec_from_file_location('pre_'+name,ROOT/(name+'.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))

def audit(run):
 run=Path(run).resolve();issues=[];bindings={}
 def fail(where,msg):
  target='analyzed' if str(where).startswith(('feedback','voice','beats')) else 'compared' if str(where).startswith(('segment','visual')) else 'choreographed'
  issues.append({'at':where,'message':msg,'failureReturn':target})
 def load(rel):
  p=run/rel
  if not p.is_file():fail(rel,'Required before batch production');return {}
  bindings[str(p)]=sha(p);return read(p)
 def evidence(rec,label):
  if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):fail(label,'Actual file identity required');return False
  p=Path(rec['path']);p=p if p.is_absolute() else run/p
  if not p.is_file() or sha(p)!=rec['sha256']:fail(label,'Missing/stale source or calibration');return False
  bindings[str(p.resolve())]=rec['sha256'];return True
 if read(run/'run-state.json').get('executionPolicyVersion')==2 and not (run/'analysis/project-rule-book.json').is_file():raise ValueError('Missing current project rule book (style and common methods)')
 module('rule_conditions').validate_book(run)
 plan=load('analysis/selection-plan.json');sound=load('analysis/sound-decisions.json');music=load('analysis/music-decisions.json')
 for row in module('segment_policy').audit(plan,run):issues.append(row)
 for row in module('execution_contract').audit(run,plan):issues.append(row)
 for row in module('feedback_transfer').planning(run,scoped(plan)):issues.append(row)
 # Reuse existing decision validators. No second checklist that can simply be marked pass.
 try:
  result=module('validate_edit_plan').audit(run)
  for row in result['issues']:fail('visual:'+str(row.get('at')),row['message'])
 except (ValueError,KeyError,OSError) as ex:fail('visual',str(ex))
 try:
  result=module('sound_knowledge').review(run/'analysis/sound-decisions.json')
  for row in result['issues']:
   if row['level'] in ['error','incomplete']:fail('sound:'+str(row.get('id')),row['issue'])
 except (ValueError,KeyError,OSError) as ex:fail('sound',str(ex))
 beats=scoped(plan).get('beats',[]);ids=[b.get('id') for b in beats]
 if not beats or any(not x for x in ids) or len(ids)!=len(set(ids)):fail('beats','Register actual unique sentence groups before production')
 covered=set()
 for op in sound.get('opportunities',[]):
  links=op.get('beatIds',[])
  if not links or any(x not in ids for x in links):fail('sound:'+str(op.get('id')),'Link sound decision to actual sentence-group IDs')
  covered.update(links)
 if read(run/'run-state.json').get('editorialRegressionVersion'):
  try:
   for error in module('editorial_regression').planning(run,plan,beats,sound):fail('beats.editorialProof',error)
  except (KeyError,IndexError,TypeError,ValueError,OSError,subprocess.SubprocessError) as exc:fail('beats.editorialProof','Invalid input: '+str(exc))
 for b in beats:
  bid=b.get('id')
  if bid not in covered:fail(str(bid),'No sound judgment for this beat; intentional silence requires its own reason')
  row=b.get('musicDecision',{})
  if row.get('decision') not in ['use','silence','preserve'] or not row.get('reason'):fail(str(bid),'Resolve music role now, alongside picture and sound')
  elif row['decision']!=music.get('decision') and not row.get('intervalOverride'):fail(str(bid),'Music choice differs from global plan without a declared interval')
 seg=next(x for x in plan['segmentExecution']['segments'] if x['id']==plan['segmentExecution']['activeSegmentId'])
 if abs(plan.get('durationSeconds',-1)-(seg['timelineRange'][1]-seg['timelineRange'][0]))>0.05:fail('segments','durationSeconds must be current segment duration; timelineRange preserves global placement')
 for b in beats:
  for c in b.get('nativeChoices',[]):
   if c.get('kind') not in ['picture','subtitle']:continue
   if not c.get('nativePosition') or not c.get('finalPosition'):fail(b['id'],'Declare native/final position for each animated layer')
   if c.get('finalPosition')=='top' and (c.get('nativePosition')!='top' or not evidence(c.get('nativePositionEvidence'),b['id'])):fail(b['id'],'Non-native-top animated subtitles cannot be moved to top')
  for k in ['sourceText','emotion','wordAnchors','beforeState','stateChange','readingHandoff']:
   if not b.get(k):fail(b['id'],'Current semantic/emotion/timing decision missing: '+k)
  for anchor in b.get('wordAnchors',[]):
   if not isinstance(anchor,dict) or not anchor.get('word') or not isinstance(anchor.get('time'),(float,int)) or not 0<=anchor['time']<=plan['durationSeconds'] or not evidence(anchor.get('evidence'),b['id']):fail(b['id'],'Word anchor must bind actual transcript timing inside current segment')
 voice=plan.get('voiceBrief',{})
 evidence(voice.get('source'),'voiceBrief.source')
 if not isinstance(voice.get('speed'),(int,float)) or voice.get('speed',0)<=0 or voice.get('pitch') not in ['preserve','intentional-change'] or not voice.get('levelApproach'):fail('voiceBrief','Decide speed, pitch and speech-level approach before batch work')
 render=plan.get('renderBrief',{})
 if any(not isinstance(render.get(k),(int,float)) or render.get(k,0)<=0 for k in ['width','height','fps']) or not render.get('nativeRasterStrategy'):fail('renderBrief','Decide actual raster/font/mask strategy before batch work')
 cal=load('analysis/audio-calibration.json')
 if evidence(cal.get('measurementEvidence'),'audio-calibration.measurementEvidence'):
  if not cal.get('voiceSource') or cal['voiceSource'].get('sha256')!=voice.get('source',{}).get('sha256'):fail('audio-calibration','Calibrate against this recording, not another film')
  examples=cal.get('examples',[])
  used_roles={e.get('primaryOrSupport') for o in sound.get('opportunities',[]) if o.get('decision')=='use' for e in o.get('events',[])}
  if used_roles and not examples:fail('audio-calibration','Calibrate representative sounds for the roles actually chosen before batch mixing')
  for e in examples:
   evidence(e.get('preparedEvent'),str(e.get('id')))
   if e.get('role') not in ['primary','support'] or not all(isinstance(e.get(k),(int,float)) and math.isfinite(e[k]) for k in ['bodyDbfs','speechReferenceDbfs','bodyVsMusicDb']):fail('audio-calibration','Measured voice/body/music comparison required')
   if e.get('role')=='primary' and e.get('bodyVsMusicDb',-999)<0:fail('audio-calibration','Principal sound buried under music before production; fix calibration first')
  if not used_roles.issubset({e.get('role') for e in examples}):fail('audio-calibration','Calibrate each actually used sound role; do not invent sounds to satisfy a quota')
 try:
  mr=module('music_review').audit(run,{},plan.get('durationSeconds',1e9),planning=True)
  for row in mr['issues']:fail('music',row['message'])
 except (ValueError,KeyError,OSError) as ex:fail('music',str(ex))
 return {'pass':not issues,'issues':issues,'bindings':bindings,'batchProductionAllowed':not issues,'meaning':'Current upfront decisions and calibration, not aesthetic or hearing certification'}

def _require(run,uid=None,request=None,input_file=None):
 run=Path(run).resolve();q=audit(run)
 (run/'qa').mkdir(exist_ok=True);(run/'qa/preproduction.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),'utf8')
 if not q['pass']:
  invalidate(run,q['issues']);raise ValueError('Before batch production resolve the current plan: '+str(q['issues']))
 acknowledge_repairs(run)
 plan=read(run/'analysis/selection-plan.json')
 active=plan.get('segmentExecution',{}).get('activeSegmentId');active_ids=next((s.get('beatIds',[]) for s in plan.get('segmentExecution',{}).get('segments',[]) if s.get('id')==active),[])
 current_beats=[b for b in plan['beats'] if b.get('id') in active_ids]
 if uid and uid not in {c.get('uid') for b in current_beats for c in b.get('nativeChoices',[])}:raise ValueError('Native call is outside the current semantic segment')
 if uid and input_file:
  jobs=[c.get('renderInput',{}) for b in current_beats for c in b.get('nativeChoices',[]) if c.get('uid')==uid]
  if not any(j.get('sha256')==sha(input_file) and resolve_path(run,j.get('path','MISSING'))==Path(input_file).resolve() for j in jobs):raise ValueError('Native job/config is not the one frozen in this beat; update the affected plan first')
 if request:
  # Native event input must be compiled from the committed decisions, not a separate event list.
  audio=read(run/'analysis/audio-plan.json');ref=audio.get('compiledNativeRequest',{})
  if resolve_path(run,ref.get('path','MISSING'))!=Path(request).resolve() or ref.get('sha256')!=sha(request):raise ValueError('Mix request is not bound to current sound decisions')
  if audio.get('soundDecisionsSha256')!=sha(run/'analysis/sound-decisions.json'):raise ValueError('Sound choices changed; regenerate mix request from current plan')
  expected=[e.get('nativeEvent') for o in read(run/'analysis/sound-decisions.json')['opportunities'] if set(o.get('beatIds',[]))<=set(active_ids) and o.get('decision')=='use' for e in o.get('events',[])]
  if any(not isinstance(e,dict) for e in expected) or read(request).get('events')!=expected:raise ValueError('Actual sound event list differs from upfront decisions; regenerate from the affected plan')
  for o in read(run/'analysis/sound-decisions.json')['opportunities']:
   for e in o.get('events',[]):
    ne=e['nativeEvent']
    if abs(ne.get('anchor_seconds',-999)+ne.get('offset_seconds',0)-e['anchorSeconds'])>1/48000:raise ValueError('Compiled source start differs from the planned audible-action alignment')
    if abs(ne.get('trim_duration_seconds',-999)-e['durationSeconds'])>1/48000:raise ValueError('Compiled sound duration differs from the planned action/tail')
 return q

def require(run,uid=None,request=None,input_file=None):
 try:return _require(run,uid,request,input_file)
 except (ValueError,KeyError,OSError,TypeError) as e:
  if (Path(run)/'analysis/editing-state.json').is_file():invalidate(run,[{'message':str(e),'failureReturn':'choreographed'}])
  raise

def compile_sound(run):
 run=Path(run).resolve();require(run);plan=read(run/'analysis/selection-plan.json');sound=read(run/'analysis/sound-decisions.json')
 events=[e.get('nativeEvent') for o in sound['opportunities'] if set(o.get('beatIds',[]))<=set(active_ids(plan)) and o['decision']=='use' for e in o.get('events',[])]
 if any(not isinstance(e,dict) for e in events):raise ValueError('Each chosen event needs its concrete nativeEvent after calibration')
 p=run/'audio/compiled-native-request.json';p.parent.mkdir(exist_ok=True);p.write_text(json.dumps({'duration_seconds':plan['durationSeconds'],'events':events},ensure_ascii=False,indent=2),'utf8')
 ap=run/'analysis/audio-plan.json';audio=read(ap) if ap.is_file() else {};audio.update(compiledNativeRequest={'path':str(p),'sha256':sha(p)},soundDecisionsSha256=sha(run/'analysis/sound-decisions.json'));ap.write_text(json.dumps(audio,ensure_ascii=False,indent=2),'utf8');return {'request':str(p),'events':len(events),'source':'committed sentence-group sound decisions'}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True);a=p.parse_args();q=audit(a.run);print(json.dumps(q,ensure_ascii=False,indent=2));raise SystemExit(0 if q['pass'] else 2)
if __name__=='__main__':main()
