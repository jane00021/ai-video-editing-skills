"""Select only a role's allowed theme colors against its actual background/ink area."""
from pathlib import Path
import argparse,json,hashlib
import numpy as np
from PIL import Image
def luminance(rgb):
 x=np.asarray(rgb,dtype=np.float64)/255;x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
 return x[...,0]*.2126+x[...,1]*.7152+x[...,2]*.0722
def color_rgb(h):
 if not isinstance(h,str) or len(h)!=7 or not h.startswith('#'):raise ValueError('Concrete #RRGGBB role color required')
 return np.array([int(h[i:i+2],16) for i in [1,3,5]])
def choose(profile,role,background,mask,offset=(0,0),variant='normal'):
 cfg=profile['roles'][role];policy=cfg.get('surfaceColors',{});colors=policy.get('emphasisCandidates' if variant=='emphasis' else 'normalCandidates') or [cfg.get('fill')]
 colors=list(dict.fromkeys(colors));bg=np.asarray(background.convert('RGB'));ma=np.asarray(mask.convert('L'));x,y=map(int,offset)
 if x<0 or y<0 or x+mask.width>background.width or y+mask.height>background.height:raise ValueError('Mask must fit actual background; use final-canvas alpha for clipped entry')
 chosen=ma>=192
 if not chosen.any():raise ValueError('No readable ink body in this frame; evaluate settled/motion-readable phases')
 values=luminance(bg[y:y+mask.height,x:x+mask.width][chosen]);threshold=float(policy.get('minimumContrast',4.5));results=[]
 for color in colors:
  l=float(luminance(color_rgb(color)));ratios=(np.maximum(values,l)+.05)/(np.minimum(values,l)+.05)
  results.append({'color':color,'contrastP10':float(np.percentile(ratios,10)),'contrastMinimum':float(ratios.min()),'contrastMedian':float(np.median(ratios))})
 eligible=[r for r in results if r['contrastP10']>=threshold];best=eligible[0] if eligible else max(results,key=lambda r:r['contrastP10'])
 return {'role':role,'variant':variant,'color':best['color'],'contrastP10':best['contrastP10'],'minimumRequired':threshold,'pass':bool(eligible),'candidates':results,'sampledInkPixels':int(chosen.sum()),'scope':'Actual background under ink body, not a flat swatch or screenshot with text already baked in; internal readability check, not proof of aesthetic/platform approval. Pick once across the task, never flicker colors per frame.'}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--profile',type=Path,required=True);ap.add_argument('--role',required=True);ap.add_argument('--background',type=Path,required=True);ap.add_argument('--mask',type=Path,required=True);ap.add_argument('--x',type=int,default=0);ap.add_argument('--y',type=int,default=0);ap.add_argument('--variant',choices=['normal','emphasis'],default='normal');ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
 im=Image.open(a.mask);mask=im.getchannel('A') if im.mode in ['RGBA','LA'] else im.convert('L');d=choose(json.loads(a.profile.read_text('utf-8-sig')),a.role,Image.open(a.background),mask,(a.x,a.y),a.variant);d['bindings']={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in [a.profile,a.background,a.mask]};a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:d[k] for k in ['role','color','contrastP10','pass']}));return 0 if d['pass'] else 2
if __name__=='__main__':raise SystemExit(main())
