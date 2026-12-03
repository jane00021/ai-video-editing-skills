"""Actual per-event mix measurements and stem reconstruction; never certifies hearing."""
from pathlib import Path
import argparse,hashlib,json,subprocess
import numpy as np
SR=48000
def db(x):return float(20*np.log10(max(float(x),1e-12)))
def rms(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=np.float64)**2))) if np.size(x) else 0.
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def decode(p,native=False):
 # Reproduce native aformat-mono + explicit duplicate, including its exact channel gains.
 args=['-af','aformat=channel_layouts=mono,pan=stereo|c0=c0|c1=c0'] if native else []
 x=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(p),*args,'-ar',str(SR),'-ac','2','-f','f32le','pipe:1']),'<f4').reshape(-1,2).copy()
 if not len(x) or not np.isfinite(x).all():raise ValueError('Invalid audio '+str(p))
 return x
def speech_reference(voice,a,z):
 # Nearby actual speech, not the breath/silence coincident with a short accent.
 lo=max(0,a-SR);hi=min(len(voice),z+SR)
 env=np.array([rms(voice[k:min(k+960,hi)]) for k in range(lo,hi,960)])
 if not len(env) or env.max()<1e-8:return 0.
 active=env[env>max(env.max()*.12,1e-8)]
 return float(np.percentile(active,65)) if len(active) else 0.

def expectation_flags(row,expectation):
 flags=[]
 if not expectation or not expectation.get('reason'):flags.append('Missing current event expectation/reason')
 if row.get('primaryOrSupport')=='primary':
  for key in ['minBodyDbfs','minBodyVsVoiceDb','minBodyVsMusicDb']:
   if not isinstance(expectation.get(key),(int,float)):flags.append('Primary event missing '+key)
  # An intended principal accent beneath the music is not automatically audible.
  # This is a masking failure, not a universal gain or timbre recipe.
  if row['bodyVsMusicDb']<0:flags.append('Primary sound body is below concurrent music; re-score role/source/room')
  if row['speechReferenceDbfs']<=-100:flags.append('No active speech reference; document and measure a suitable neighboring phrase')
 for key,metric in {'minBodyDbfs':'bodyDbfs','minBodyVsVoiceDb':'bodyVsSpeechReferenceDb','minBodyVsMusicDb':'bodyVsMusicDb'}.items():
  if key in expectation and row[metric]<expectation[key]:flags.append(metric+' below event expectation')
 return flags
def audit(plan):
 p=Path(plan);d=json.loads(p.read_text('utf-8-sig'));bindings={str(p.resolve()):sha(p)};stems={}
 def load(item,native=False):
  q=Path(item['path']);q=q if q.is_absolute() else p.parent/q;bindings[str(q.resolve())]=sha(q)
  return decode(q,native)*10**(item.get('gainDb',0)/20)
 for k in ['voice','music','fx','mix']:stems[k]=load(d[k])
 if len({len(x) for x in stems.values()})!=1:raise ValueError('Align stem lengths explicitly')
 n=len(stems['mix']);predicted=np.zeros((n,2),np.float32);rows=[];issues=[]
 for i,e in enumerate(d['events']):
  x=load({'path':e['renderedEventPath'],'gainDb':e.get('mixGainDb',0)},True).mean(axis=1);pan=float(e.get('pan',0));x=x[:,None]*np.array([min(1,1-pan),min(1,1+pan)])
  a=round(e['anchorSeconds']*SR);z=a+len(x)
  if a<0 or z>n:raise ValueError('Event outside actual mix')
  predicted[a:z]+=x;env=np.array([rms(x[k:k+960]) for k in range(0,len(x),960)]);mask=np.repeat(env>max(env.max()*.15,1e-8),960)[:len(x)]
  body=rms(x[mask]);v=rms(stems['voice'][a:z][mask]);m=rms(stems['music'][a:z][mask]);exp=e.get('expectation',{})
  row={'id':e.get('id',str(i)),'semanticRole':e.get('semanticRole'),'primaryOrSupport':e.get('primaryOrSupport'),'anchorSeconds':a/SR,'endSeconds':z/SR,'bodyDbfs':db(body),'bodyVsVoiceDb':db(body)-db(v),'bodyVsMusicDb':db(body)-db(m),'peakDbfs':db(abs(x).max()),'max20msDbfs':db(env.max()),'activeSeconds':float(mask.sum()/SR),'crestDb':db(abs(x).max())-db(body),'expectation':exp,'flags':[]}
  reference=speech_reference(stems['voice'],a,z)
  row.update(speechReferenceDbfs=db(reference),bodyVsSpeechReferenceDb=db(body)-db(reference))
  row['flags']=expectation_flags(row,exp)
  if row['flags']:issues.append({'id':row['id'],'flags':row['flags']})
  rows.append(row)
 fxerror=float(abs(predicted-stems['fx']).max());mixerror=float(abs(stems['voice']+stems['music']+stems['fx']-stems['mix']).max())
 passed=bool(fxerror<2e-5 and mixerror<2e-5 and abs(stems['mix']).max()<1)
 return {'schemaVersion':2,'bindings':bindings,'events':rows,'issues':issues,'stemMetrics':{k:{'rmsDbfs':db(rms(x)),'peakDbfs':db(abs(x).max()),'monoRmsDbfs':db(rms(x.mean(axis=1)))} for k,x in stems.items()},'reconstructedFxMaxError':fxerror,'reconstructedMixMaxError':mixerror,'technicalPass':passed,'eventExpectationsMet':not issues,'auditoryApproval':False,'directListening':False,'scope':'Current stems recomputed;20ms body, nearby speech-active reference, principal-accent music masking and event targets; never auditory certification.'}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();d=audit(a.plan);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:d[k] for k in ['technicalPass','eventExpectationsMet','auditoryApproval']}))
if __name__=='__main__':main()
