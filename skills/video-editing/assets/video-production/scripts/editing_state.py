"""Evidence-bound per-beat editing state. Record checks do not judge aesthetics."""
from pathlib import Path
import argparse, hashlib, json, os, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from datetime import datetime, timezone

STATES=['intake','analyzed','compared','choreographed','pilot_checked','rendered','reviewed','ready']
REQUIRED={
'analyzed':['sourceText','sourceRange','primaryTask','relation','emotion','viewerBefore','viewerAfter','materialRole'],
'compared':['primaryTask','candidates','selectedUid','selectionReason','holdReason'],
'choreographed':['before','change','settled','handoff','wordAnchors','pictureRole','subtitleRole','soundRole','nativePosition','finalPosition'],
'pilot_checked':['checks','observedFrames'],
'rendered':['output','nativeReceipts','renderChain'],
'reviewed':['checks','observedFrames','output'],
'ready':['output','deliveryReview','limits']}
CHECKS={'pilot_checked':{'semantic','emotion','groupFit','style','layout','timing'},'reviewed':{'semantic','emotion','groupFit','style','layout','timing','sound'}}

def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()
def pointer(obj,key):
 for part in key.lstrip('/').split('/') if key else []:obj=obj[int(part)] if isinstance(obj,list) else obj[part.replace('~1','/').replace('~0','~')]
 return obj

def refhash(p,ptr=None):
 return hashlib.sha256(json.dumps(pointer(read(p),ptr),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest() if ptr is not None else digest(p)
def verify(rec,root):
 if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):raise ValueError('Evidence requires path and sha256')
 p=Path(rec['path']);p=p if p.is_absolute() else root/p
 if not p.is_file() or refhash(p,rec.get('pointer'))!=rec['sha256']:raise ValueError('Missing/stale evidence: '+str(p))
 return p

def save(root,d):
 p=root/'analysis/editing-state.json';p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8');os.replace(tmp,p)
def load(root):return read(root/'analysis/editing-state.json')
def init(root,beats):
 p=root/'analysis/editing-state.json'
 if p.exists():raise ValueError('State exists; use status/revise, never reset history')
 if len(beats)!=len(set(beats)):raise ValueError('Unique beat IDs required')
 d={'schemaVersion':1,'scope':'per-beat; no aesthetic/user approval inferred','createdAt':stamp(),'context':None,'beats':{k:{'state':'intake','gates':{},'issues':[]} for k in beats},'history':[]};save(root,d);return d

def references(payload):
 if isinstance(payload,dict):
  if 'path' in payload and 'sha256' in payload:yield payload
  for v in payload.values():yield from references(v)
 elif isinstance(payload,list):
  for v in payload:yield from references(v)

def audit(root,d):
 errors=[];checked={}
 def once(rec):
  if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):return verify(rec,root)
  p=Path(rec['path']);p=(p if p.is_absolute() else root/p).resolve();stat=p.stat()
  key=(str(p),rec.get('pointer'),stat.st_size,stat.st_mtime_ns)
  if key not in checked:checked[key]=refhash(p,rec.get('pointer'))
  if checked[key]!=rec['sha256']:raise ValueError('Missing/stale evidence: '+str(p))
  return p
 for bid,b in d['beats'].items():
  if b.get('state') not in STATES:errors.append({'at':bid,'error':'Unknown state'});continue
  if not b.get('inheritance'):
   for phase in STATES[1:STATES.index(b['state'])+1]:
    if phase not in b.get('gates',{}):errors.append({'at':bid+':'+phase,'error':'Missing actual stage gate; state label cannot advance work'})
  if b.get('inheritance'):
   try:
    q=read(once(b['inheritance']))
    for ref in references(q):once(ref)
   except (ValueError,OSError,KeyError) as e:errors.append({'at':bid+':inheritance','error':str(e)})
 for label,g in [('context',d.get('context'))]+[(bid+':'+phase,g) for bid,b in d['beats'].items() for phase,g in b['gates'].items()]:
  if not g:continue
  try:
   p=once(g);payload=pointer(read(p),g.get('pointer',''))
   for ref in references(payload):once(ref)
   phase=label.split(':')[-1]
   if phase in STATES[1:-1]:
    prior={}
    if phase!='analyzed':
     bid=label.rsplit(':',1)[0];old=d['beats'][bid]['gates'].get(STATES[STATES.index(phase)-1])
     if not old:raise ValueError('Missing preceding stage gate')
     prior=pointer(read(once(old)),old.get('pointer',''))
    validate(phase,payload,root,prior)
  except (ValueError,OSError,KeyError,IndexError) as e:errors.append({'at':label,'error':str(e)})
 return errors

