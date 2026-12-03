"""Verify current BGM decisions and stem identity; never certifies musical taste."""
from pathlib import Path
import hashlib,json,math

def audit(run,mix,duration,planning=False):
 run=Path(run);issues=[];checked=[]
 def fail(message):issues.append({'area':'music','message':message})
 def evidence(row):
  if not isinstance(row,dict) or not row.get('path') or not row.get('sha256'):return None
  p=Path(row['path']);p=p if p.is_absolute() else run/p
  if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:return None
  checked.append(row);return p
 p=run/'analysis/music-decisions.json'
 if not p.is_file():return {'pass':False,'issues':[{'area':'music','message':'Missing analysis/music-decisions.json; silence or inheritance also needs an explicit decision'}],'checkedEvidence':[]}
 try:d=json.loads(p.read_text('utf-8-sig'))
 except (ValueError,OSError) as exc:return {'pass':False,'issues':[{'area':'music','message':str(exc)}],'checkedEvidence':[]}
 checked.append({'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 if d.get('decision') not in ['use','silence','preserve']:fail('Choose use, silence or preserve for current BGM')
 for key in ['task','emotion','pace','voicePriorityReason']:
  if not d.get('context',{}).get(key):fail('Missing current music judgment: '+key)
 stem=evidence(d.get('musicStem'))
 if not planning and (stem is None or mix.get('bindings',{}).get(str(stem.resolve()))!=d.get('musicStem',{}).get('sha256')):fail('Music decision is not tied to actual audited music PCM')
 if not planning and not d.get('reviewScope'):fail('Record actual music review scope, including unperformed listening')
 if d.get('decision')=='silence':
  if not d.get('reason'):fail('Silence requires a current editorial reason')
  if not planning and mix.get('stemMetrics',{}).get('music',{}).get('peakDbfs',0)>-100:fail('Silence decision contains non-silent music')
 elif d.get('decision')=='preserve':
  proof=d.get('inheritance',{})
  if not evidence(proof.get('priorDecision')) or not evidence(proof.get('priorMusicStem')):fail('Preserved BGM needs original decision and exact music PCM')
  if proof.get('priorMusicStem',{}).get('sha256')!=d.get('musicStem',{}).get('sha256'):fail('Changed music cannot inherit unchanged treatment')
  if not d.get('reason'):fail('Explain why preserved BGM still fits revised content')
 else:
  selected=evidence(d.get('selectedSource'));candidates=d.get('candidates',[])
  valid=[]
  for c in candidates:
   if not c.get('reason'):fail('Compare music candidates by current pace/emotion/speech')
   if c.get('decision')=='silence':
    if c.get('reason'):valid.append('silence')
   elif evidence(c.get('source')):valid.append(c['source']['sha256'])
   else:fail('Missing actual candidate music source identity')
  if len(set(valid))<2:fail('Compare selected music against another real source or reasoned silence')
  if selected is None or d.get('selectedSource',{}).get('sha256') not in valid:fail('Selected BGM must be among compared sources')
  place=d.get('placement',{})
  for key in ['sourceIn','sourceOut','timelineStart','timelineEnd']:
   if not isinstance(place.get(key),(int,float)) or not math.isfinite(place[key]):fail('Missing actual music boundary: '+key)
  if all(isinstance(place.get(k),(int,float)) for k in ['sourceIn','sourceOut','timelineStart','timelineEnd']):
   if not 0<=place['sourceIn']<place['sourceOut'] or not 0<=place['timelineStart']<place['timelineEnd']<=duration+.05:fail('Invalid BGM source/timeline interval')
  if place.get('endPolicy') not in ['stop','fade','loop','hold']:fail('Declare actual music ending policy')
  if not d.get('treatment',{}).get('reason'):fail('Explain gain/ducking and voice-room treatment')
 return {'pass':not issues,'issues':issues,'checkedEvidence':checked,'auditoryApproval':False}
