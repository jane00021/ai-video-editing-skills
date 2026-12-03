"""Seal an explicit shared production version. Style/library data have separate lifecycles."""
from pathlib import Path
import argparse,hashlib,json,shutil
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--version',required=True);a=ap.parse_args()
 import re
 if not re.fullmatch(r'\d+\.\d+\.\d+',a.version):ap.error('Use a semantic version')
 files={}
 for folder in ['scripts','references','policies']:
  for p in sorted((ROOT/folder).rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts and p.name not in {'sound-knowledge.json','sound-families.json'}:
    # Sound inventories are mutable library data, not frozen production code.
    files[p.relative_to(ROOT).as_posix()]=sha(p)
 files['resources.json']=sha(ROOT/'resources.json')
 m={'version':a.version,'files':files,'scope':'common production code/contracts/bindings, styles and sound-resource profiles separately versioned'}
 history=ROOT/'runtime-history'/a.version
 if history.exists():
  old=json.loads((history/'runtime-manifest.json').read_text('utf8'))
  if old!=m:raise ValueError('Existing runtime version is immutable; use a new version')
 else:
  history.mkdir(parents=True)
  for rel in files:
   p=history/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,p)
  (history/'runtime-manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
 (ROOT/'runtime-manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
 reg=json.loads((ROOT/'registry.json').read_text('utf8'));reg['productionVersion']=a.version
 (ROOT/'registry.json').write_text(json.dumps(reg,ensure_ascii=False,indent=2),'utf8')
 print(json.dumps({'version':a.version,'files':len(files),'history':str(history)},ensure_ascii=False))
if __name__=='__main__':main()