def validate(phase,payload,root,prior):
 __import__('rule_conditions').validate(root,phase,payload)
 for field in REQUIRED[phase]:
  if field not in payload or (field!='limits' and payload[field] in [None,'',[],{}]):raise ValueError(phase+': missing '+field)
 refs=list(references(payload))
 if not refs:raise ValueError('Actual artifact/preview/encoding evidence required')
 for ref in refs:verify(ref,root)
 if phase=='analyzed':
  if not isinstance(payload['emotion'],dict) or not payload['emotion'].get('reason') or 'intensity' not in payload['emotion']:raise ValueError('Emotion requires current intensity and contextual reasoning, including neutral/hold')
 if phase=='compared':
  if payload['primaryTask']!=prior['primaryTask']:raise ValueError('Candidate task differs from analyzed task')
  cs=payload['candidates'];selected=payload['selectedUid'];fits=[c for c in cs if payload['primaryTask'] in c.get('supportsTasks',[]) and c.get('viewedObservation') and c.get('tradeoff') and c.get('preview')]
  for c in cs:verify(c['preview'],root)
  if len(fits)<2:raise ValueError('Compare selected mechanism and a genuinely task-relevant native alternative; unrelated filler is not comparison')
  if selected not in {c.get('uid') for c in fits}:raise ValueError('Selected group must be among task-relevant viewed candidates')
  catalog=root/'analysis/resource-bindings.json'
  if catalog.exists():
   cat=read(read(catalog)['motion']['catalog']);ids={x['uid'] for x in cat['entries']};ext=Path(read(catalog)['motion'].get('extensions',''))
   if ext.is_file():ids|={x.get('uid',x.get('id')) for x in read(ext)['entries']}
   if any(c.get('uid') not in ids for c in cs):raise ValueError('Candidate UID absent from real catalog')
 if phase=='choreographed':
  if payload.get('finalPosition')=='top' and payload.get('nativePosition')!='top':raise ValueError('Non-top native subtitle cannot be relocated to top')
  if payload.get('finalPosition')=='top' and not payload.get('nativePositionEvidence'):raise ValueError('Native top position needs actual preview/contract evidence')
 if phase in CHECKS:
  cs=payload['checks'];missing=CHECKS[phase]-set(cs)
  if missing:raise ValueError('Missing expression checks: '+str(sorted(missing)))
  for name in CHECKS[phase]:
   row=cs[name]
   if row.get('result')!='pass' or not row.get('observed') or not row.get('evidence'):raise ValueError('Unresolved '+name+'; return to responsible stage, not pending-review')
   verify(row['evidence'],root)
 if phase=='rendered':verify(payload['output'],root)
 if phase=='reviewed':
  if payload['output']['sha256']!=prior['output']['sha256']:raise ValueError('Review must use current rendered output')
 if phase=='ready':
  if payload['output']['sha256']!=prior['output']['sha256']:raise ValueError('Delivery output changed after review')
  import importlib.util
  spec=importlib.util.spec_from_file_location('state_live_delivery',Path(__file__).with_name('delivery_gate.py'));live=importlib.util.module_from_spec(spec);spec.loader.exec_module(live)
  live.require(root,payload['output']['sha256'],payload['limits'])
  q=read(verify(payload['deliveryReview'],root))
  if q.get('outputSha256')!=payload['output']['sha256'] or not q.get('completeExecutionEvidence'):raise ValueError('Current delivery audit incomplete; fix evidence or actual defects before ready')
  # Unperformed direct listening/continuous viewing/UI tests remain limits, never pass by elapsed time.
  for item in q.get('limits',[]):
   if item not in payload['limits']:raise ValueError('Preserve actual review limits')

