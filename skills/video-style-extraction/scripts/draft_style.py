"""Create an unknown-first style design record without inheriting a prior episode."""
from pathlib import Path
import argparse,json,re,hashlib
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--id',required=True);p.add_argument('--name',required=True);p.add_argument('--run',type=Path,required=True);a=p.parse_args()
 if not re.fullmatch('[a-z][a-z0-9-]{1,63}',a.id):p.error('Use lowercase style ID')
 out=a.run.resolve();out.mkdir(parents=True,exist_ok=False)
 roles={k:{'fonts':{},'fill':None,'outline':None,'shadow':None,'backing':None,'position':None,'evidenceStatus':'unknown'} for k in ['mainCaption','auxiliaryTitle','cardTitle','uiLabel','statusLabel']}
 d={'schemaVersion':'1.0','styleId':a.id,'displayName':a.name,'version':'0.1.0','status':{'visual':'draft','newEpisode':'not-approved'},'roles':roles,'visualTokens':{'palette':{},'backgrounds':[]},'editingPreferences':{},'workflow':{'stylePanelRequired':True,'defaultPilotSeconds':30}}
 contract={'schemaVersion':1,'styleId':a.id,'panel':{},'reference':{},'principles':[],'avoid':[],'status':'unknown; fill observed design identity and source hashes before registration'}
 (out/'design-reference.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2),'utf8')
 d['designIdentity']={'path':'design-reference.json','sha256':hashlib.sha256((out/'design-reference.json').read_bytes()).hexdigest(),'requiredBeforeSelection':True}
 (out/'profile.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
 (out/'observations.json').write_text(json.dumps({'observations':[],'actualViewingScope':[],'inferences':[],'userOverrides':[],'directListening':False,'continuousViewing':False},ensure_ascii=False,indent=2),'utf8')
 print(json.dumps({'designRun':str(out),'profile':str(out/'profile.json'),'status':'draft; unknowns retained; no rendering'},ensure_ascii=False))
if __name__=='__main__':main()
