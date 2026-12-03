"""Check complete first-delivery panel evidence. Does not judge aesthetics."""
import argparse,hashlib,json
from pathlib import Path

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def validate(manifest):
    errors=[];root=Path(manifest).resolve().parent
    try:m=read(manifest)
    except (ValueError,OSError) as exc:return [str(exc)]
    def fail(s):errors.append(s)
    def file(r,label):
        if not isinstance(r,dict) or not r.get('path') or not r.get('sha256'):fail(label+': file record required');return None
        p=Path(r['path']);p=p if p.is_absolute() else root/p
        if not p.is_file():fail(label+': missing file');return None
        if hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']:fail(label+': hash mismatch');return None
        return p.resolve()
    for key in ['styleId','title','profile','references','palette','background','roleSamples','talkingExample','motionSamples','sound','resourceCheck','review']:
        if key not in m:fail('missing section '+key)
    if errors:return errors
    if m.get('schemaVersion')!='1.0':fail('panel schemaVersion must be1.0')
    profilep=file(m['profile'],'profile');checkp=file(m['resourceCheck'],'resourceCheck')
    profile=read(profilep) if profilep else {};check=read(checkp) if checkp else {}
    if check.get('status')!='passed' or check.get('errors'):fail('resource bindings not passed')
    if not m['references']:fail('reference evidence required')
    for r in m['references']:
        file(r.get('asset'),'reference')
        if not r.get('observation'):fail('reference observation required')
    if not m['palette'] or any(not all(p.get(k) for k in ['role','color','use']) for p in m['palette']):fail('palette roles/color/use required')
    file(m['background'].get('asset'),'background')
    if not m['background'].get('notes'):fail('background material decision required')
    roles={}
    for r in m['roleSamples']:
        role=r.get('role');roles[role]=r;file(r.get('sample'),'role sample '+str(role))
        if not r.get('style'):fail('role style required '+str(role))
        if not r.get('fonts'):fail('actual fonts required '+str(role))
        for f in r.get('fonts',[]):file(f,'font '+str(role))
    required={'mainCaption','auxiliaryTitle','cardTitle','bodyLabel','smallNote'}
    if not required<=roles.keys():fail('role samples missing '+','.join(sorted(required-roles.keys())))
    t=m['talkingExample'];file(t.get('asset'),'talking example');file(t.get('receipt'),'talking receipt')
    if not t.get('colorUse') or not t.get('scope') or t.get('captionRole')!='mainCaption':fail('talking role/color/scope missing')
    kinds=set();known={};catalog=check.get('motionCatalog',{}).get('path')
    if catalog and Path(catalog).is_file():known={e['uid']:e for e in read(catalog)['entries']}
    for motion in m['motionSamples']:
        kind=motion.get('kind');kinds.add(kind);uid=motion.get('uid')
        original=file(motion.get('original'),'native original');file(motion.get('adapted'),'native adapted');file(motion.get('receipt'),'native receipt')
        if not motion.get('routeFiles'):fail('native route files required')
        for f in motion.get('routeFiles',[]):file(f,'native route')
        if uid not in known or known[uid]['kind']!=kind:fail('UID/kind not bound in catalog '+str(uid));continue
        if original and not any(Path(p['path']).is_file() and hashlib.sha256(Path(p['path']).read_bytes()).hexdigest()==hashlib.sha256(original.read_bytes()).hexdigest() for p in known[uid].get('previews',[])):fail('original must match actual catalog preview '+uid)
        if profile.get('styleId')!=m['styleId']:fail('panel/profile style mismatch')
        # Native mappings are current design-run evidence in motionSamples, not permanent style fields.
    if not {'visual','subtitle'}<=kinds:fail('actual visual AND subtitle micro required')
    if m['sound'].get('status') not in ['bound-visual-only','scored'] or not m['sound'].get('notes'):fail('sound state/limits required')
    review=m['review']
    if review.get('status')!='awaiting-user-review' or not review.get('scope'):fail('review scope/status required')
    if any(not isinstance(review.get(k),bool) for k in ['continuousViewing','directListening']):fail('honest viewing/listening flags required')
    if review.get('browser',{}).get('status') not in ['passed','limited'] or not review.get('browser',{}).get('notes'):fail('browser verification/limitation required')
    return errors

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);a=p.parse_args();e=validate(a.manifest)
    for x in e:print('ERROR '+x)
    print('Complete panel evidence valid; human style review pending' if not e else 'Panel incomplete')
    raise SystemExit(bool(e))
