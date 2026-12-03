"""Turn a saved batch into a traceable revision ledger; never mark edits implemented."""
from pathlib import Path
import argparse, hashlib, json
def read(p): return json.loads(Path(p).read_text('utf-8-sig'))
def plan(run):
    run=Path(run).resolve(); source=run/'feedback/latest.json'; record=read(source); manifest=read(run/'review/manifest.json'); data=record['data']
    if record['baseline']['reviewId']!=manifest['reviewId'] or data['outputSha256']!=manifest['outputSha256']: raise ValueError('Feedback and review baseline differ; resolve against original review before migrating')
    tasks=[]
    for role,size in data['fontSizes'].items():
        before=manifest['roles'][role]['size']
        if size!=before: tasks.append({'id':'font:'+role,'type':'font-size','role':role,'before':before,'requested':size,'unit':'px at current encoded canvas','scope':'whole-current-film','status':'pending'})
    for role,style in data.get('fontStyles',{}).items():
        baseline=manifest['roles'][role].get('fontStyle',{})
        changed={k:v for k,v in style.items() if baseline.get(k)!=v}
        if changed: tasks.append({'id':'font-style:'+role,'type':'font-style','role':role,'before':baseline,'requested':changed,
            'scope':'whole-current-film','status':'pending','renderPolicy':'Prefer actual bold face; otherwise document permitted native ink expansion. Recheck final ink/outline/shadow bounds, alpha and selected fill.'})
    for segment in data['segments']:
        if any([segment['pictureGroup'],segment['subtitleGroup'],segment.get('comboGroup'),segment['notes'],segment['fontSizes'],segment.get('fontStyles')]):
            tasks.append({'id':'segment:'+segment['id'],'type':'segment','sourceOutputRange':[segment['start'],segment['end']],
                'pictureGroup':segment['pictureGroup'],'subtitleGroup':segment['subtitleGroup'],'fontSizes':segment['fontSizes'],
                'comboGroup':segment.get('comboGroup',''),
                'fontStyles':segment.get('fontStyles',{}),
                'verbatim':segment['notes'],'status':'pending','compatibility':'requires native contract/media/word-clock check; never silently substitute'})
    if data['notes']: tasks.append({'id':'overall','type':'overall-note','verbatim':data['notes'],'status':'pending'})
    dest=run/'analysis/feedback-resolution.json'; dest.parent.mkdir(parents=True,exist_ok=True); digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if dest.exists():
        previous=read(dest)
        if previous.get('feedbackSha256')==digest: return previous
        archive=run/'feedback/resolution-history'; archive.mkdir(exist_ok=True,parents=True)
        (archive/(previous['feedbackSha256'][:16]+'.json')).write_bytes(dest.read_bytes())
    result={'schemaVersion':1,'feedbackPath':str(source),'feedbackSha256':digest,'feedbackRevision':record['revision'],
        'baseline':record['baseline'],'requestedScope':data['scope'],'tasks':tasks,'currentFilmApproved':False,
        'styleLearning':{'status':'candidate-after-revised-film-review' if data['scope']=='style-candidate' else 'episode-only',
            'requirement':'Separate user-designated lasting choices, context-specific editing rationale and episode-only clocks. Record approval scope before publishing a new style version.'}}
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8'); return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path,required=True);a=ap.parse_args();r=plan(a.run)
    print(json.dumps({'tasks':len(r['tasks']),'output':str(a.run/'analysis/feedback-resolution.json'),'styleLearning':r['styleLearning']['status']},ensure_ascii=False))
