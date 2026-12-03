"""Resolve measured text violations; missing inventory is separate from known bad ink."""
from pathlib import Path
import hashlib

NUMERIC={'outside-safe-area','verified-ui-overlap','ink-clipped-by-output-canvas','source-clipping-or-unknown'}
TRANSITIONS={'enter','overshoot','exit'}

def review(audit,decisions,ink,encoded_frames,base=Path('.')):
    numeric=[x for x in audit.get('issues',[]) if x.get('type') in NUMERIC]
    if not numeric:return {'knownViolationsResolved':True,'unresolved':[],'reviewedTransitionFrames':0}
    allowed_frames=set(encoded_frames);measured={(fr['frame'],l['id']):l for fr in ink.get('frames',[]) for l in fr.get('layers',[])}
    accepted=set();errors=[]
    for row in decisions.get('transitionExceptions',[]):
        ident=row.get('id');points=row.get('frames',[]);evidence=row.get('phaseEvidence',{});path=Path(evidence.get('path','MISSING'))
        if not path.is_absolute():path=base/path
        reading=row.get('readingFrame');read_layer=measured.get((reading,ident));problems=[]
        if row.get('phase') not in TRANSITIONS:problems.append('Only actual enter/overshoot/exit may be reviewed as a transition')
        if not row.get('reason') or not points or not all(isinstance(f,int) for f in points):problems.append('Actual phase frames and observation required')
        if not row.get('evidenceFrameNumbers') or any(f not in allowed_frames for f in row.get('evidenceFrameNumbers',[])):problems.append('Actual encoded phase evidence missing')
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=evidence.get('sha256'):problems.append('Native phase/config provenance missing or changed')
        if reading not in allowed_frames or not read_layer:problems.append('Measured encoded stable reading frame missing')
        elif any(x.get('frame')==reading and x.get('id')==ident for x in numeric):problems.append('Stable reading frame itself violates safety')
        # A static out-of-bounds title cannot be excused by naming its entire hold an entrance.
        boxes=[measured.get((f,ident),{}).get('bbox') for f in points]
        if len(points)>1 and len({tuple(b) for b in boxes if b})<2:problems.append('Claimed transition has static measured ink')
        matched=[]
        for f in points:
            matches=[i for i,x in enumerate(numeric) if x.get('id')==ident and x.get('frame')==f and x.get('type')=='outside-safe-area']
            if not matches:problems.append('Exception does not identify a measured boundary issue')
            else:matched.extend(matches)
        if problems:errors.append({'id':ident,'message':'; '.join(sorted(set(problems)))})
        else:accepted.update(matched)
    unresolved=[x for i,x in enumerate(numeric) if i not in accepted]+errors
    return {'knownViolationsResolved':not unresolved,'unresolved':unresolved,'reviewedTransitionFrames':len(accepted),'meaning':'Only reviewed measured motion exceptions; no all-text, platform-UI or aesthetic certification.'}
