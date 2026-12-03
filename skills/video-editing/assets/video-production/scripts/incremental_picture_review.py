"""Verify explicitly approved unchanged pictures without decoding them again.
New/modified picture ranges still require current-output full decode receipts.
"""
from pathlib import Path
import hashlib,json
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def payloads(path,ranges):
 import av
 hashes=[hashlib.sha256() for _ in ranges];counts=[0]*len(ranges);number=0
 with av.open(str(path)) as f:
  for p in f.demux(f.streams.video[0]):
   if p.pts is None or not p.size:continue
   for j,(a,z) in enumerate(ranges):
    if a<=number<z:
     counts[j]+=1;data=bytes(p);i=0
     while i+4<=len(data):
      n=int.from_bytes(data[i:i+4],'big');i+=4;nal=data[i:i+n];i+=n
      if nal and nal[0]&31 in [1,2,3,4,5]:hashes[j].update(len(nal).to_bytes(8,'little'));hashes[j].update(nal)
   number+=1
 return [(n,h.hexdigest()) for n,h in zip(counts,hashes)],number
def audit(run,verification,output,count):
 run=Path(run);issues=[]
 def evidence(rec):
  if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):raise ValueError('Missing evidence identity')
  p=Path(rec['path']);p=p if p.is_absolute() else run/p
  if not p.is_file() or sha(p)!=rec['sha256']:raise ValueError('Stale evidence '+str(p))
  return p
 try:
  proof=read(evidence(verification['incrementalPictureProof']));digest=sha(output)
  if proof['outputSha256']!=digest:raise ValueError('Proof does not bind current encoding')
  source=evidence(proof['approvedOutput']);authority=read(evidence(proof['approvalEvidence']))
  if authority.get('approvedOutput')!=proof['approvedOutput'] or not authority.get('quote'):raise ValueError('No scoped human approval for this source')
  ranges=proof['preservedFrameRanges'];new=proof['decodedFrameRanges'];combined=sorted(ranges+new)
  if not combined or combined[0][0]!=0 or combined[-1][1]!=count or any(a>=z for a,z in combined) or any(combined[i][1]!=combined[i+1][0] for i in range(len(combined)-1)):raise ValueError('Picture coverage has gaps/overlap/invalid bounds')
  a,oldcount=payloads(source,ranges);b,newcount=payloads(output,ranges)
  if a!=b or newcount!=count or any(z>oldcount for _,z in ranges):raise ValueError('Retained compressed pictures changed or source range invalid')
  receipt=read(evidence(proof['encodingReceipt']))
  if receipt.get('output',{}).get('sha256')!=digest or not receipt.get('audioFullDecode'):raise ValueError('Missing current audio decode/encoding receipt')
  rows=receipt.get('changedPictureDecode',[])
  if sorted(r['frameRange'] for r in rows)!=sorted(new) or any(r.get('exitCode')!=0 or not r.get('command') or str(output) not in r['command'] for r in rows):raise ValueError('Every changed interval needs a successful current-output decode command')
  return dict(pass_=True,**{'pass':True},preservedFrameRanges=ranges,decodedFrameRanges=new,scope='Human-approved exact VCL reuse plus current changed-range decode; unchanged pictures not redecoded',issues=[])
 except (KeyError,ValueError,OSError,TypeError) as ex:issues.append(str(ex))
 return {'pass':False,'issues':issues}
