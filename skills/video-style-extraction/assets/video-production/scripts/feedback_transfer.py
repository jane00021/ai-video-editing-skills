"""Validate scoped feedback carryover evidence; never certify editorial quality."""
from pathlib import Path
import json,hashlib,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import read as read_json, record, verify, canonical, path

def discover(run):
    run=Path(run).resolve();state=read_json(run/'run-state.json');source=state.get('source',{}).get('sha256')
    roots={Path(state.get('workspaceRoot',run)).resolve(),*run.parents};found={};indexes=[]
    for root in roots:
        idx=root/'剪辑任务/接续索引.json'
        if not idx.is_file():continue
        indexes.append(record(idx))
        for row in read_json(idx).get('projects',[]):
            if row.get('sourceSha256')!=source:continue
            ref=row.get('continuation',{});p=path(root,ref.get('path','MISSING'))
            if not p.is_file():raise ValueError('Known feedback continuation is missing: '+str(p))
            data=read_json(p)
            if data.get('source',{}).get('sha256')!=source:raise ValueError('Feedback belongs to another recording')
            found[str(p)]=record(p)
    return {'schemaVersion':2,'sourceSha256':source,'indexes':sorted(indexes,key=lambda x:x['path']),'memories':sorted(found.values(),key=lambda x:x['path']),'required':bool(found)}

def bootstrap(run):
    run=Path(run);d=discover(run);p=run/'analysis/feedback-discovery.json'
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
    items=[]
    for ref in d['memories']:
        q=read_json(verify(run,ref))
        for item in q.get('items',[]):items.append({**item,'sourceMemory':ref})
    if d['required']:
        (run/'analysis/feedback-memory.json').write_text(json.dumps({'schemaVersion':2,'sourceSha256':d['sourceSha256'],'memories':d['memories'],'items':items},ensure_ascii=False,indent=2),'utf8')
    return d

def planning(run,plan):
    run=Path(run);issues=[]
    def fail(msg):issues.append({'at':'feedback','message':msg,'failureReturn':'analyzed'})
    try:
        live=discover(run);saved=read_json(run/'analysis/feedback-discovery.json')
        if live!=saved:raise ValueError('Feedback discovery stale/missing; refresh and replan before production')
        if not live['required']:return issues
        memory=read_json(run/'analysis/feedback-memory.json');transfer=read_json(run/'analysis/feedback-transfer.json')
        if memory.get('memories')!=live['memories'] or memory.get('sourceSha256')!=live['sourceSha256']:raise ValueError('Feedback memory is not the discovered source memory')
        expected=[x for ref in live['memories'] for x in read_json(verify(run,ref)).get('items',[])]
        if [{k:v for k,v in x.items() if k!='sourceMemory'} for x in memory.get('items',[])]!=expected:raise ValueError('Feedback items omitted or changed during import')
        if transfer.get('memorySha256')!=hashlib.sha256((run/'analysis/feedback-memory.json').read_bytes()).hexdigest():raise ValueError('Feedback decisions do not bind current memory')
        rows={x.get('id'):x for x in transfer.get('items',[])};beats={x['id'] for x in plan.get('beats',[])}
        obligations=plan.get('expressionObligations',[])
        for item in memory['items']:
            ident=item['id'];row=rows.get(ident,{})
            if row.get('decision') not in ['apply','adapt','not-applicable'] or not row.get('reason'):fail('Missing current feedback decision: '+ident);continue
            if row['decision']!='not-applicable':
                targets=row.get('targetBeatIds',[])
                if not targets or not set(targets)<=beats:fail('Missing current feedback targets: '+ident)
                if not any(o.get('feedbackId')==ident and set(targets)<=set(o.get('beatIds',[])) for o in obligations):fail('Feedback not bound to actual expression obligations: '+ident)
    except (ValueError,OSError,KeyError,TypeError) as e:fail(str(e))
    return issues

def audit(run,digest,plan):
    run=Path(run);issues=[{'area':'execution-obligations','message':x['message']} for x in planning(run,plan)];memory_path=run/'analysis/feedback-memory.json'
    if issues:return issues
    if not discover(run)['required']:return issues
    def fail(msg):issues.append({'area':'execution-obligations','message':'Feedback transfer: '+msg})
    def read(rel):
        p=run/rel
        if not p.is_file():fail('missing '+rel);return {}
        try:return json.loads(p.read_text('utf-8-sig'))
        except (ValueError,OSError):fail('invalid '+rel);return {}
    def evidence(rec):
        if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):return False
        p=Path(rec['path']);p=p if p.is_absolute() else run/p
        return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
    memory=read('analysis/feedback-memory.json');transfer=read('analysis/feedback-transfer.json');review=read('qa/feedback-transfer-review.json')
    if memory_path.is_file() and transfer.get('memorySha256')!=hashlib.sha256(memory_path.read_bytes()).hexdigest():fail('memory identity mismatch')
    if review.get('outputSha256')!=digest:fail('review is not current encoding')
    items=memory.get('items',[])
    if not items:fail('no scoped feedback items')
    decisions={x.get('id'):x for x in transfer.get('items',[])};observed={x.get('id'):x for x in review.get('items',[])}
    beats={x.get('id') for x in plan.get('beats',[])}
    for item in items:
        ident=item.get('id');d=decisions.get(ident,{});o=observed.get(ident,{});mode=d.get('decision')
        if mode not in ('apply','adapt','not-applicable') or not d.get('reason'):fail('unresolved decision '+str(ident));continue
        if mode=='not-applicable':
            if o.get('result')!='not-applicable' or not o.get('observed'):fail('unexplained nonapplication '+str(ident))
            continue
        targets=d.get('targetBeatIds',[])
        if not targets or any(t not in beats for t in targets):fail('missing actual current beats '+str(ident))
        if o.get('result')!='met' or not o.get('observed') or not o.get('frameNumbers') or not evidence(o.get('encodedEvidence')):fail('not executed/reviewed '+str(ident))
    return issues
