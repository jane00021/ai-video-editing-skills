"""Current sound-only delivery checks with exact picture preservation, never visual/auditory approval."""
from pathlib import Path
import hashlib,importlib.util,json,subprocess

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def module(name):
 s=importlib.util.spec_from_file_location('ar_'+name,Path(__file__).with_name(name+'.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def picture_identity(path):
 import av
 h=hashlib.sha256();count=0
 with av.open(str(path)) as f:
  st=f.streams.video[0];codec=hashlib.sha256(st.codec_context.extradata or b'').hexdigest();shape=[st.codec_context.width,st.codec_context.height];fps=str(st.average_rate)
  for p in f.demux(st):
   if p.pts is not None and p.size:h.update(len(bytes(p)).to_bytes(8,'little'));h.update(bytes(p));count+=1
 return {'packetSha256':h.hexdigest(),'codecSha256':codec,'packets':count,'dimensions':shape,'fps':fps}

def outside_picture_identity(path,start,end):
 import av
 h=hashlib.sha256();count=0
 with av.open(str(path)) as f:
  for p in f.demux(f.streams.video[0]):
   if p.pts is None or not p.size:continue
   if not start<=count<end:
    # A bounded mux may carry SPS/PPS in-band to restore a segment's decoder
    # configuration. Compare compressed picture payloads, not inserted headers.
    data=bytes(p);offset=0
    while offset+4<=len(data):
     size=int.from_bytes(data[offset:offset+4],'big');offset+=4;nal=data[offset:offset+size];offset+=size
     if nal and nal[0]&31 in [1,2,3,4,5]:h.update(len(nal).to_bytes(8,'little'));h.update(nal)
   count+=1
 return {'outsidePacketSha256':h.hexdigest(),'totalPackets':count,'excludedRange':[start,end]}

def review(run):
 run=Path(run).resolve();issues=[];checked=[];limits=['Direct listening not performed; no auditory approval','Continuous viewing not performed; picture packets reused without new frame scan','Platform UI not physically measured','Retained picture is not newly approved or a from-scratch visual validation']
 def fail(area,msg):issues.append({'area':area,'message':msg})
 def evidence(rec):
  if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):return None
  p=Path(rec['path']);p=p if p.is_absolute() else run/p
  if not p.is_file() or sha(p)!=rec['sha256']:return None
  checked.append({'path':str(p),'sha256':rec['sha256']});return p
 def load(rel,area,current=False):
  p=run/rel
  if not p.is_file():fail(area,'Missing '+rel);return {}
  checked.append({'path':str(p),'sha256':sha(p)});q=read(p)
  if current and q.get('outputSha256')!=digest:fail(area,'Stale current-output evidence: '+rel)
  return q
 state=load('run-state.json','provenance');out=Path(state.get('output','MISSING'))
 if not out.is_file():return {'completeExecutionEvidence':False,'issues':[{'area':'output','message':'Current sound revision not encoded'}],'limits':limits}
 digest=sha(out);front=module('preproduction').audit(run)
 for row in front['issues']:fail('preproduction',str(row))
 plan=load('analysis/selection-plan.json','editorial');source=evidence(state.get('sourcePicture'));reuse=plan.get('pictureReuse',{})
 bounded=state.get('revisionKind')=='bounded-picture-and-audio'
 if source is None or reuse.get('sourceVideo')!=state.get('sourcePicture') or reuse.get('operation')!=('bounded-native-revision' if bounded else 'packet-copy'):fail('picture-reuse','No current explicitly scoped source picture identity')
 elif bounded:
  span=reuse.get('changedFrameRange',[])
  if len(span)!=2 or not 0<=span[0]<span[1]:fail('picture-reuse','Invalid explicit bounded change range')
  elif outside_picture_identity(source,*span)!=outside_picture_identity(out,*span):fail('picture-reuse','Unchanged picture packets differ outside declared revision')
  patch=load('qa/bounded-picture-review.json','bounded-picture',True)
  if patch.get('changedFrameRange')!=span or not patch.get('nativeMotionPreserved') or not patch.get('changedRangeDecoded'):fail('bounded-picture','Changed native range not actually reviewed/decoded')
  if not evidence(patch.get('nativeReceipt')) or not evidence(patch.get('materialReceipt')):fail('bounded-picture','Missing actual native/material identities')
  for phase in ['entry','reading','exit','neighbor']:
   if not patch.get('phases',{}).get(phase) or any(not evidence(x) for x in patch['phases'][phase]):fail('bounded-picture','Actual current phase evidence missing: '+phase)
  if not patch.get('continuousPresenterFrames') or patch.get('sourceSpeed')!=plan.get('voiceBrief',{}).get('speed'):fail('bounded-picture','Live presenter/frame-clock evidence missing')
  limits[1]='Continuous viewing not performed; only changed native phases inspected and unchanged packets reused'
 else:
  if picture_identity(source)!=picture_identity(out):fail('picture-reuse','Actual compressed picture/codec changed')
 encoding=load('qa/verification.json','encoding');ep=evidence(encoding.get('encodingReceipt'))
 if encoding.get('sha256')!=digest or not encoding.get('audioFullDecode') or ep is None:fail('encoding','Current new audio decode/encoding evidence missing')
 if ep:
  er=read(ep)
  if er.get('output',{}).get('sha256')!=digest or not er.get('pictureReuse',{}).get('unchanged'):fail('picture-reuse','Encoder did not prove exact packet reuse')
  if not er.get('audioFullDecode'):fail('encoding','New AAC not fully decoded')
 mixplan=run/'audio/mix-audit-plan.json'
 if not mixplan.is_file():mix={};fail('sound','Missing actual mix plan')
 else:
  mix=module('sound_mix_audit').audit(mixplan)
  (run/'qa/mix-audit-current.json').write_text(json.dumps(mix,ensure_ascii=False,indent=2),'utf8')
  if not mix['technicalPass'] or not mix['eventExpectationsMet']:fail('sound','Current body, active speech, music or reconstruction failed: '+str(mix['issues']))
  checked.extend({'path':p,'sha256':dg} for p,dg in mix['bindings'].items())
 audio=load('analysis/audio-plan.json','sound');mp=evidence(audio.get('finalMixInput'))
 if mp is None or mix.get('bindings',{}).get(str(mp.resolve()))!=audio.get('finalMixInput',{}).get('sha256'):fail('sound','Final encoder PCM differs from audited mix')
 if ep and read(ep).get('sourceAudio',{}).get('sha256')!=audio.get('finalMixInput',{}).get('sha256'):fail('encoding','Encoder did not use the audited PCM')
 try:module('preproduction').require(run,request=run/'audio/compiled-native-request.json')
 except (ValueError,OSError,KeyError) as ex:fail('sound-plan',str(ex))
 native=load('native-calls/mix-receipt.json','native-sound')
 for p,dg in native.get('bindings',{}).items():
  if not Path(p).is_file() or sha(p)!=dg:fail('native-sound','Actual native input changed: '+p)
 if not native.get('events') or native.get('sha256')!=sha(run/'audio/fx.wav'):fail('native-sound','Native mix receipt does not identify current FX')
 music=module('music_review').audit(run,mix,plan.get('durationSeconds',0));issues.extend(music['issues']);checked.extend(music['checkedEvidence'])
 priority=load('qa/voice-priority.json','voice',True)
 if not evidence(priority.get('measurementEvidence')) or not priority.get('speechWindows'):fail('voice','Missing active-speech voice/music/FX review')
 for w in priority.get('speechWindows',[]):
  if not w.get('limits',{}).get('reason'):fail('voice','Missing current phrase reason')
  for metric,bound in [('fxMinusVoiceDb','maxFxMinusVoiceDb'),('musicMinusVoiceDb','maxMusicMinusVoiceDb')]:
   if metric not in w or bound not in w.get('limits',{}) or w[metric]>w['limits'][bound]:fail('voice','Current phrase masking failed: '+str(w.get('id'))+':'+metric)
 preserved=load('qa/narration-preservation.json','voice',True)
 if not preserved.get('pcmEqual') or preserved.get('actualVoiceSha256')!=plan.get('voiceBrief',{}).get('source',{}).get('sha256'):fail('voice','Narration PCM/speed/pitch preservation not proved')
 alignment=load('qa/aac-alignment.json','sync',True)
 if not alignment.get('anchors') or any(abs(x.get('lagSamples',999))>1 for x in alignment.get('anchors',[])):fail('sync','Current AAC alignment missing/failing')
 browser=load('qa/browser-final.json','playback',True)
 if not browser.get('checks') or any(x.get('error') or x.get('paused') or x.get('ready',0)<2 or x.get('muted') or x.get('volume',0)<=0 for x in browser.get('checks',[])):fail('playback','Current HTML audio playback/seek not checked with sound enabled')
 return {'schemaVersion':2,'output':str(out),'outputSha256':digest,'checkedEvidence':checked,'scope':'explicit bounded picture revision plus current audio checks' if bounded else 'current first-minute sound repair plus preproduction behavioral test; retained picture exactly reused','methodCoverage':{'upfrontAllBeatDecisions':front['pass'],'nativePlanToMix':not any(x['area'] in ['sound-plan','native-sound'] for x in issues),'currentSoundAndVoice':not any(x['area'] in ['sound','voice'] for x in issues),'bgm':music['pass'],'picturePreservedOutsideChanges':not any(x['area'] in ['picture-reuse','bounded-picture'] for x in issues)},'issues':issues,'limits':limits,'completeExecutionEvidence':not issues,'perceptualApproval':False,'userApproved':False}
