"""Check current selection/design/placement evidence. Never certifies style or editorial quality."""
from pathlib import Path
from resource_paths import read_bindings
import argparse,hashlib,json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import scoped
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def audit(run):
 run=run.resolve();issues=[];warnings=[]
 def issue(kind,at,message):issues.append({'type':kind,'at':at,'message':message})
 def load(rel):
  p=run/rel
  if not p.is_file():issue('missing-evidence',rel,'Current run evidence required');return {}
  return read(p)
 def file_record(r,at):
  if not isinstance(r,dict) or not r.get('path') or not r.get('sha256'):issue('invalid-file-record',at,'Actual path and SHA required');return False
  p=Path(r['path']);p=p if p.is_absolute() else run/p
  if not p.is_file() or sha(p)!=r['sha256']:issue('identity-mismatch',at,str(p));return False
  return True
 state=load('run-state.json');profile=load('analysis/style/profile.json');review=load('analysis/style-review.json');plan=load('analysis/selection-plan.json');policy=load('analysis/caption-placement.json');plan=scoped(plan)
 sid=state.get('styleId')
 for at,obj in [('profile',profile),('style-review',review),('selection-plan',plan)]:
  if obj.get('styleId')!=sid:issue('style-mismatch',at,'Selected run style must match')
 if (run/'analysis/style/profile.json').is_file() and review.get('profileSha256')!=sha(run/'analysis/style/profile.json'):issue('profile-review-mismatch','style-review','Review must reference frozen profile')
 identity=profile.get('designIdentity',{});design_path=run/'analysis/style'/identity.get('path','MISSING')
 if not design_path.is_file():issue('missing-design-contract','style-review','Do not render from color/font summary alone');design={}
 else:
  design=read(design_path)
  if review.get('designContractSha256')!=sha(design_path):issue('design-review-mismatch','style-review','Review actual selected design contract')
 viewed=review.get('viewedEvidence',[])
 for i,e in enumerate(viewed):
  file_record(e,f'viewedEvidence[{i}]')
  if not e.get('actualViewingScope'):issue('missing-viewing-scope',i,'Record actual visual inspection, not planned reading')
 known={e.get('sha256') for e in viewed if isinstance(e,dict)}
 for key in ['panel','reference']:
  expected=design.get(key,{})
  if expected.get('sha256') not in known:issue('unseen-selected-design',key,'Selected panel/reference needs actual review and scoped evidence')
 for k in ['backgrounds','presenterMediaRelation','typography','motionGrammar','soundTone']:
  row=review.get('dimensions',{}).get(k,{})
  if not row.get('baseline') or not row.get('currentImplementation'):issue('missing-design-comparison',k,'Compare baseline with current implementation')
  if row.get('deviation') and not row.get('currentUserOverride'):issue('unauthorized-style-deviation',k,'Layout convenience is not user authorization')
 if plan.get('sourceSha256')!=state.get('source',{}).get('sha256'):issue('source-mismatch','selection-plan','Use current recording')
 if plan.get('wholeRecordingUnderstood') is not True or not plan.get('wholeRecordingSummary'):issue('incomplete-source-understanding','selection-plan','Understand complete recording before selecting pilot mechanisms')
 beats=plan.get('beats',[])
 if not beats:issue('empty-selection','selection-plan','Initialization is not editorial work')
 bindings=load('analysis/resource-bindings.json');catalog=read(bindings['motion']['catalog']) if bindings.get('motion') else {};uids={e['uid'] for e in catalog.get('entries',[])}
 ext=Path(read_bindings(ROOT/'resources.json')['motion']['extensions'])
 if ext.is_file():uids|={e.get('uid') for e in read(ext).get('entries',[])}
 mechanisms={};choices=0
 for i,b in enumerate(beats):
  at=b.get('id',i)
  for k in ['viewerTask','relation','materialRole','presenterRole','beforeState','stateChange','readingHandoff','wordTimingBasis']:
   if not b.get(k):issue('missing-editorial-reason',at,k)
  alternatives=b.get('alternatives',[])
  salient=b.get('salient') or b.get('readingTakeover') or b.get('repeatOf')
  if salient and not alternatives:issue('missing-real-alternatives',at,'Compare actual native choices and justified hold for salient/repeated tasks')
  for alt in alternatives:
   if alt.get('uid')=='hold':
    if not alt.get('reasonNotChosen'):issue('empty-hold-reason',at,'Explain current hold tradeoff')
   else:
    if alt.get('uid') not in uids:issue('unknown-alternative',at,str(alt.get('uid')))
    file_record(alt.get('evidence'),str(at)+':alternative')
    if not alt.get('relationFit') or not alt.get('reasonNotChosen'):issue('shallow-alternative-comparison',at,'Actual motion relation and tradeoff required')
  layers=b.get('nativeChoices',[])
  if not layers and not b.get('holdReason'):issue('no-visible-responsibility',at,'Choose native mechanism or a concrete hold reason')
  for layer in layers:
   choices+=1
   if layer.get('uid') not in uids:issue('unknown-native-choice',at,str(layer.get('uid')))
   for k in ['kind','mechanism','responsibility','styleFit','entrypoint','phases']:
    if not layer.get(k):issue('missing-native-decision',at,k)
   file_record(layer.get('evidence'),str(at)+':native')
  # Explicit role status prevents all meaningful expression silently ending up as static titles.
  for role in ['picture','auxiliarySubtitle','emotion','sound']:
   row=b.get('expressionRoles',{}).get(role,{})
   if not row and role in ['picture','auxiliarySubtitle']:
    active_kind='picture' if role=='picture' else 'subtitle'
    if not any(x.get('kind')==active_kind for x in layers):continue
   if row.get('decision') not in ['native','material','presenter','hold','silence','not-applicable'] or not (row.get('reason') or row.get('decision') in ['hold','silence','not-applicable'] and b.get('holdReason')):issue('unresolved-expression-role',str(at)+':'+role,'Record adopted or intentionally restrained expression')
  if b.get('readingTakeover') and (not b.get('languageCoverage') or not b.get('speechHideInterval')):issue('incomplete-language-takeover',at,'Record speech coverage, suppression and resume')
  if not b.get('speech') and not b.get('readingTakeover') and not b.get('intentionallyNoSpeechTextReason'):
   issue('missing-speech-evidence',at,'Speech ink cannot silently disappear from the plan; record actual captions, explicit takeover or intentional text-free scope')
  for caption in b.get('speech',[]):
   if caption.get('suppressed'):continue
   if caption.get('fill')!=profile.get('roles',{}).get('mainCaption',{}).get('fill') and not caption.get('currentUserOverride'):issue('speech-style-drift',at,'Preserve selected main speech fill')
   expected_font=profile.get('roles',{}).get('mainCaption',{}).get('fonts',{}).get('zh',{}).get('sha256')
   if caption.get('fontSha256')!=expected_font and not caption.get('currentUserOverride'):issue('speech-font-drift',at,'Use selected role font bytes')
   bb=caption.get('normalizedInkBounds')
   if not isinstance(bb,list) or len(bb)!=4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in bb):issue('missing-speech-ink-bounds',at,'Measured final ink bounds required')
   elif policy.get('speechBand'):
    band=policy['speechBand']
    if bb[0]<band[0] or bb[1]<band[1] or bb[2]>band[2] or bb[3]>band[3]:issue('speech-placement-violation',at,{'bbox':bb,'establishedBand':band})
 return {'styleId':sid,'beats':len(beats),'nativeChoices':choices,'issues':issues,'warnings':warnings,'recordCheckPass':not issues,'styleFidelityPass':None,'editorialQualityPass':None,'platformUIVerified':False,'scope':'Current evidence identity, decision coverage and established speech placement checks. Model/human must assess actual baseline, mechanism fit and encoded visuals; fields alone do not certify quality.'}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path,required=True);ap.add_argument('--output',type=Path);a=ap.parse_args();r=audit(a.run);out=a.output or a.run/'qa/edit-plan-check.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf8');print(json.dumps({'recordCheckPass':r['recordCheckPass'],'issues':len(r['issues']),'warnings':r['warnings'],'output':str(out)},ensure_ascii=False));return 0 if r['recordCheckPass'] else 2
if __name__=='__main__':raise SystemExit(main())
