"""Compare a derived export with the clean, same-edit master on the presentation clock."""
import argparse
import hashlib
import json
import subprocess
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

import numpy as np


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def geometry(path):
    args = ['ffprobe','-v','error','-select_streams','v:0','-show_streams','-show_packets',
            '-show_entries','stream=width,height,time_base,sample_aspect_ratio:packet=pts,duration','-of','json',str(path)]
    data = json.loads(subprocess.check_output(args))
    stream = data['streams'][0]
    unit = Fraction(stream['time_base'])
    packets = sorted((int(row['pts']), int(row.get('duration',0))) for row in data['packets'])
    if not packets:
        raise ValueError('Empty video track')
    ratio = stream.get('sample_aspect_ratio','1:1')
    sar = Fraction(ratio.replace(':','/')) if ratio not in ('N/A','0:1') else 1
    return (Fraction(stream['width'],stream['height'])*sar,
            [float(p*unit) for p,_ in packets],float(sum(packets[-1])*unit))


@contextmanager
def decoder(path, roi):
    x,y,w,h = roi
    vf = f'crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale=96:96:flags=area,format=gray'
    cmd = ['ffmpeg','-v','error','-xerror','-threads','1','-i',str(path),'-map','0:v:0',
           '-filter_threads','1','-vf',vf,'-fps_mode','passthrough','-threads','1','-f','rawvideo','-']
    proc = subprocess.Popen(cmd,stdout=subprocess.PIPE)
    try:
        yield proc.stdout
        if proc.stdout.read(1) or proc.wait():
            raise ValueError('Decoded stream length or decoder exit mismatch')
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait()


def frame(pipe):
    data = pipe.read(96*96)
    if len(data) != 96*96:
        raise ValueError('Video ended before its presentation clock')
    return np.frombuffer(data,np.uint8).astype(np.float32).reshape(96,96)


def tiles(img):
    return img.reshape(6,16,6,16).mean(axis=(1,3))


def compare(reference, output, roi=(0,0,1,1)):
    if Path(reference).samefile(output) or digest(reference)==digest(output):
        raise ValueError('Choose independent master and derived export; use exact identity for a straight copy')
    x,y,w,h = roi
    if not (0<=x<1 and 0<=y<1 and w>0 and h>0 and x+w<=1 and y+h<=1):
        raise ValueError('ROI is normalized x,y,width,height inside image')
    asp,times,end = geometry(reference)
    asp2,current,end2 = geometry(output)
    failures = []
    if abs(float(asp/asp2)-1)>.005 or len(times)!=len(current) or max(abs(a-b) for a,b in zip(times,current))>.001 or abs(end-end2)>.002:
        failures.append({'reason':'Frame count, display aspect or presentation clock changed'})
    worst = None
    if not failures:
        with decoder(reference,roi) as first, decoder(output,roi) as second:
            previous = None
            streak = 0
            for n,t in enumerate(times):
                src,dst = frame(first),frame(second)
                # Remove global level offsets from range conversion. Keep local differences.
                delta = dst-src
                residual = tiles(np.abs(delta-np.median(delta)))
                peak = float(residual.max())
                if worst is None or peak>worst['tileError']:
                    worst = {'frame':n,'seconds':round(t,4),'tileError':round(peak,2)}
                freeze = False
                if previous is not None:
                    motion = tiles(np.abs(src-previous[0]))
                    delivered = tiles(np.abs(dst-previous[1]))
                    freeze = bool(np.any((motion>2.0)&(delivered<.40*motion)&(residual>4)))
                suspect = freeze or peak>15
                streak = streak+1 if suspect else 0
                if streak==3 or (peak>40 and streak==1):
                    if len(failures)<50:
                        failures.append({'frame':n,'seconds':round(t,4),'tileError':round(peak,2),
                                         'reason':'Compare movement, cut and local ghost image at this time'})
                previous = src,dst
    return {'schema':1,'referenceSha256':digest(reference),'outputSha256':digest(output),'roi':list(roi),
            'frames':len(current),'worst':worst,'issues':failures,'pass':not failures}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--reference',required=True,type=Path)
    ap.add_argument('--output',required=True,type=Path)
    ap.add_argument('--report',required=True,type=Path)
    ap.add_argument('--roi',nargs=4,type=float,default=(0,0,1,1))
    a=ap.parse_args()
    if a.report.resolve() in (a.reference.resolve(),a.output.resolve()):
        ap.error('Report must be separate from media')
    report=compare(a.reference,a.output,a.roi)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps({'pass':report['pass'],'frames':report['frames'],'first':report['issues'][:1]}))
    return 0 if report['pass'] else 2


if __name__=='__main__':
    raise SystemExit(main())
