from pathlib import Path
import argparse,hashlib,json,math,subprocess,sys
from array import array

ROOT=Path(__file__).resolve().parent

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def number(value,name):
    value=float(value)
    if not math.isfinite(value):raise ValueError(name+' must be finite')
    return value

def render(request_path,output,root=ROOT):
    request_path=Path(request_path).resolve();output=Path(output).resolve();root=Path(root).resolve()
    request=json.loads(request_path.read_text(encoding='utf-8-sig'))
    duration=number(request['duration_seconds'],'duration_seconds')
    if duration<=0:raise ValueError('duration_seconds must be positive')
    assets={}
    manifests=['runtime-assets.json'] if (root/'runtime-assets.json').exists() else ['manifest.json','open-sounds.json']
    for manifest in manifests:
        path=root/manifest
        if path.exists():assets.update({r['id']:r for r in json.loads(path.read_text(encoding='utf-8'))['assets']})
    command=['ffmpeg','-v','error','-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
    filters=[];labels=['[0:a]'];resolved=[];bindings={str(request_path):sha(request_path),str(Path(__file__).resolve()):sha(Path(__file__).resolve())}
    for event in request.get('events',[]):
        if not request.get('enabled',True) or not event.get('enabled',True):continue
        asset=assets[event['asset_id']];path=(root/asset['path']).resolve()
        if not path.is_relative_to(root):raise ValueError('Asset path escapes library')
        if sha(path)!=asset['sha256']:raise ValueError('Asset SHA mismatch '+asset['id'])
        at=number(event['anchor_seconds'],'anchor_seconds')+number(event.get('offset_seconds',0),'offset_seconds')
        start=number(event.get('source_start_seconds',0),'source_start_seconds')
        length=number(event.get('trim_duration_seconds',asset.get('decoded_duration_seconds',asset['duration_seconds'])-start),'trim_duration_seconds')
        gain=number(event.get('gain_db',0),'gain_db');pan=number(event.get('pan',0),'pan')
        if at<0 or start<0 or length<=0 or start+length>asset['duration_seconds']+.05:raise ValueError('Invalid start/trim '+asset['id'])
        if at+length>duration+.0001:raise ValueError('Event exceeds output duration; explicitly trim it: '+asset['id'])
        if abs(pan)>1:raise ValueError('pan must be between -1 and 1')
        delay=round(at*48000);index=len(resolved)+1
        command+=['-i',str(path)]
        # Duplicate mono to stereo, then apply independent channel gain for a simple pan.
        left=min(1,1-pan);right=min(1,1+pan)
        filters.append(f'[{index}:a]atrim=start={start}:duration={length},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=mono,pan=stereo|c0={left}*c0|c1={right}*c0,volume={gain}dB,adelay={delay}S:all=1[e{index}]')
        labels.append(f'[e{index}]');bindings[str(path)]=asset['sha256']
        resolved.append({**event,'path':asset['path'],'actual_start_seconds':delay/48000,'source_start_seconds':start,'trim_duration_seconds':length,'gain_db':gain,'pan':pan})
    filters.append(''.join(labels)+f'amix=inputs={len(labels)}:duration=first:normalize=0,atrim=duration={duration},asetpts=PTS-STARTPTS[out]')
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():raise FileExistsError('Refusing to overwrite '+str(output))
    # Float WAV preserves any overload for explicit measurement instead of silently clipping.
    command+=['-filter_complex',';'.join(filters),'-map','[out]','-t',str(duration),'-c:a','pcm_f32le',str(output)]
    subprocess.run(command,check=True)
    decoded=subprocess.run(['ffmpeg','-v','error','-i',str(output),'-f','f32le','-ac','2','-ar','48000','pipe:1'],capture_output=True,check=True)
    if decoded.stderr:raise RuntimeError(decoded.stderr)
    signal=array('f');signal.frombytes(decoded.stdout)
    if sys.byteorder!='little':signal.byteswap()
    peak=max(abs(x) for x in signal)
    actual_duration=len(signal)/2/48000
    if abs(actual_duration-duration)>1/48000:raise RuntimeError('Output duration mismatch')
    receipt={'output':str(output),'sha256':sha(output),'duration_seconds':actual_duration,'sample_rate':48000,'channels':2,'codec':'pcm_f32le',
        'full_decode':True,'peak_dbfs':20*math.log10(max(peak,1e-10)),'overload':peak>1,'events':resolved,'bindings':bindings,
        'semantics':'anchor+offset is trimmed source start, not automatic audible peak alignment; no automatic normalization, limiter or BGM/voice mutation',
        'direct_audition':False}
    output.with_suffix('.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    if peak>1:raise RuntimeError('Overload detected; lower gain in request and render a new output')
    return receipt

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',required=True);parser.add_argument('--output',required=True);parser.add_argument('--root',default=str(ROOT));args=parser.parse_args()
    result=render(args.input,args.output,args.root);print(json.dumps({'events':len(result['events']),'duration':result['duration_seconds'],'full_decode':True,'peak_dbfs':result['peak_dbfs']}))
if __name__=='__main__':main()
