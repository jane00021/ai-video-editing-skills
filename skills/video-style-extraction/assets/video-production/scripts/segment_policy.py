"""Receipt-bound semantic segments; prior usage is derived, never caller-trusted."""
from pathlib import Path
import sys,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import *

def completed(base,ref,source,visited=None):
 visited=set() if visited is None else visited;p=verify(base,ref)
 if str(p) in visited:raise ValueError('Cyclic segment receipts')
 visited.add(str(p));q=read(p)
 if q.get('schemaVersion')!=2 or q.get('sourceSha256')!=source:raise ValueError('Wrong source or unsealed segment receipt')
 for k in ['output','review','usage','state','plan']:verify(p.parent,q[k])
 review=read(path(p.parent,q['review']['path']));state=read(path(p.parent,q['state']['path']));plan=read(path(p.parent,q['plan']['path']));usage=read(path(p.parent,q['usage']['path']))
 if not review.get('completeExecutionEvidence') or review.get('outputSha256')!=q['output']['sha256']:raise ValueError('Segment review/output mismatch')
 ids=active_ids(plan)
 if ids!=q.get('beatIds') or any(state.get('beats',{}).get(b,{}).get('state')!='ready' for b in ids):raise ValueError('Segment completion not bound to ready beats')
 if usage.get('outputSha256')!=q['output']['sha256']:raise ValueError('Segment usage/output mismatch')
 if state.get('beats') and any(state['beats'][b].get('issues') for b in ids):raise ValueError('Completed segment has unresolved state issues')
 for row in usage.get('occurrences',[]):
  if row.get('kind')!='constant':verify(p.parent,row.get('nativeReceipt'))
 for e in review.get('checkedEvidence',[]):verify(p.parent,e)
 # Recursively verify actual state/context/stage/preview identities, without decoding pictures.
 st=module('editing_state').audit(path(p.parent,q['runRoot']),state)
 if not state.get('context') or st:raise ValueError('Missing/stale completed segment state: '+str(st))
 if q.get('previous'):completed(p.parent,q['previous'],source,visited)
 return q

def prior_usage(run,plan):
 ex=plan['segmentExecution'];ss=ex['segments'];i=next(i for i,s in enumerate(ss) if s['id']==ex['activeSegmentId']);rows=[];last=None
 for seg in ss[:i]:
  ref=seg.get('completionReceipt');q=completed(run,ref,plan['sourceSha256'])
  if q.get('segmentId')!=seg['id'] or q.get('beatIds')!=seg['beatIds'] or q.get('timelineRange')!=seg.get('timelineRange'):raise ValueError('Completion belongs to another segment/range')
  if q.get('previous')!=last:raise ValueError('Missing/reordered segment predecessor')
  usage=read(verify(run,q['usage']))
  for row in usage.get('occurrences',[]):rows.append({**row,'segmentId':seg['id']})
  last=ref
 return rows

