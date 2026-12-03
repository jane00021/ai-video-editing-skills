"""Evidence-backed full-library sound profiles, candidate retrieval and run memory.
No semantic classification here claims direct listening or automatic scene approval.
"""
from pathlib import Path
from resource_paths import read_bindings
from concurrent.futures import ThreadPoolExecutor
import argparse,json,hashlib,subprocess,math
import numpy as np

SKILL=Path(__file__).resolve().parents[1]
bindings=read_bindings(SKILL/'resources.json')
BUNDLE=Path(bindings['sfx']['root'])
KNOWLEDGE=SKILL/'references/sound-knowledge.json'

def read(p):return json.loads(p.read_text('utf8'))
def save(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def identity(assets):return sorted((a['id'],a['sha256']) for a in assets)
def features(path):
 raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-ar','24000','-ac','1','-f','f32le','pipe:1'])
 x=np.frombuffer(raw,dtype='<f4');assert len(x) and np.isfinite(x).all()
 block=480;env=np.array([np.sqrt(np.mean(y*y)) for y in np.array_split(x,max(1,math.ceil(len(x)/block)))])
 active=np.flatnonzero(env>max(float(env.max())*.03,.0001));tstep=len(x)/len(env)/24000
 return {'decodedSeconds':len(x)/24000,'estimatedActiveStart':round(float(active[0]*tstep),4) if len(active) else None,'estimatedActiveEnd':round(min(len(x)/24000,float((active[-1]+1)*tstep)),4) if len(active) else None,'largestSampleAt':round(int(np.argmax(abs(x)))/24000,4),'peakDbfs':round(20*math.log10(max(float(abs(x).max()),1e-10)),2),'rmsDbfs':round(20*math.log10(max(float(np.sqrt(np.mean(x*x))),1e-10)),2),'method':'24k mono signal measurements;3%20msRMS activity threshold, not perceived onset, automatic trim or timbre/emotion proof','directListening':False}

def build():
 runtime=read(BUNDLE/'runtime-assets.json');assets=runtime['assets'];familydoc=read(SKILL/'references/sound-families.json');families=familydoc['families']
 previous=read(KNOWLEDGE) if KNOWLEDGE.is_file() else {};old={p['sha256']:p for p in previous.get('profiles',[])}
 sources=[];approved=[]
 tutorialfile=BUNDLE/'动作音效映射.json';mapping=read(tutorialfile)
 tutorial={}
 for r in mapping['recipes']:
  for a in r.get('candidate_assets',[]):
   tutorial.setdefault(a['asset_id'],[]).append({'recipe':r['id'],'motion':r.get('motion'),'labels':r.get('source_effect_names'),'basis':a.get('relationship'),'preferred':False})
  if r.get('preferred_asset_id'):
   tutorial.setdefault(r['preferred_asset_id'],[]).append({'recipe':r['id'],'motion':r.get('motion'),'labels':r.get('source_effect_names'),'basis':'saved user trim for observed tutorial label; isolation/listening not inferred','preferred':True})
 uses={}
 for r in approved:uses.setdefault(r['assetId'],[]).append(r)
 def profile(a):
  p=BUNDLE/a['path'];assert p.is_file() and sha(p)==a['sha256']
  fs=[f for f in families if a['name'] in f['names']];roles={};why=[];avoid=[];phases=set();ir=[]
  for f in fs:
   for role,w in f['roles'].items():roles[role]=max(w,roles.get(role,0))
   why.append(f['transfer']);avoid.append(f['avoid']);phases.update(f['phases']);ir.append(f['intensity'])
  human=a.get('user_semantic_roles',[])
  for role,words in familydoc['roles'].items():
   if any(v in human for v in words):roles[role]=3
  basis=[]
  if human:basis.append('explicit-user-role-annotation')
  if uses.get(a['id']):basis.append('optional-external-evidence-not-loaded-by-default')
  if a.get('source_recipe_id') or tutorial.get(a['id']):basis.append('observed-tutorial-or-suggested-functional-transfer')
  if fs:basis.append('editorial-family-hypothesis-not-direct-audition')
  signal=old.get(a['sha256'],{}).get('signal') or features(p)
  return {'id':a['id'],'name':a['name'],'sha256':a['sha256'],'path':a['path'],'families':[f['key'] for f in fs] or ['unresolved'],'roles':roles,'roleWords':sorted({w for r in roles for w in familydoc['roles'][r]}),'intensityCandidateRange':[min(x[0] for x in ir),max(x[1] for x in ir)] if ir else [1,3],'possiblePhases':sorted(phases),'useWhen':why or ['New or unresolved source: inspect full context and audition before defining expression.'],'avoid':avoid or ['No role conclusion from filename alone; unresolved does not mean prohibited.'],'userRoleFeedback':human,'evidenceKinds':basis,'approvedUseIds':[x['evidenceId'] for x in uses.get(a['id'],[])],'tutorialEvidence':tutorial.get(a['id'],[]),'sourceRecipe':a.get('source_recipe_id'),'sourceKind':a.get('source_kind','tutorial-trim' if 'tutorial-manual' in a['path'] else 'local-sfx'),'isolationStatus':'not directly verified in this update','directListening':False,'signal':signal,'temporalGuide':{'motion':'align effective sound start and sustaining interval to actual movement; stop after the action, preserve needed natural release','contact':'place chosen transient at actual visible contact/settle, account for source offset','semantic':'align intended perceptual accent to actual spoken stress and visible meaning; neither file start nor every frame is an accent','phrase':'use appropriate sustained phrase while semantically needed; do not force a long source into a tiny universal point'}}
 with ThreadPoolExecutor(max_workers=4) as pool:profiles=list(pool.map(profile,assets))
 result={'schemaVersion':1,'date':'2026-11-13','runtimeManifestSha256':sha(BUNDLE/'runtime-assets.json'),'judgmentInputHashes':{'families':sha(SKILL/'references/sound-families.json'),'humanAnnotations':sha(BUNDLE/'user-semantic-annotations.json')},'assetIdentity':identity(assets),'roleDefinitions':familydoc['roles'],'sourceEvidence':sources+[{'id':'tutorial-map','path':tutorialfile.relative_to(SKILL).as_posix() if tutorialfile.is_relative_to(SKILL) else str(tutorialfile),'sha256':sha(tutorialfile),'available':True},{'id':'human-roles','path':(BUNDLE/'user-semantic-annotations.json').relative_to(SKILL).as_posix() if BUNDLE.is_relative_to(SKILL) else str(BUNDLE/'user-semantic-annotations.json'),'sha256':sha(BUNDLE/'user-semantic-annotations.json'),'available':True}],'profiles':profiles,'approvedUses':approved,'coverage':{'runtimeAssets':len(assets),'profiles':len(profiles),'unresolved':[p['id'] for p in profiles if p['families']==['unresolved']],'approvedEventRecords':len(approved),'assetsUsedInApprovedFilm':len(uses),'directListening':False},'scope':'Full current runtime candidate understanding, evidence, estimated temporal features and transfer hypotheses. It is not automatic scoring, whole-library auditory recognition or new-film approval.'}
 save(KNOWLEDGE,result);return result

def current():
 if not KNOWLEDGE.is_file():raise ValueError('Sound knowledge missing; run build before scoring.')
 d=read(KNOWLEDGE);assets=read(BUNDLE/'runtime-assets.json')['assets']
 if identity(assets)!=[tuple(x) for x in d['assetIdentity']]:raise ValueError('Sound knowledge identity stale; run build after refreshing assets.')
 expected={'families':sha(SKILL/'references/sound-families.json'),'humanAnnotations':sha(BUNDLE/'user-semantic-annotations.json')}
 if d.get('judgmentInputHashes')!=expected:raise ValueError('Sound judgment inputs changed; run build to refresh profiles.')
 return d

def recommend(query='',roles=None,intensity=2,phase=None,window=None,limit=16):
 d=current();defs=d['roleDefinitions'];selected=set();hints=[]
 for token in roles or []:
  matches=[r for r,words in defs.items() if token==r or token in words]
  if not matches:raise ValueError('Unknown role '+token+'; roles: '+', '.join(defs))
  selected.update(matches)
 if query:
  for r,words in defs.items():
   if any(w in query for w in words):selected.add(r);hints.append(r)
 scores=[]
 for p in d['profiles']:
  hit=selected&set(p['roles']);name_match=bool(query and query.casefold() in (p['id']+' '+p['name']).casefold())
  if not hit and not name_match:continue
  score=sum(p['roles'][r] for r in hit)*2+len(hit)+8*name_match
  if p['userRoleFeedback'] and hit:score+=1
  if p['approvedUseIds'] and hit:score+=.5
  if phase:score+=2 if phase in p['possiblePhases'] else -2
  lo,hi=p['intensityCandidateRange'];score+=1 if lo<=intensity<=hi else -3
  detail={'score':round(score,2),'assetId':p['id'],'name':p['name'],'sha256':p['sha256'],'matchedRoles':sorted(hit),'families':p['families'],'intensityCandidateRange':[lo,hi],'useWhen':p['useWhen'],'avoid':p['avoid'],'signal':p['signal'],'evidenceKinds':p['evidenceKinds'],'approvedExamples':[u for u in d['approvedUses'] if u['evidenceId'] in p['approvedUseIds']][:3],'tutorialEvidence':p['tutorialEvidence'][:3],'directListening':False}
  if window:detail['timingConsideration']='Available window '+str(window)+'s; compare chosen excerpt and tail with the scene. Source full duration does not force whole-file use or automatic truncation.'
  scores.append(detail)
 scores.sort(key=lambda x:(-x['score'],x['name']))
 # Rotate equivalent top candidates across families; a ranking is not a winner or whitelist.
 grouped={}
 for x in scores:grouped.setdefault(x['families'][0],[]).append(x)
 ordered=[]
 while any(grouped.values()):
  for family in sorted(grouped,key=lambda k:-(grouped[k][0]['score'] if grouped[k] else -999)):
   if grouped[family]:ordered.append(grouped[family].pop(0))
 return {'query':query,'requestedRoles':sorted(selected),'queryHintsOnly':hints,'negationAndContext':'Free-text hints do not parse negation, irony or speaker intent; editor determines roles from full scene.','matches':len(scores),'shown':len(ordered if limit==0 else ordered[:limit]),'candidates':ordered if limit==0 else ordered[:limit],'fallback':None if scores else {'message':'No exact role/name match; do not claim absence. Read family guide and full profiles, then choose explicit expression roles.','availableRoles':defs},'selectionPolicy':'Compare actual candidates in context; semantic fit, perceptual shape, timing and narration take precedence over retrieval score or past approval.'}

def bootstrap(run):
 d=current();refs=[SKILL/'references/sound-judgment.md',SKILL/'references/sound-mix-execution.md',KNOWLEDGE,SKILL/'references/sound-families.json',BUNDLE/'user-semantic-annotations.json',BUNDLE/'runtime-assets.json',BUNDLE/'音效匹配方法.md']
 brief={'schemaVersion':1,'mode':'inherit-sound-judgment-replan-current-recording','references':[{'path':str(p),'sha256':sha(p)} for p in refs],'assetIdentity':d['assetIdentity'],'coverage':d['coverage'],'approvedEvidence':d['sourceEvidence'],'newDecisionsRequired':['speech meaning and emotion/context','picture actions','auxiliary text actions','semantic primary vs motion support vs silence','candidate comparisons and selection reasons','actual word/action times','source onset/peak/tail and mix masking','audition/encoded review scope'],'commands':{'recommend':str(SKILL/'scripts/sound_knowledge.py')+' recommend --role <role> --query <context> --intensity <1-3> --limit 0','review':str(SKILL/'scripts/sound_knowledge.py')+' review --plan <sound-decisions.json>'},'approval':'No historical episode event table loaded; current choices require their own review.','directListening':False}
 path=Path(run)/'analysis/sound-brief.json';save(path,brief);return {'output':str(path),'runtimeAssets':d['coverage']['runtimeAssets'],'approvedEventRecords':len(d['approvedUses']),'status':'references-and-identity-snapshot-created; not proof editor read/heard or new mix scored'}

def review(plan):
 d=current();p=read(Path(plan));known={a['id']:a for a in d['profiles']};issues=[]
 if not isinstance(p,dict) or not isinstance(p.get('opportunities'),list):raise ValueError('Plan requires opportunities array; see sound-decisions schema.')
 if not p['opportunities']:issues.append({'level':'incomplete','issue':'No sound opportunities recorded; this cannot establish semantic coverage.'})
 for n,o in enumerate(p['opportunities']):
  at=o.get('id',n);decision=o.get('decision');events=o.get('events',[])
  if decision not in ['use','silence']:issues.append({'id':at,'level':'incomplete','issue':'Choose use or justified silence.'})
  if not o.get('reason'):issues.append({'id':at,'level':'incomplete','issue':'Missing semantic use/silence reasoning.'})
  wanted=set(o.get('requiredRoles',[]));primary=[]
  if decision=='use' and not events:issues.append({'id':at,'level':'error','issue':'use decision has no events.'})
  if o.get('actionRemoved') and events:issues.append({'id':at,'level':'error','issue':'Removed action retains sound events.'})
  for e in events:
   asset=known.get(e.get('assetId'))
   if not asset:issues.append({'id':at,'level':'error','issue':'Unknown runtime asset ID.'});continue
   if asset['sha256']!=e.get('sha256'):issues.append({'id':at,'level':'error','issue':'Missing or mismatched source SHA.'})
   if e.get('primaryOrSupport')=='primary':primary.append(e)
   if e.get('semanticRole') not in asset['roles'] and not e.get('transferReason'):issues.append({'id':at,'level':'review','issue':'New functional transfer needs a scene-specific reason, not automatic rejection.'})
   if any(not isinstance(e.get(k),(int,float)) or isinstance(e.get(k),bool) for k in ['anchorSeconds','sourceStartSeconds','durationSeconds']):issues.append({'id':at,'level':'incomplete','issue':'Record actual scene and source timing.'})
   if not e.get('alignment') or 'auditionStatus' not in e:issues.append({'id':at,'level':'incomplete','issue':'Record alignment responsibility and actual audition status.'})
   if e.get('auditionStatus')=='not-directly-auditioned':issues.append({'id':at,'level':'unverified','issue':'Current sound-context audition not performed; do not mark auditory pass.'})
  if decision=='use' and wanted and not any(e.get('semanticRole') in wanted for e in primary):issues.append({'id':at,'level':'review','issue':'Semantic/emotional task is covered only by support/mismatched roles; compare primary alternatives or explain transfer.'})
  if o.get('salient') and not o.get('comparedCandidates') and decision=='use':issues.append({'id':at,'level':'incomplete','issue':'Salient task has no compared candidates recorded.'})
  for c in o.get('comparedCandidates',[]):
   cid=c.get('assetId') if isinstance(c,dict) else c
   if cid not in known and cid not in ['silence','hold']:
    issues.append({'id':at,'level':'error','issue':'Unknown compared candidate ID: '+str(cid)})
   if isinstance(c,dict) and not c.get('reason'):
    issues.append({'id':at,'level':'incomplete','issue':'Candidate needs its own contextual tradeoff; profile/basis copied text is not a comparison reason.'})
 return {'opportunities':len(p['opportunities']),'issues':issues,'technicalFieldsPass':not any(x['level'] in ['error','incomplete'] for x in issues),'auditoryApproval':False,'scope':'Decision/identity/timing coverage review only; not an aesthetic or hearing test.'}

def main():
 ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='command',required=True);sp.add_parser('build')
 r=sp.add_parser('recommend');r.add_argument('--query',default='');r.add_argument('--role',action='append',default=[]);r.add_argument('--intensity',type=int,choices=[1,2,3],default=2);r.add_argument('--phase');r.add_argument('--window',type=float);r.add_argument('--limit',type=int,default=16)
 b=sp.add_parser('bootstrap');b.add_argument('--run',type=Path,required=True)
 v=sp.add_parser('review');v.add_argument('--plan',type=Path,required=True)
 a=ap.parse_args()
 if a.command=='build':d=build();out={'knowledge':str(KNOWLEDGE),'coverage':d['coverage']}
 elif a.command=='recommend':out=recommend(a.query,a.role,a.intensity,a.phase,a.window,a.limit)
 elif a.command=='bootstrap':out=bootstrap(a.run)
 else:out=review(a.plan)
 print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