def context(root,evidence):
 d=load(root);p=verify(evidence,root);q=pointer(read(p),evidence.get('pointer',''))
 for k in ['source','style','authority','wholeRecordingSummary','scope','affectedBeatIds']:
  if not q.get(k):raise ValueError('Context missing '+k)
 if set(q['affectedBeatIds'])!=set(d['beats']):raise ValueError('Context scope must cover state beat IDs')
 for ref in references(q):verify(ref,root)
 if d.get('context')!=evidence and any(b['gates'] for b in d['beats'].values()):raise ValueError('Context changed after work began; create an independent scoped revision, preserving old evidence')
 d['context']=evidence;d['history'].append({'at':stamp(),'event':'context-bound','evidence':evidence});save(root,d)

def advance(root,bid,evidence):
 d=load(root)
 if not d['context']:raise ValueError('Bind full-recording/style/current user context first')
 errors=[e for e in audit(root,d) if e['at']=='context' or e['at'].startswith(bid+':')]
 if errors:raise ValueError('Stale evidence; revise affected state first: '+str(errors))
 b=d['beats'][bid]
 if b['issues'] and any(x.get('returnTo')!=STATES[STATES.index(b['state'])+1] for x in b['issues']):raise ValueError('Unresolved earlier-stage issue; re-execute responsible stage')
 i=STATES.index(b['state'])
 if i==len(STATES)-1:raise ValueError('Already ready; any change requires revise')
 phase=STATES[i+1];p=verify(evidence,root);payload=pointer(read(p),evidence.get('pointer',''));prior={}
 if i:prior_gate=b['gates'][STATES[i]];prior=pointer(read(verify(prior_gate,root)),prior_gate.get('pointer',''))
 try:validate(phase,payload,root,prior)
 except (ValueError,OSError,KeyError,TypeError) as exc:
  revise(root,bid,phase,'Failed execution condition: '+str(exc));failed=load(root);failed['beats'][bid]['issues']=[{'returnTo':phase,'reason':str(exc)}];save(root,failed);raise
 b['issues']=[];b['gates'][phase]=evidence;b['state']=phase;d['history'].append({'at':stamp(),'event':'advance','beat':bid,'to':phase,'evidence':evidence});save(root,d);return phase

def revise(root,bid,target,reason):
 if target not in STATES[1:]:raise ValueError('Select first stage that needs to be redone')
 d=load(root);b=d['beats'][bid]
 if b.get('inheritance'):
  if target!='analyzed':raise ValueError('Changed inherited footage needs fresh analysis; old approval does not supply missing gates')
  b.pop('inheritance')
 i=STATES.index(target)
 if i>STATES.index(b['state'])+1:raise ValueError('Cannot revise into a future stage')
 invalid={k:v for k,v in b['gates'].items() if STATES.index(k)>=i};b['gates']={k:v for k,v in b['gates'].items() if STATES.index(k)<i};b['state']=STATES[i-1];b['issues']=[]
 d['history'].append({'at':stamp(),'event':'invalidate-and-revise','beat':bid,'redoFrom':target,'reason':reason,'invalidated':invalid});save(root,d)

def guard(root,stage='ready',beats=None):
 d=load(root);errors=audit(root,d)
 if not d['beats']:errors.append({'at':'beats','error':'register actual sentence groups before work'})
 if not d.get('context'):errors.append({'at':'context','error':'not bound'})
 for bid in beats or d['beats']:
  b=d['beats'][bid]
  if STATES.index(b['state'])<STATES.index(stage) or b['issues']:errors.append({'at':bid,'error':'requires '+stage+', actual '+b['state']})
 if errors:raise ValueError(str(errors))
 if stage=='ready':
  import importlib.util
  spec=importlib.util.spec_from_file_location('guard_live_delivery',Path(__file__).with_name('delivery_gate.py'));live=importlib.util.module_from_spec(spec);spec.loader.exec_module(live);live.require(root)
 return {'pass':True,'stage':stage,'beats':beats or list(d['beats']),'aestheticApproval':False}

