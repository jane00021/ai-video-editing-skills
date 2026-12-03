"""Resolve a verified stable editorial-method release and pin it per run."""
from pathlib import Path
import argparse, hashlib, json, shutil

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(bundle):
    manifest=json.loads((bundle/'release.json').read_text('utf8'))
    for name,digest in manifest['files'].items():
        p=(bundle/name).resolve()
        if not p.is_relative_to(bundle.resolve()) or not p.is_file() or sha(p)!=digest:
            raise ValueError('Editorial method file missing or hash mismatch: '+str(p))
    return manifest
def resolve(skill):
    shared=skill.parent/'.shared/editorial-methods'
    if (shared/'current.json').exists():
        current=json.loads((shared/'current.json').read_text('utf8'))
        bundle=(shared/'releases'/current['version']).resolve()
        if not bundle.is_relative_to((shared/'releases').resolve()):raise ValueError('Invalid release path')
        if sha(bundle/'release.json')!=current['manifestSha256']:raise ValueError('Release registry hash mismatch')
        return bundle, 'shared-stable-release'
    return skill/'references/editorial-methods', 'bundled-release-fallback'
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=['check','bootstrap']);ap.add_argument('--run',type=Path);a=ap.parse_args()
    skill=Path(__file__).resolve().parents[1]
    if a.command=='bootstrap' and a.run is None:ap.error('bootstrap requires --run')
    if a.run:
        run=a.run.resolve();receipt_path=run/'analysis/editorial-methods.json';pinned=run/'analysis/editorial-methods'
        if receipt_path.exists():
            receipt=json.loads(receipt_path.read_text('utf8'));m=verify(pinned)
            if receipt['manifestSha256']!=sha(pinned/'release.json') or receipt['version']!=m['version']:raise ValueError('Pinned method receipt mismatch')
            print(json.dumps({**receipt,'status':'existing-run-pinned-verified'},ensure_ascii=False));return
        if pinned.exists():raise ValueError('Unreceipted method directory exists; inspect before bootstrap: '+str(pinned))
    bundle,source=resolve(skill);m=verify(bundle)
    result={'version':m['version'],'source':source,'sourceBundle':str(bundle),'manifestSha256':sha(bundle/'release.json'),'continuation':str(bundle/'CONTINUATION.md'),'methods':str(bundle/'methods.json'),'status':'verified-not-yet-read'}
    if a.command=='bootstrap':
        pinned.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(bundle,pinned);verify(pinned)
        result.update({'snapshot':'analysis/editorial-methods','continuation':str(pinned/'CONTINUATION.md'),'methods':str(pinned/'methods.json'),'status':'pinned-not-yet-read','newContentMustReplan':True})
        receipt_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
