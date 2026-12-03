"""Canonical evidence, scope, repetition and failure rules shared by every gate."""
from pathlib import Path
import hashlib,json,importlib.util,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
STATES=['intake','analyzed','compared','choreographed','pilot_checked','rendered','reviewed','ready']
def module(name):
 s=importlib.util.spec_from_file_location('policy_'+name,Path(__file__).with_name(name+'.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pointer(obj,key):
 if not key:return obj
 if not key.startswith('/'):raise ValueError('Use an exact JSON pointer')
 for part in key[1:].split('/'):
  part=part.replace('~1','/').replace('~0','~');obj=obj[int(part)] if isinstance(obj,list) else obj[part]
 return obj
def canonical(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def path(base,p):
 p=Path(p);return (p if p.is_absolute() else Path(base)/p).resolve()
def record(p):return {'path':str(Path(p).resolve()),'sha256':sha(p)}
def verify(base,ref):
 if not isinstance(ref,dict) or not ref.get('path') or not ref.get('sha256'):raise ValueError('Actual evidence path/hash required')
 p=path(base,ref['path'])
 if not p.is_file():raise ValueError('Missing evidence: '+str(p))
 d=canonical(pointer(read(p),ref['pointer'])) if 'pointer' in ref else sha(p)
 if d!=ref['sha256']:raise ValueError('Stale evidence: '+str(p))
 return p

def active_ids(plan):
 ex=plan.get('segmentExecution',{});ss=[s for s in ex.get('segments',[]) if s.get('id')==ex.get('activeSegmentId') and s.get('status')=='active']
 if len(ss)!=1:raise ValueError('Exactly one active semantic segment required')
 ids=ss[0].get('beatIds',[])
 if not ids or len(ids)!=len(set(ids)):raise ValueError('Unique active beat IDs required')
 return ids

def scoped(plan):
 import copy
 q=copy.deepcopy(plan);ids=set(active_ids(plan));q['beats']=[b for b in q.get('beats',[]) if b.get('id') in ids]
 if {b.get('id') for b in q['beats']}!=ids:raise ValueError('Active semantic beats missing')
 if 'expressionObligations' in q:q['expressionObligations']=[o for o in q['expressionObligations'] if ids.intersection(o.get('beatIds',[]))]
 return q

def chapter_exception(row,base=None):
 e=row.get('repeatException',{})
 if e.get('type')!='chapter-transition' or row.get('semanticRole')!='chapter-navigation' or not e.get('chapterBoundary') or not e.get('navigationReason'):return False
 if base is None:return False
 try:
  p=verify(base,e.get('boundaryEvidence'));b=pointer(read(p),e['boundaryEvidence'].get('pointer',''))
  return b.get('id')==e['chapterBoundary'] and b.get('role')=='chapter-navigation' and bool(b.get('fromChapter')) and bool(b.get('toChapter')) and b['fromChapter']!=b['toChapter']
 except (ValueError,OSError,KeyError,TypeError):return False

def continuous(a,b):
 # Same instance alone cannot hide a second independent task.
 return bool(a.get('instance') and a.get('instance')==b.get('instance') and a.get('continuityTaskId') and a.get('continuityTaskId')==b.get('continuityTaskId') and a.get('end')==b.get('start'))
def repetition(rows,prior=(),base=None):
 issues=[];seen={}
 for i,row in enumerate([*prior,*rows]):
  if row.get('kind')=='constant':continue
  ident=row.get('occurrenceId',row.get('id',str(i)))
  for f in ['uid','mechanism','silhouette']:
   v=row.get('groupId') if f=='uid' and not row.get(f) else row.get(f)
   if not isinstance(v,str) or not v.strip():issues.append({'at':ident,'message':'Missing normalized '+f,'failureReturn':'compared'});continue
   k=(row.get('kind'),f,v.strip().casefold());old=seen.get(k)
   if i>=len(prior) and old and not continuous(old,row) and not chapter_exception(row,base):issues.append({'at':ident,'message':'Forbidden independent repeat of '+f+'; only evidenced chapter navigation can repeat','failureReturn':'compared'})
   seen[k]=row
 return issues

def invalidate(run,issues,default='choreographed'):
 """A failed production entry removes affected downstream gates, preserving history."""
 run=Path(run);p=run/'analysis/editing-state.json'
 if not p.is_file():return
 m=module('editing_state');d=m.load(run)
 try:ids=active_ids(read(run/'analysis/selection-plan.json'))
 except (ValueError,OSError):ids=list(d['beats'])
 for bid in ids:
  b=d['beats'].get(bid)
  if not b:continue
  relevant=[x for x in issues if x.get('beatId') in [None,bid]]
  if not relevant:continue
  target=min([x.get('failureReturn',default) for x in relevant],key=lambda x:STATES.index(x) if x in STATES else 3)
  target='analyzed' if target=='intake' else target
  if target not in STATES[1:]:target=default
  if STATES.index(b['state'])>=STATES.index(target)-1:
   m.revise(run,bid,target,'Mandatory execution failure: '+str(relevant))
   d=m.load(run);d['beats'][bid]['issues']=[{'returnTo':target,'reason':x.get('message',str(x))} for x in relevant];m.save(run,d)

def acknowledge_repairs(run):
 # Only a successful re-audit may clear blockers, never restore invalidated gates.
 m=module('editing_state');run=Path(run);d=m.load(run)
 for bid in active_ids(read(run/'analysis/selection-plan.json')):
  if bid in d['beats']:d['beats'][bid]['issues']=[]
 m.save(run,d)
