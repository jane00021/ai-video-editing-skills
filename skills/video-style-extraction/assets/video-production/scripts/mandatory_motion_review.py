"""Require whole-film native occurrence coverage and evidence for repeated grammar."""
from pathlib import Path
import hashlib
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import repetition,scoped

def audit(plan, usage, encoded, base):
    base=Path(base); problems=[]; rows=usage.get('occurrences',[]);plan=scoped(plan)
    def fail(code, detail): problems.append({'type':code,'detail':detail})
    def evidence(rec):
        if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'): return False
        p=Path(rec['path']); p=p if p.is_absolute() else base/p
        return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
    if usage.get('scope')!='whole-film': fail('incomplete-scope','Whole-film occurrence inventory required')
    if not rows: fail('empty-inventory','No actual occurrence inventory')
    if usage.get('outputSha256')!=encoded.get('outputSha256'): fail('output-mismatch','Usage and encoded frame evidence must reference the same output')
    actual_frames={x.get('frame'):x for x in encoded.get('frames',[]) if isinstance(x,dict)}
    for beat in plan.get('beats',[]):
        for choice in beat.get('nativeChoices',[]):
            if choice.get('kind') not in ('picture','subtitle'): continue
            if not any(beat.get('id') in r.get('beatIds',[]) and r.get('groupId')==choice.get('uid') and r.get('kind')==choice.get('kind') for r in rows):
                fail('missing-planned-native',{'beat':beat.get('id'),'uid':choice.get('uid'),'kind':choice.get('kind')})
    seen_group={};seen_shape={};seen_mechanism={}
    for r in sorted(rows,key=lambda x:(x.get('start',0),str(x.get('id','')))):
        if r.get('kind')=='constant': continue
        rid=r.get('id');kind=r.get('kind');group=r.get('groupId');shape=r.get('silhouette')
        if kind not in ('picture','subtitle') or not group or not r.get('mechanism') or not r.get('beatIds'): fail('incomplete-occurrence',rid)
        if not shape or len(str(shape).strip())<8: fail('missing-silhouette',rid)
        if not r.get('semanticTask') or not r.get('timingBasis') or not r.get('activeSpans'): fail('missing-actual-task-or-span',rid)
        if not evidence(r.get('nativeReceipt')): fail('missing-verified-native-receipt',rid)
        points=r.get('encodedFrames',[])
        if not points or any(f not in actual_frames or not evidence(actual_frames[f]) for f in points): fail('missing-actual-encoded-evidence',rid)
    try:
        prior=__import__('execution_policy').module('segment_policy').prior_usage(base,plan)
        problems.extend({'type':'forbidden-repeat','detail':x} for x in repetition(rows,prior,base))
    except (ValueError,OSError,KeyError,TypeError) as e:fail('prior-segment-evidence',str(e))
    return {'pass':not problems,'issues':problems,'scope':'actual occurrence inventory, group identity and manually reviewed visual silhouette; cannot automatically establish semantic necessity or visual quality'}