def inherit(root,bid,evidence):
 d=load(root);b=d['beats'][bid]
 if not d.get('context') or b['state']!='intake':raise ValueError('Inheritance needs bound scope and an untouched intake beat')
 q=read(verify(evidence,root))
 for k in ['approvedOutput','approvalEvidence','unchangedReceipt','range']:
  if not q.get(k):raise ValueError('Inheritance missing '+k)
 for ref in references(q):verify(ref,root)
 proof=read(verify(q['unchangedReceipt'],root))
 if proof.get('comparisonMethod') not in ['packet-copy','decoded-hash'] or not proof.get('oldPayloadSha256') or proof.get('oldPayloadSha256')!=proof.get('newPayloadSha256') or proof.get('range')!=q['range']:raise ValueError('No exact unchanged-region receipt; do not inherit edited/new content')
 b['state']='ready';b['inheritance']=evidence;d['history'].append({'at':stamp(),'event':'inherit-approved-unchanged-region','beat':bid,'evidence':evidence,'scope':'only approved exact unchanged range, not new content or whole-film approval'});save(root,d)


def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path,required=True);sp=ap.add_subparsers(dest='command',required=True)
 p=sp.add_parser('init');p.add_argument('--beats',nargs='+',required=True)
 sp.add_parser('status')
 p=sp.add_parser('register');p.add_argument('--beats',nargs='+',required=True)
 for cmd in ['context','advance','inherit']:
  p=sp.add_parser(cmd);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--pointer')
  if cmd in ['advance','inherit']:p.add_argument('--beat',required=True)
 p=sp.add_parser('revise');p.add_argument('--beat',required=True);p.add_argument('--from-stage',choices=STATES[1:],required=True);p.add_argument('--reason',required=True)
 p=sp.add_parser('fail');p.add_argument('--beat',required=True);p.add_argument('--reason',required=True);p.add_argument('--return-to',choices=STATES[1:],required=True)
 p=sp.add_parser('guard');p.add_argument('--stage',choices=STATES,default='ready');p.add_argument('--beats',nargs='+')
 a=ap.parse_args();root=a.run.resolve()
 if a.command=='init':out=init(root,a.beats)
 elif a.command=='status':d=load(root);out={'beats':{k:v['state'] for k,v in d['beats'].items()},'stale':audit(root,d),'contextBound':bool(d['context'])}
 elif a.command=='register':
  d=load(root)
  if d.get('context') or any(b['gates'] for b in d['beats'].values()):raise ValueError('Cannot replace beats after context binding')
  if len(a.beats)!=len(set(a.beats)):raise ValueError('Unique beat IDs required')
  d['beats']={k:{'state':'intake','gates':{},'issues':[]} for k in a.beats};save(root,d);out=list(d['beats'])
 elif a.command in ['context','advance','inherit']:
  p=a.evidence.resolve();ref={'path':str(p),'sha256':refhash(p,a.pointer)}
  if a.pointer is not None:ref['pointer']=a.pointer
  out=context(root,ref) if a.command=='context' else inherit(root,a.beat,ref) if a.command=='inherit' else advance(root,a.beat,ref)
 elif a.command=='revise':out=revise(root,a.beat,a.from_stage,a.reason)
 elif a.command=='fail':
  revise(root,a.beat,a.return_to,a.reason);d=load(root);d['history'].append({'at':stamp(),'event':'failed-review','beat':a.beat,'reason':a.reason,'returnTo':a.return_to});save(root,d);out={'redoFrom':a.return_to,'ready':False}
 else:out=guard(root,a.stage,a.beats)
 print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