def audit(plan,run=None):
 issues=[]
 def fail(at,msg):issues.append({'at':at,'message':msg,'failureReturn':'compared'})
 try:
  ids=active_ids(plan);ex=plan['segmentExecution'];ss=ex['segments'];active=ex['activeSegmentId'];i=next(i for i,s in enumerate(ss) if s['id']==active)
  if ex.get('mode')!='semantic-sequential':raise ValueError('Use semantic-sequential production')
  if len({s['id'] for s in ss})!=len(ss):raise ValueError('Duplicate segment IDs')
  all_ids=[b for s in ss for b in s['beatIds']]
  if len(set(all_ids))!=len(all_ids):raise ValueError('Beats may belong to only one segment')
  prev=None
  for n,s in enumerate(ss):
   if s.get('status')!=('complete' if n<i else 'active' if n==i else 'planned'):raise ValueError('Finish previous segment before next')
   t=s.get('timelineRange')
   if not s.get('semanticBoundaryReason') or not isinstance(t,list) or len(t)!=2 or not 0<=t[0]<t[1] or (prev is not None and abs(t[0]-prev)>1e-6):raise ValueError('Declare contiguous meaning-based timeline ranges')
   prev=t[1]
  if run is None and i:raise ValueError('Prior segment receipts require run context')
  prior=prior_usage(run,plan) if run else []
  if plan.get('priorNativeUsage') is not None and canonical(plan['priorNativeUsage'])!=canonical(prior):raise ValueError('Caller prior ledger differs from sealed actual usage; use derived ledger')
  beats={b['id']:b for b in plan.get('beats',[])};rows=[]
  for bid in ids:
   b=beats[bid];mat=b.get('materialDecision',{})
   if mat.get('strategy') not in ['existing-local','authored-mg-svg','presenter-only'] or not mat.get('reason') or not mat.get('searchRoots'):fail(bid,'Local/user search and material responsibility required')
   if mat.get('strategy') in ['existing-local','authored-mg-svg'] and not mat.get('sources'):fail(bid,'Actual material sources required')
   for c in b.get('nativeChoices',[]):
    if c.get('kind') not in ['picture','subtitle']:continue
    if c.get('exactApprovedReuse'):fail(bid,'Boolean approved reuse is forbidden; use editing-state inherit with exact payload receipt')
    if not c.get('occurrenceId'):fail(bid,'Independent occurrenceId required, including multiple actions in one beat')
    rows.append({**c,'beatId':bid})
  if len({x.get('occurrenceId') for x in rows})!=len(rows):fail('occurrences','Duplicate occurrence IDs cannot hide repetition')
  issues.extend(repetition(rows,prior,run))
 except (ValueError,OSError,KeyError,TypeError,StopIteration) as e:fail('segments',str(e))
 return issues

def seal(run):
 run=Path(run).resolve();plan=read(run/'analysis/selection-plan.json');issues=audit(plan,run)
 if issues:raise ValueError(str(issues))
 ids=active_ids(plan);module('editing_state').guard(run,'ready',ids)
 ex=plan['segmentExecution'];seg=next(s for s in ex['segments'] if s['id']==ex['activeSegmentId']);prior=ex['segments'][:ex['segments'].index(seg)]
 q={'schemaVersion':2,'runRoot':str(run),'sourceSha256':plan['sourceSha256'],'segmentId':seg['id'],'beatIds':ids,'timelineRange':seg['timelineRange'],'previous':prior[-1]['completionReceipt'] if prior else None}
 state=read(run/'run-state.json')
 for k,p in [('output',state['output']),('review',run/'qa/delivery-review.json'),('usage',run/'analysis/motion-usage.json'),('state',run/'analysis/editing-state.json'),('plan',run/'analysis/selection-plan.json')]:q[k]=record(p)
 p=run/'segment-complete.json'
 if p.exists():raise ValueError('Completed segment is immutable; create a scoped revision')
 p.write_text(__import__('json').dumps(q,ensure_ascii=False,indent=2),'utf8');completed(run,record(p),plan['sourceSha256']);return record(p)

def assembly_inputs(run,receipts):
 run=Path(run);plan=read(run/'analysis/selection-plan.json');segments=plan['segmentExecution']['segments']
 if len(receipts)!=len(segments):raise ValueError('Every semantic segment requires a completed receipt before assembly')
 previous=None;outputs=[];all_rows=[]
 for seg,ref in zip(segments,receipts):
  q=completed(run,ref,plan['sourceSha256'])
  if q['segmentId']!=seg['id'] or q['timelineRange']!=seg['timelineRange'] or q['previous']!=previous:raise ValueError('Assembly order/range/receipt chain mismatch')
  usage=read(verify(run,q['usage']));rows=usage.get('occurrences',[])
  failures=repetition(rows,all_rows,run)
  if failures:raise ValueError('Cross-segment assembly repetition: '+str(failures))
  all_rows.extend(rows);outputs.append(q['output']);previous=ref
 return outputs
