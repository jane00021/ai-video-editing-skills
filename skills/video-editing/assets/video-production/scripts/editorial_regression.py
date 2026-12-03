"""Checks attached to existing beat, word, source, sound and output identities."""
import json
import math
import subprocess
from pathlib import Path
import hashlib


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def planning(run, plan, beats, sound):
    errors=[]
    root=Path(run)
    cache={}
    if plan.get('exportMode') not in ('direct','derived'):
        errors.append('Choose direct composition or a same-edit derived export before rendering')
    for beat in beats:
        key=str(beat.get('id'))
        proof=beat.get('editorialProof')
        if not isinstance(proof,dict) or not proof.get('takeaway'):
            errors.append(key+': determine the viewer takeaway');continue
        text=beat.get('sourceText','')
        marks=proof.get('marks')
        if not isinstance(marks,list) or (not marks and not proof.get('plainReason')):
            errors.append(key+': supply emphasized source spans or a reason to keep this beat plain');continue
        anchors=beat.get('wordAnchors',[])
        last_end=0
        last_time=-1
        for m in marks:
            term=m['text'];start=m['offset'];idx=m['anchor']
            if not term or type(start)!=int or not isinstance(text,str) or start<last_end or text[start:start+len(term)]!=term:
                errors.append(key+': mark does not identify an ordered literal source span');continue
            if type(idx)!=int or not 0<=idx<len(anchors):
                errors.append(key+': missing original word anchor');continue
            anchor=anchors[idx]
            if anchor['time']<last_time or not (term.startswith(anchor['word']) or anchor['word'].startswith(term)):
                errors.append(key+': wrong first word or nonchronological anchor for '+term)
            last_end=start+len(term);last_time=anchor['time']
        for group in proof.get('parallelGroups',[]):
            if not isinstance(group,list) or len(group)<2 or any(not any(m['offset']==token['offset'] and m['text']==token['text'] for m in marks) for token in group):
                errors.append(key+': incomplete parallel emphasis group')
        if proof.get('reading') not in ('source','none') or (proof.get('reading')=='source' and not proof.get('evidence')) or (proof.get('reading')=='none' and proof.get('evidence')):
            errors.append(key+': classify source reading and bind each applicable original')
        for item in proof.get('evidence',[]):
            path=root/item['source'];cue=item['anchor'];hold=item['readUntil']
            if not path.is_file() or type(cue)!=int or not 0<=cue<len(anchors) or not isinstance(hold,(float,int)) or not math.isfinite(hold) or not anchors[cue]['time']<hold<=plan['durationSeconds']:
                errors.append(key+': original material or reading interval invalid');continue
            if path not in cache:
                meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(path)]))['streams'][0]
                cache[path]=(digest(path),[meta['width'],meta['height']])
            identity,size=cache[path]
            box=item['target'];w,h=size
            if identity!=item['sha256'] or item['pixels']!=size or len(box)!=4 or not (0<=box[0]<box[2]<=w and 0<=box[1]<box[3]<=h):
                errors.append(key+': evidence hash, native dimensions or original-pixel target mismatch')
            if item.get('treatment') not in ('whole','push','excerpt') or not item.get('fact'):
                errors.append(key+': state the supported fact and chosen reading treatment')
    for op in sound.get('opportunities',[]):
        if op.get('decision')=='silence' and op.get('events'):
            errors.append(str(op.get('id'))+': silent opportunity still carries sound cuts')
    opportunities={o.get('id'):o for o in sound.get('opportunities',[])}
    for family in plan.get('soundRevisionFamilies',[]):
        if not family.get('reason') or not family.get('members'):
            errors.append('Revised sound family has no covered occurrences')
        for member in family.get('members',[]):
            op=opportunities.get(member['id'])
            if not op or op.get('decision')!=member['decision']:
                errors.append(str(member['id'])+': missing or incorrect revised opportunity')
            if member.get('keep'):
                preserved=member['keep']
                files=[e.get('preparedEvent',{}) for e in (op or {}).get('events',[])]
                if preserved not in files or digest(root/preserved['path'])!=preserved['sha256']:
                    errors.append(str(member['id'])+': protected sound slice changed')
    return errors


def reading_review(beats, observed, frames, fps):
    errors=[]
    available={f.get('frame') for f in frames}
    ledger={r.get('id'):r for r in observed}
    for beat in beats:
        for item in beat.get('editorialProof',{}).get('evidence',[]):
            anchor=beat['wordAnchors'][item['anchor']]['time']
            rows=ledger.get(beat['id'],{}).get('sourceReadings',[])
            def valid(r):
                n=r.get('frame')
                return (r.get('sourceSha256')==item['sha256'] and r.get('target')==item['target']
                        and type(n)==int and n in available and round(anchor*fps)<=n<round(item['readUntil']*fps)
                        and r.get('visibleContent') and r.get('readable') is True)
            if not any(valid(r) for r in rows):
                errors.append(beat['id']+': no current encoded, readable source sample at the word/hold interval')
    return errors


def exports(run, plan, primary):
    root=Path(run)
    primary=Path(primary).resolve()
    rows=plan.get('derivedExports',[])
    if plan.get('exportMode') not in ('direct','derived'):
        return ['Missing final export mode']
    seen=set()
    errors=[]
    for row in rows:
        target=(root/row['output']).resolve()
        reference=(root/row['reference']).resolve()
        report=json.loads((root/row['report']).read_text('utf-8-sig'))
        if target in seen or target==reference or report.get('schema')!=1 or report.get('roi')!=[0,0,1,1] or not report.get('frames') or report.get('pass') is not True or report.get('issues')!=[] or report.get('referenceSha256')!=digest(reference) or report.get('outputSha256')!=digest(target) or report.get('referenceSha256')==report.get('outputSha256'):
            errors.append(str(target)+': failed, duplicate, localized-only or stale same-clock comparison')
        seen.add(target)
    if plan.get('exportMode')=='derived' and primary not in seen:
        errors.append('Primary derived export requires its own full-frame comparison')
    return errors
