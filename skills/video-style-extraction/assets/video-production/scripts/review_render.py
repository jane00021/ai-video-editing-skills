"""Join current render evidence without treating plans or signal QA as perceptual approval."""
from pathlib import Path
import argparse,hashlib,json,subprocess,math,importlib.util
from fractions import Fraction
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import scoped,invalidate
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def _review(run):
 run=Path(run).resolve();issues=[];limits=[];checked=[]
 # A user-scoped sound revision verifies exact picture reuse instead of silently
 # redoing or pretending to approve the retained film's visual work.
 scope_state=run/'run-state.json'
 if scope_state.is_file() and read(scope_state).get('revisionKind') in ['audio-only','bounded-picture-and-audio']:
  spec=importlib.util.spec_from_file_location('sound_revision_scope',ROOT/'scripts/audio_revision_review.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);q=m.review(run)
  front=__import__('execution_policy').module('preproduction').audit(run)
  q.setdefault('issues',[]).extend({'area':'preproduction','message':str(x)} for x in front['issues'])
  q['completeExecutionEvidence']=bool(q.get('completeExecutionEvidence')) and front['pass']
  if not q['completeExecutionEvidence']:invalidate(run,q['issues'],'pilot_checked')
  return q
 def issue(area,msg):issues.append({'area':area,'message':msg})
 def load(rel,area):
  p=run/rel
  if not p.is_file():issue(area,'Missing '+rel);return {}
  checked.append({'path':str(p),'sha256':sha(p)});return read(p)
 state=load('run-state.json','provenance');q=load('qa/verification.json','encoding');plan=scoped(load('analysis/selection-plan.json','editorial'))
 def module(name,filename):
  spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/filename);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
 try:
  planned=module('delivery_plan_check','validate_edit_plan.py').audit(run)
  if not planned['recordCheckPass']:issue('editorial','Current plan record checks fail: '+str(len(planned['issues'])))
 except (ValueError,KeyError,FileNotFoundError) as exc:issue('editorial','Plan evidence invalid: '+str(exc))
 sound_decisions=load('analysis/sound-decisions.json','sound')
 if sound_decisions:
  try:
   scored=module('delivery_sound_check','sound_knowledge.py').review(run/'analysis/sound-decisions.json')
   if not scored['technicalFieldsPass']:issue('sound','Sound decisions/candidate comparison incomplete: '+str(len([x for x in scored['issues'] if x['level'] in ['error','incomplete']])))
  except (ValueError,KeyError,FileNotFoundError) as exc:issue('sound','Sound decision evidence invalid: '+str(exc))
 out=Path(state.get('output') or q.get('output') or run/'MISSING')
 if not out.is_absolute():out=run/out
 if not out.is_file():return {'completeExecutionEvidence':False,'issues':issues+[{'area':'output','message':'Current output missing'}],'perceptualApproval':False}
 digest=sha(out);checked.append({'path':str(out),'sha256':digest})
 if q.get('sha256',q.get('outputSha256'))!=digest:issue('encoding','Verification is not bound to current output SHA')
 # Full decoding belongs to actual encoding verification once. Rechecking a report
 # uses metadata and bound decode evidence, not another whole-film frame scan.
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]));v=next(s for s in probe['streams'] if s['codec_type']=='video');count=int(v.get('nb_frames',q.get('frames',0)))
 incremental={'pass':False}
 if not q.get('fullDecode') and q.get('incrementalPictureProof'):
  incremental=module('incremental_picture_check','incremental_picture_review.py').audit(run,q,out,count)
 if not q.get('fullDecode') and not incremental['pass']:issue('encoding','Full decode or approved exact-picture reuse plus changed-range decode not evidenced: '+str(incremental.get('issues',[])))
 if not count:issue('encoding','Decoded frame count missing')
 fps=float(Fraction(v.get('avg_frame_rate','30/1')));duration=count/fps
 current={}
 def current_review(rel,area):
  d=load(rel,area)
  if d and d.get('outputSha256')!=digest:issue(area,'Review not bound to current encoded output')
  current[area]=d;return d
 encoded=current_review('qa/encoded-review.json','encoded-visual')
 frames=encoded.get('frames',[])
 if not frames:issue('encoded-visual','Actual encoded phase/neighbor frame evidence missing')
 for f in frames:
  p=Path(f.get('path','MISSING'));p=p if p.is_absolute() else run/p
  if not p.is_file() or f.get('sha256')!=sha(p):issue('encoded-visual','Encoded frame identity missing/mismatched')
  if not isinstance(f.get('frame'),int) or not 0<=f.get('frame',-1)<count:issue('encoded-visual','Frame outside actual output')
 semantic=current_review('qa/semantic-review.json','semantic')
 decisions={b.get('id'):b for b in semantic.get('beats',[])}
 for b in plan.get('beats',[]):
  row=decisions.get(b.get('id'))
  if not row:issue('semantic','No encoded observation for beat '+str(b.get('id')));continue
  if not row.get('observed') or not row.get('frameNumbers'):issue('semantic','Observation/frame evidence missing: '+str(b.get('id')))
  if any(f not in {x.get('frame') for x in frames} for f in row.get('frameNumbers',[])):issue('semantic','Observation points outside encoded evidence: '+str(b.get('id')))
  if row.get('result')!='met':issue('semantic','Unresolved actual expression: '+str(b.get('id')))
 if state.get('editorialRegressionVersion'):
  try:
   from editorial_regression import reading_review
   for message in reading_review(plan.get('beats',[]),semantic.get('beats',[]),frames,fps):issue('source-reading',message)
  except (TypeError,KeyError,IndexError,ValueError) as error:issue('source-reading',str(error))
 caption=current_review('qa/caption-audit.json','text')
 # Known unsafe ink is a repair item, even when a delivery is explicitly pending review.
 safety={}
 if any(x.get('type') in {'outside-safe-area','verified-ui-overlap','ink-clipped-by-output-canvas','source-clipping-or-unknown'} for x in caption.get('issues',[])):
  safety_decisions=current_review('qa/text-safety-review.json','text-safety')
  ink=load('qa/text-ink.json','text-safety')
  safety=module('delivery_text_safety','text_safety_review.py').review(caption,safety_decisions,ink,[x.get('frame') for x in frames],run)
  for row in safety['unresolved']:issue('text-safety','Known text violation unresolved: '+str(row))
 full_text=caption.get('wholeFilmNumericPass') and caption.get('measuredFrames')==count
 scoped_text=incremental['pass'] and caption.get('currentScopeNumericPass') and sorted(caption.get('measuredFrameRanges',[]))==sorted(incremental.get('decodedFrameRanges',[])) and caption.get('measuredFrames')==sum(z-a for a,z in incremental.get('decodedFrameRanges',[]))
 if not (full_text or scoped_text) or not caption.get('measuredLayers'):issue('text','Complete current text/frame ink evidence missing or failing; retained scope requires exact approved-picture proof')
 if scoped_text:limits.append('Approved unchanged text/pictures inherited by exact VCL identity; no new scan or new numerical text certification for retained range')
 if not caption.get('platformUiMeasured'):limits.append('Platform UI not physically measured; established placement still applies')
 profile=load('analysis/style/profile.json','style')
 if any(r.get('surfaceColors') for r in profile.get('roles',{}).values() if isinstance(r,dict)):
  contrast=current_review('qa/contrast-review.json','contrast')
  if contrast.get('coverageComplete') is not True or not contrast.get('tasks'):issue('contrast','Actual foreground/background checks for used adaptive roles are incomplete')
  for task in contrast.get('tasks',[]):
   if not task.get('reason') or not task.get('readingRange'):issue('contrast','Adaptive color task missing role/context/time responsibility')
   samples=task.get('checks',[])
   if not samples:issue('contrast','No actual background/ink result for '+str(task.get('role')))
   for rec in samples:
    p=Path(rec.get('path','MISSING'));p=p if p.is_absolute() else run/p
    if not p.is_file() or rec.get('sha256')!=sha(p):issue('contrast','Contrast sample identity missing/mismatched');continue
    measured=read(p)
    if not measured.get('pass'):issue('contrast','Selected theme color did not pass its readability check')
    if task.get('role')!=measured.get('role'):issue('contrast','Measured contrast belongs to another role')
 usage=load('analysis/motion-usage.json','motion');receipts=usage.get('receiptRecords',[])
 mandatory_motion=module('mandatory_motion','mandatory_motion_review.py').audit(plan,usage,encoded,run)
 for problem in mandatory_motion['issues']:issue('motion-mandatory',str(problem))
 if not receipts:issue('motion','Actual call receipt identities missing from usage ledger')
 for rec in receipts:
  p=Path(rec.get('path','MISSING'));p=p if p.is_absolute() else run/p
  if not p.is_file() or rec.get('sha256')!=sha(p):issue('motion','Native receipt SHA missing/mismatched')
 for row in usage.get('occurrences',[]):
  if row.get('kind')=='constant':continue
  spans=row.get('activeSpans',[])
  if not spans or not row.get('timingBasis'):issue('motion','Actual visible spans missing: '+str(row.get('id')))
  if not row.get('encodedObservation'):issue('motion','No actual silhouette/reading observation: '+str(row.get('id')))
  if spans and all(isinstance(s,list) and len(s)==2 for s in spans):
   if abs(float(row.get('start',-1))-min(s[0] for s in spans))>1/fps or abs(float(row.get('end',-1))-max(s[1] for s in spans))>1/fps:
    issue('motion','Ledger uses a clause range rather than actual visible spans: '+str(row.get('id')))
  for span in spans:
   if not isinstance(span,list) or len(span)!=2 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in span) or not 0<=span[0]<span[1]<=duration+0.1:issue('motion','Invalid actual visible span')
 audio=load('analysis/audio-plan.json','sound');mix=load('qa/mix-audit.json','sound')
 mixplan=run/'audio/mix-audit-plan.json'
 if not mixplan.is_file():issue('sound','Missing actual mix-audit-plan; cached pass flag cannot release delivery')
 else:
  try:
   mix=module('current_stem_audit','sound_mix_audit.py').audit(mixplan)
   (run/'qa/mix-audit-current.json').write_text(json.dumps(mix,ensure_ascii=False,indent=2),'utf8')
   checked.append({'path':str(run/'qa/mix-audit-current.json'),'sha256':sha(run/'qa/mix-audit-current.json')})
  except (ValueError,KeyError,OSError) as exc:issue('sound','Current mix cannot be recomputed: '+str(exc));mix={}
 music=module('current_music_judgment','music_review.py').audit(run,mix,duration)
 issues.extend(music['issues']);checked.extend(music['checkedEvidence'])
 if not mix.get('technicalPass') or not mix.get('eventExpectationsMet'):issue('sound','Actual stem/body reconstruction audit missing or failing')
 bindings=mix.get('bindings',{})
 for path,dg in bindings.items():
  p=Path(path)
  if not p.is_file() or sha(p)!=dg:issue('sound','Mix audit input has changed: '+path)
 mixrec=audio.get('finalMixInput',{});mp=Path(mixrec.get('path','MISSING'));mp=mp if mp.is_absolute() else run/mp
 if not mp.is_file() or mixrec.get('sha256')!=sha(mp) or str(mp.resolve()) not in bindings:issue('sound','Final encoder PCM is not tied to audited mix input')
 if not audio.get('directListening'):limits.append('Direct listening not performed; no auditory approval')
 if not encoded.get('continuousViewing'):limits.append('Continuous viewing not performed; phase inspection only')
 execution=module('execution_obligation_check','execution_obligations.py').audit(run,digest,plan,mix)
 for problem in execution['issues']:issues.append(problem)
 if not usage.get('occurrences'):issue('motion','Motion/intentional hold ledger empty')
 if not plan.get('beats'):issue('editorial','No current semantic beat plan')
 try:
  front=module('current_upfront','preproduction.py').audit(run)
  for problem in front['issues']:issue('preproduction',str(problem))
 except (ValueError,KeyError,OSError) as exc:issue('preproduction',str(exc))
 if issues:invalidate(run,issues,'pilot_checked')
 areas={'content-and-emotion':['editorial','semantic','preproduction','source-reading'],'style-and-fonts':['style','contrast','text','text-safety'],'native-motion':['motion','motion-mandatory'],'voice-and-sfx':['sound','execution-obligations'],'background-music':['music'],'quality-and-delivery':['encoding','encoded-visual','output','provenance']}
 coverage={k:{'complete':not any(i['area'] in scope for i in issues),'failures':[i for i in issues if i['area'] in scope]} for k,scope in areas.items()}
 return {'schemaVersion':2,'output':str(out),'outputSha256':digest,'frames':count,'checkedEvidence':checked,'methodCoverage':coverage,'issues':issues,'limits':limits,'blockingTextSafetyIssues':any(x['area']=='text-safety' for x in issues),'blockingMotionIssues':not mandatory_motion['pass'],'mandatoryMotionReview':mandatory_motion,'textSafetyReview':safety,'completeExecutionEvidence':not issues,'perceptualApproval':False,'userApproved':state.get('currentFilmApproved') is True,'meaning':'Computed coverage of current execution; no perceptual/user approval. Resolve missing methods before delivery, not via pending-review.'}
def review(run):
 run=Path(run).resolve()
 result=_review(run)
 state_path=run/'run-state.json'
 if not state_path.is_file() or not read(state_path).get('editorialRegressionVersion') or not result.get('output'):
  return result
 try:
  from editorial_regression import exports
  problems=exports(run,read(run/'analysis/selection-plan.json'),result['output'])
 except (KeyError,IndexError,TypeError,ValueError,OSError) as exc:
  problems=['Missing or invalid derivative evidence: '+str(exc)]
 result['methodCoverage']['derivative-exports']={'complete':not problems,'failures':problems}
 if problems:
  rows=[{'area':'derivative-exports','message':x} for x in problems]
  result['issues'].extend(rows);result['completeExecutionEvidence']=False
  invalidate(run,rows,'pilot_checked')
 return result

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path,required=True);ap.add_argument('--output',type=Path);a=ap.parse_args();d=review(a.run);p=a.output or a.run/'qa/delivery-review.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');print(json.dumps({'completeExecutionEvidence':d['completeExecutionEvidence'],'issues':len(d['issues']),'limits':d.get('limits',[]),'output':str(p)},ensure_ascii=False));return 0 if d['completeExecutionEvidence'] else 2
if __name__=='__main__':raise SystemExit(main())
