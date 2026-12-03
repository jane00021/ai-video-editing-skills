"""Every editing rule is bound to an execution stage and a scoped actual observation."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import *
ROOT=Path(__file__).resolve().parents[1]
# All editing references are included; procedural obligations are checked at the earliest responsible stage.
PHASES={
 'enforced-execution.md':'choreographed','artifact-preservation.md':'analyzed','background-and-type-review.md':'pilot_checked','beat-sheet.md':'analyzed',
 'caption-safe-zone.md':'choreographed','editing-state-machine.md':'choreographed','editing-workflow.md':'choreographed',
 'editorial-decisions.md':'compared','editorial-execution.md':'reviewed','editorial-methods.md':'analyzed',
 'emotion-and-sound.md':'choreographed','execution-conditions.md':'choreographed','execution-obligations.md':'reviewed',
 'feedback-transfer.md':'analyzed','maintenance.md':'analyzed','motion-variety.md':'compared','native-library-contract.md':'compared',
 'native-render-quality.md':'pilot_checked','native-selection.md':'compared','panel-first-method.md':'pilot_checked',
 'pilot-feedback.md':'reviewed','preproduction.md':'choreographed','quality.md':'reviewed','semantic-segments.md':'compared',
 'sound-and-delivery.md':'reviewed','sound-decisions.md':'choreographed','sound-judgment.md':'choreographed',
 'sound-mix-execution.md':'pilot_checked','style-implementation.md':'pilot_checked','style-isolation.md':'compared','style-pack.md':'compared'}

def inventory():
 rules=[];sources=[]
 for name,phase in PHASES.items():
  p=ROOT/'references'/name;text=p.read_text('utf8');sources.append({'path':'references/'+name,'sha256':sha(p)})
  in_code=False
  for n,line in enumerate(text.splitlines(),1):
   if line.startswith('```'):in_code=not in_code;continue
   if in_code or not line.strip() or line.startswith('#') or line.startswith('|---'):continue
   if not any(w in line for w in ['必须','不得','不能','禁止','先','需要','检查','核验','须','失败','优先','记录','验证','实际','保留','不把','不以','不新增','完整','冻结','只','按','放行','防止','不准','source','hash','SHA','required']):continue
   ident=name.removesuffix('.md')+'-'+hashlib.sha256(line.strip().encode()).hexdigest()[:12]
   # duplicate identical paragraphs have one policy identity.
   if any(x['id']==ident for x in rules):continue
   rules.append({'id':ident,'phase':phase,'source':'references/'+name,'line':n,'text':line.strip(),'failureReturn':phase})
 entry=ROOT/'references/video-editing-entrypoint.md'
 if entry.is_file():
  text=entry.read_text('utf8');sources.append({'path':'installed-skill-entrypoint','sha256':hashlib.sha256(text.encode()).hexdigest(),'embeddedText':text})
  for n,line in enumerate(text.splitlines(),1):
   if not line.strip() or line.startswith(('#','---','name:','description:','    ')):continue
   ident='entry-'+hashlib.sha256(line.strip().encode()).hexdigest()[:12]
   rules.append({'id':ident,'phase':'choreographed','source':'installed-skill-entrypoint','line':n,'text':line.strip(),'failureReturn':'choreographed'})
 return {'schemaVersion':2,'sources':sources,'rules':rules,'limits':'Observation identities and coverage enforced; semantics/aesthetics require honest actual inspection.'}

def seal_inventory():
 d=inventory();p=ROOT/'policies/editing-rules.json';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');return {'rules':len(d['rules']),'sources':len(d['sources'])}

def book(run):
 p=Path(run)/'analysis/project-rule-book.json'
 if not p.is_file():p=Path(run)/'analysis/production-runtime/policies/editing-rules.json'
 if not p.is_file():raise ValueError('Missing frozen editing rule book; new independent upgraded run required')
 d=read(p)
 version=Path(run)/'analysis/production-version.json'
 if version.is_file():
  pin=read(version);rel='policies/editing-rules.json';sealed=Path(run)/'analysis/production-runtime'/rel
  if pin.get('files') and pin['files'].get(rel)!=sha(sealed):raise ValueError('Rule book differs from pinned runtime manifest')
 if p.name=='project-rule-book.json' and d!=compose_project(run):raise ValueError('Project rules omitted, altered or no longer match selected style/common methods')
 for ref in d['sources']:
  if 'embeddedText' in ref:
   if hashlib.sha256(ref['embeddedText'].encode()).hexdigest()!=ref['sha256']:raise ValueError('Embedded rule source identity mismatch')
   continue
  src=Path(run)/ref['path'] if ref.get('projectSource') else Path(run)/'analysis/production-runtime'/ref['path']
  if not src.is_file() or sha(src)!=ref['sha256']:raise ValueError('Frozen method differs from rule conditions: '+ref['path'])
 return d

def applicable(run,phase):return [r for r in book(run)['rules'] if r['phase']==phase]

def allowed_observations(run,phase,payload):
 run=Path(run);allowed=set()
 def add(ref):
  try:allowed.add(str(verify(run,ref)))
  except (ValueError,OSError,TypeError):pass
 plan=read(run/'analysis/selection-plan.json');current=scoped(plan)
 if phase=='analyzed':
  probe=read(run/'analysis/source-probe.json');add(probe.get('transcript'))
  for p in ['analysis/source-probe.json','analysis/feedback-discovery.json','analysis/current-authority.json']:
   if (run/p).is_file():allowed.add(str((run/p).resolve()))
 if phase=='compared':
  for c in payload.get('candidates',[]):add(c.get('preview'))
  for b in current['beats']:
   for c in b.get('nativeChoices',[]):add(c.get('evidence'))
 if phase=='choreographed':
  for b in current['beats']:
   for a in b.get('wordAnchors',[]):add(a.get('evidence'))
   for c in b.get('nativeChoices',[]):add(c.get('renderInput'))
  for rel in ['analysis/sound-decisions.json','analysis/music-decisions.json','analysis/caption-placement.json']:
   if (run/rel).is_file():allowed.add(str((run/rel).resolve()))
 if phase=='pilot_checked':
  for ref in payload.get('observedFrames',[]):
   if isinstance(ref,dict):add(ref)
  cal=run/'analysis/audio-calibration.json'
  if cal.is_file():add(read(cal).get('measurementEvidence'))
 if phase=='reviewed':
  encoded=run/'qa/encoded-review.json'
  if encoded.is_file():
   for f in read(encoded).get('frames',[]):add(f)
  for rel in ['qa/mix-audit-current.json','qa/render-chain.json','qa/voice-priority.json','qa/feedback-transfer-review.json','qa/player-review.json']:
   if (run/rel).is_file():allowed.add(str((run/rel).resolve()))
 return allowed

def validate(run,phase,payload):
 rules={r['id']:r for r in applicable(run,phase)};required=set(rules)
 if not required:return
 allowed=allowed_observations(run,phase,payload);seen=set()
 rows=payload.get('ruleObservations',[])
 if payload.get('ruleObservationSet'):
  ref=payload['ruleObservationSet'];p=verify(run,ref);shared=pointer(read(p),ref.get('pointer',''))
  plan=read(Path(run)/'analysis/selection-plan.json')
  if shared.get('segmentId')!=plan['segmentExecution']['activeSegmentId'] or set(shared.get('beatIds',[]))!=set(active_ids(plan)):raise ValueError('Shared observation set belongs to another segment/beat scope')
  rows=rows+shared.get('ruleObservations',[])
 verified={}
 for row in rows:
  ids=set(row.get('ruleIds',[]))
  if not ids or not ids<=required or ids&seen:raise ValueError('Unknown/duplicate rule observation IDs for '+phase)
  if len({rules[x]['source'] for x in ids})>1:raise ValueError('Do not group unrelated method sources into one generic observation')
  if not row.get('observed') or row.get('result') not in ['pass','not-applicable']:raise ValueError('Actual scoped observation or explicit nonapplication required')
  ref=row.get('evidence',{});key=canonical(ref)
  if key not in verified:verified[key]=verify(run,ref)
  p=verified[key]
  if str(p) not in allowed:raise ValueError('Rule evidence is not a current stage artifact: '+str(p))
  if row['result']=='not-applicable' and not row.get('notApplicableReason'):raise ValueError('Explain why this rule does not apply to this beat/scope')
  seen|=ids
 if seen!=required:raise ValueError('Unexecuted '+phase+' rules: '+str(sorted(required-seen)))

def validate_book(run):
 book(run);return True

def compose_project(run):
 run=Path(run);base=read(run/'analysis/production-runtime/policies/editing-rules.json')
 files=[('analysis/editorial-methods/CONTINUATION.md','analyzed'),('analysis/editorial-methods/methods.json','compared')]
 profile=read(run/'analysis/style/profile.json');files.append(('analysis/style/'+profile['designIdentity']['path'],'compared'))
 for rel,phase in files:
  p=run/rel;text=p.read_text('utf8');base['sources'].append({'path':rel,'sha256':sha(p),'projectSource':True})
  if p.suffix=='.json':
   def texts(o,ptr=''):
    if isinstance(o,dict):
     for k,v in o.items():yield from texts(v,ptr+'/'+k)
    elif isinstance(o,list):
     for i,v in enumerate(o):yield from texts(v,ptr+'/'+str(i))
    elif isinstance(o,str):yield ptr,o
   lines=texts(read(p))
  else:lines=[(str(i),line) for i,line in enumerate(text.splitlines(),1)]
  for ptr,line in lines:
   if not any(x in line for x in ['必须','不得','不能','禁止','先','需要','检查','核验','须','失败','优先','记录','验证','实际','保留','判断','观看','任务']):continue
   ident='project-'+hashlib.sha256((rel+ptr+line).encode()).hexdigest()[:16]
   base['rules'].append({'id':ident,'source':rel,'pointer':ptr,'phase':phase,'failureReturn':phase,'text':line})
 return base

def project_book(run):
 run=Path(run);base=compose_project(run);(run/'analysis/project-rule-book.json').write_text(json.dumps(base,ensure_ascii=False,indent=2),'utf8');return {'rules':len(base['rules'])}
