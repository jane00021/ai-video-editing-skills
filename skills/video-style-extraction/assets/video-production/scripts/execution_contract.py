"""Typed, canonical upstream contracts: arbitrary evidence files cannot release duties."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import *
# Fixed artifact locations and typed node selectors, never supplied by the author of a pass record.
SPECS={
 'intake':('analyzed',[('analysis/selection-plan.json','/wholeRecordingSummary'),('analysis/selection-plan.json','/voiceBrief'),('analysis/source-probe.json','')]),
 'style':('compared',[('analysis/style-review.json','/dimensions'),('analysis/style-resolved.json','/roles'),('analysis/caption-placement.json','')]),
 'native-selection':('compared',[('analysis/selection-plan.json','/beats'),('analysis/resource-bindings.json','/motion')]),
 'materials':('compared',[('analysis/selection-plan.json','/beats')]),
 'choreography':('choreographed',[('analysis/selection-plan.json','/beats')]),
 'emotion':('analyzed',[('analysis/selection-plan.json','/beats')]),
 'sfx':('choreographed',[('analysis/sound-decisions.json','/opportunities'),('analysis/audio-calibration.json','')]),
 'music':('choreographed',[('analysis/music-decisions.json','')]),
 'render-quality':('choreographed',[('analysis/selection-plan.json','/renderBrief')]),
 'semantic-segments':('compared',[('analysis/selection-plan.json','/segmentExecution')]),
 'review-delivery':('pilot_checked',[('analysis/selection-plan.json','/reviewPlan')]),
 'feedback-versioning':('analyzed',[('analysis/feedback-discovery.json',''),('analysis/production-version.json','')])}
RULES=tuple(SPECS)
def expected(run,rel,ptr):
 p=Path(run)/rel;value=pointer(read(p),ptr)
 if value in [None,'',[],{}]:raise ValueError('Empty canonical execution input: '+rel+ptr)
 return {'path':str(p.resolve()),'pointer':ptr,'sha256':canonical(value)}
def build(run):
 run=Path(run);rows=[]
 for ident,(target,refs) in SPECS.items():rows.append({'id':ident,'failureReturn':target,'evidence':[expected(run,*x) for x in refs]})
 q={'schemaVersion':2,'rules':rows};p=run/'analysis/execution-contract.json';p.write_text(json.dumps(q,ensure_ascii=False,indent=2),'utf8');return q

def catalog_entry(run,uid):
 b=read(Path(run)/'analysis/resource-bindings.json');entries=read(b['motion']['catalog'])['entries']
 if b['motion'].get('extensions') and Path(b['motion']['extensions']).is_file():entries+=read(b['motion']['extensions'])['entries']
 found=[e for e in entries if e.get('uid',e.get('id'))==uid]
 if len(found)!=1:raise ValueError('Native UID must resolve to one registered entry')
 return found[0]

def media_binding(run,c,binding):
 """Validate exact consuming pointer, native-declared slot, media kind and source witness."""
 entry=catalog_entry(run,c['uid']);job=read(verify(run,c['renderInput']));source=verify(run,binding['source']);ptr=binding['inputPointer']
 value=pointer(job,ptr)
 if not isinstance(value,str) or path(run,value)!=source:raise ValueError('Material not at declared consumed input pointer')
 slot=binding['nativeSlot'];contract_path=verify(run,binding['contract']);known=entry.get('contractPath')
 if not known or contract_path!=Path(known).resolve():raise ValueError('Slot contract is not the registered native contract')
 contract=read(contract_path);slots=set(contract.get('target',{}).get('media_slots',[]))
 slots.update(s.get('native_path','').removeprefix('media.') for s in contract.get('current',{}).get('media_slots',[]))
 for profile in contract.get('parameterProfiles',[]):slots.update(profile.get('slotOwnership',[]))
 if binding.get('contractSlotPointer'):
  if not binding['contractSlotPointer'].startswith(('/editableFields/','/media_slots/','/inputs/mediaSlots/','/target/media_slots/','/parameterProfiles/')):raise ValueError('Contract pointer is not a native slot declaration')
  declared=pointer(contract,binding['contractSlotPointer'])
  if declared==slot or isinstance(declared,list) and slot in declared:slots.add(slot)
 if slot not in slots:raise ValueError('Slot is not explicitly declared by native contract: '+slot)
 tokens=ptr.strip('/').split('/');prefix=['config','media'] if entry.get('source')=='commercial' else []
 slot_tokens=slot.split('.')
 expected_tokens=prefix+slot_tokens
 tail=tokens[len(expected_tokens):]
 if tail not in [[],['path'],['src'],['file']] and not (len(tail)==2 and tail[0].isdigit() and tail[1] in ['path','src','file']):raise ValueError('Input pointer is not the media value of the declared slot')
 if tokens[:len(expected_tokens)]!=expected_tokens or any(t.casefold() in ['metadata','notes','unusedmetadata','comment'] for t in tokens):raise ValueError('Media pointer is outside the declared live slot')
 # A slot probe is prepared before segment production; source engine remains read-only.
 witness=binding.get('slotProbe',{});wp=verify(run,witness);w=read(wp)
 if w.get('uid')!=c['uid'] or w.get('nativeSlot')!=slot or w.get('inputPointer')!=ptr or w.get('mediaType')!=binding.get('mediaType'):raise ValueError('Probe is for another native slot/type')
 for key in ['input','output','nativeReceipt','consumerSource']:verify(run,w[key])
 receipt=read(verify(run,w['nativeReceipt']))
 if receipt.get('uid')!=c['uid'] or receipt.get('input',{}).get('sha256')!=w['input']['sha256'] or receipt.get('output',{}).get('sha256')!=w['output']['sha256']:raise ValueError('Native slot probe receipt must bind actual UID/input/output')
 if receipt.get('source',{}).get('sha256')!=w['consumerSource']['sha256']:raise ValueError('Slot probe receipt must bind actual native consumer source')
 if read(verify(run,w['input']))!=job:raise ValueError('Slot probe must use the actual current native input')
 if not path(entry['root'],w['consumerSource']['path']).is_relative_to(Path(entry['root']).resolve()):raise ValueError('Consumer witness must come from the read-only native source')
 if not w.get('observed') or not w.get('frameNumbers') or not w.get('consumedPointers') or ptr not in w['consumedPointers']:raise ValueError('Actual slot consumption/encoded observation required')
 suffix=source.suffix.lower();types={'image':{'.png','.jpg','.jpeg','.webp','.bmp'},'video':{'.mp4','.mov','.mkv','.webm','.avi'},'svg':{'.svg'},'transparent-media':{'.png','.webp','.mov','.webm'}}
 if suffix not in types.get(binding.get('mediaType'),set()):raise ValueError('Media type and actual file suffix mismatch')
 return source

def audit(run,plan):
 run=Path(run);issues=[]
 def fail(rule,msg,bid=None):issues.append({'at':rule,'beatId':bid,'message':msg,'failureReturn':SPECS.get(rule,('compared',))[0]})
 p=run/'analysis/execution-contract.json'
 try:
  d=read(p);rows=d['rules']
  if d.get('schemaVersion')!=2 or len(rows)!=len(SPECS) or len({x['id'] for x in rows})!=len(rows):raise ValueError('Typed execution contract v2 required')
  byid={x['id']:x for x in rows}
  for ident,(target,refs) in SPECS.items():
   try:
    row=byid[ident]
    if row.get('failureReturn')!=target or row.get('evidence')!=[expected(run,*x) for x in refs]:raise ValueError('Wrong canonical artifacts, node, identity or responsible return stage')
   except (ValueError,OSError,KeyError,TypeError) as e:fail(ident,str(e))
 except (ValueError,OSError,KeyError,TypeError) as e:fail('intake',str(e));return issues
 try:
  probe=read(run/'analysis/source-probe.json')
  if probe.get('sourceSha256')!=plan.get('sourceSha256') or not probe.get('streams') or not probe.get('timeMapping') or not probe.get('transcript'):raise ValueError('Current source probe, transcript and source/output mapping required')
  verify(run,probe['transcript'])
  if plan.get('voiceBrief',{}).get('source',{}).get('sha256')!=plan.get('sourceSha256'):raise ValueError('Voice brief belongs to another source recording')
 except (ValueError,OSError,KeyError,TypeError) as e:fail('intake',str(e))
 for b in scoped(plan)['beats']:
  bid=b['id'];mat=b.get('materialDecision',{});aux=mat.get('auxiliaryPlan',{})
  if aux.get('decision') not in ['use','hold'] or not aux.get('reason'):fail('materials','Explicit MG/SVG support or reasoned hold required',bid)
  refs=list(mat.get('sources',[]))+(aux.get('sources',[]) if aux.get('decision')=='use' else [])
  if aux.get('decision')=='use' and not aux.get('sources'):fail('materials','Auxiliary use requires actual media',bid)
  try:
   search=read(verify(run,mat['searchEvidence']))
   if not search.get('roots') or not search.get('queries') or 'results' not in search:raise ValueError('Actual local/user search record required, including empty results')
   if any(not path(run,x).is_dir() for x in search['roots']):raise ValueError('Search roots must be actual local directories')
   for result in search['results']:verify(run,result)
  except (ValueError,OSError,KeyError,TypeError) as e:fail('materials',str(e),bid)
  bound=set()
  for c in b.get('nativeChoices',[]):
   if c.get('kind') not in ['picture','subtitle']:continue
   try:verify(run,c['renderInput'])
   except (ValueError,OSError,KeyError,TypeError) as e:fail('native-selection',str(e),bid)
   for bind in c.get('mediaBindings',[]):
    try:bound.add(str(media_binding(run,c,bind)))
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:fail('materials',str(e),bid)
  for ref in refs:
   try:
    p=verify(run,ref)
    if str(p) not in bound:raise ValueError('Material lacks a verified live native media-slot binding: '+str(p))
   except (ValueError,OSError,KeyError,TypeError) as e:fail('materials',str(e),bid)
 return issues
