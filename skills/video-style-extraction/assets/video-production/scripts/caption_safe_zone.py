"""Measure final text ink against the selected 9:16 production safe area."""
from pathlib import Path
import argparse,json,math

DEFAULT=None

def load(p):return json.loads(Path(p).read_text('utf8'))

def rect(normalized,w,h):
    return [math.ceil(normalized[0]*w),math.ceil(normalized[1]*h),
            math.floor(normalized[2]*w),math.floor(normalized[3]*h)]

def bounds(layer,base,threshold):
    if layer.get('alphaPath'):
        from PIL import Image
        path=Path(layer['alphaPath'])
        if not path.is_absolute():path=base/path
        with Image.open(path) as im:
            if im.mode not in ('RGBA','LA'):raise ValueError('alphaPath needs actual alpha: '+str(path))
            bb=im.getchannel('A').point(lambda x:255 if x>=threshold else 0).getbbox()
        if bb is None:return None
        dx,dy=layer.get('offset',[0,0])
        return [bb[0]+dx,bb[1]+dy,bb[2]+dx,bb[3]+dy]
    bb=layer.get('bbox')
    if bb is None and layer.get('visible') is False:return None
    if not isinstance(bb,list) or len(bb)!=4 or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in bb):
        raise ValueError('Missing or invalid measured bbox: '+str(layer.get('id')))
    if bb[0]>=bb[2] or bb[1]>=bb[3]:raise ValueError('Invalid ink extent: '+str(layer.get('id')))
    return bb

def outside(bb,limit):
    return bb[0]<limit[0] or bb[1]<limit[1] or bb[2]>limit[2] or bb[3]>limit[3]

def audit(data,profile,base=Path('.')):
    w,h=data['canvas'];n=data['frameCount']
    if w<=0 or h<=0 or abs(w/h-9/16)>1e-6:raise ValueError('This profile supports 9:16 only')
    if not isinstance(n,int) or n<1:raise ValueError('frameCount must be positive integer')
    safe=rect(profile['safeRect'],w,h);band=rect(profile['speechBand'],w,h)
    pad=math.ceil(profile['inkPaddingNormalizedToWidth']*w)
    limit=[safe[0]+pad,safe[1]+pad,safe[2]-pad,safe[3]-pad]
    speech=[max(limit[0],band[0]+pad),max(limit[1],band[1]+pad),min(limit[2],band[2]-pad),min(limit[3],band[3]-pad)]
    issues=[];warnings=[];seen=set();layer_count=0;measurements=[]
    for fr in data['frames']:
        f=fr['frame']
        if not isinstance(f,int) or isinstance(f,bool) or not 0<=f<n or f in seen:raise ValueError('Invalid/duplicate frame: '+str(f))
        seen.add(f);ids=set()
        for layer in fr['layers']:
            ident=layer['id']
            if ident in ids:raise ValueError('Duplicate layer in frame: '+ident)
            ids.add(ident);bb=bounds(layer,base,profile['visibleAlphaThreshold']);layer_count+=1
            if layer.get('sourceClipped') is not False:
                issues.append({'frame':f,'id':ident,'type':'source-clipping-or-unknown'})
            if not layer.get('measurement'):
                issues.append({'frame':f,'id':ident,'type':'missing-measurement-provenance'})
            if bb is None:continue
            area=speech if layer.get('role')=='speech' and profile.get('speechBandMode','hard')=='hard' else limit
            if outside(bb,area):issues.append({'frame':f,'id':ident,'type':'outside-safe-area','bbox':bb,'allowed':area,'phase':layer.get('phase')})
            if layer.get('role')=='speech' and profile.get('speechBandMode')!='hard' and outside(bb,speech):
                warnings.append({'frame':f,'id':ident,'type':'outside-suggested-speech-band-not-safety-failure','bbox':bb})
            for obstacle in profile.get('uiObstacles',[]):
                ob=rect(obstacle['rect'],w,h)
                overlap=bb[0]<ob[2] and bb[2]>ob[0] and bb[1]<ob[3] and bb[3]>ob[1]
                if overlap:
                    row={'frame':f,'id':ident,'type':'verified-ui-overlap' if obstacle.get('verified') else 'unmeasured-ui-reference-overlap','obstacle':obstacle['id'],'bbox':bb}
                    (issues if obstacle.get('verified') else warnings).append(row)
            if layer.get('preCanvasBBox') and outside(layer['preCanvasBBox'],[0,0,w,h]):
                issues.append({'frame':f,'id':ident,'type':'ink-clipped-by-output-canvas'})
            if fr.get('saveMeasurements'):measurements.append({'frame':f,'id':ident,'bbox':bb})
    coverage=len(seen)==n
    all_text=data.get('scope')=='whole-film-all-text' and data.get('textLayerInventoryComplete') is True
    if layer_count==0 and not (data.get('intentionallyTextFree') is True and data.get('textFreeReason')):
        issues.append({'type':'empty-text-inventory','message':'A declaration of complete coverage with no measured text is not evidence; intentionally text-free output needs explicit scope/reason.'})
    if not coverage:issues.append({'type':'incomplete-frame-coverage','measuredFrames':len(seen),'expectedFrames':n})
    if not all_text:issues.append({'type':'incomplete-text-layer-inventory','scope':data.get('scope')})
    return {'profile':profile['id'],'profileStatus':profile['status'],'canvas':[w,h],
            'hardSafeRect':safe,'measuredInkLimit':limit,'speechInkLimit':speech,
            'frameCoverageComplete':coverage,'allTextInventoryDeclaredComplete':all_text,
            'measuredFrames':len(seen),'measuredLayers':layer_count,'issues':issues,'warnings':warnings,
            'wholeFilmNumericPass':coverage and all_text and not issues,'measurements':measurements,
            'platformUiMeasured':profile.get('uiEvidence',{}).get('measured') is True,'platformSafetyPass':(coverage and all_text and not issues) if profile.get('uiEvidence',{}).get('measured') is True else None,'limits':'Checks declared measured layers and frame coverage only; does not discover missing text, audit source inventory honesty, reading order or actual Douyin UI.'}

def overlay(profile,w,h,path):
    from PIL import Image,ImageDraw
    safe=rect(profile['safeRect'],w,h);band=rect(profile['speechBand'],w,h)
    im=Image.new('RGBA',(w,h),(0,0,0,0));d=ImageDraw.Draw(im)
    color=(229,73,60,75)
    d.rectangle((0,0,w,safe[1]-1),fill=color);d.rectangle((0,safe[3],w,h),fill=color)
    d.rectangle((0,safe[1],safe[0]-1,safe[3]),fill=color);d.rectangle((safe[2],safe[1],w,safe[3]),fill=color)
    d.rectangle((safe[0],safe[1],safe[2]-1,safe[3]-1),outline=(38,151,108,255),width=max(2,round(w/360)))
    d.rectangle((band[0],band[1],band[2]-1,band[3]-1),fill=(83,189,223,12),outline=(23,118,167,255),width=max(2,round(w/360)))
    for ob in profile.get('uiObstacles',[]):
        b=rect(ob['rect'],w,h)
        d.rectangle((b[0],b[1],b[2]-1,b[3]-1),fill=(238,174,51,60),outline=(197,126,21,255),width=max(2,round(w/360)))
    Path(path).parent.mkdir(parents=True,exist_ok=True);im.save(path)

def main():
    p=argparse.ArgumentParser();p.add_argument('--profile',type=Path,default=DEFAULT,required=True)
    sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('audit');a.add_argument('--input',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
    o=sub.add_parser('overlay');o.add_argument('--width',type=int,required=True);o.add_argument('--height',type=int,required=True);o.add_argument('--output',type=Path,required=True)
    args=p.parse_args();profile=load(args.profile)
    if args.cmd=='overlay':
        if args.width<=0 or args.height<=0 or abs(args.width/args.height-9/16)>1e-6:raise ValueError('9:16 canvas required')
        overlay(profile,args.width,args.height,args.output);return 0
    result=audit(load(args.input),profile,args.input.parent);args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'wholeFilmNumericPass':result['wholeFilmNumericPass'],'issues':len(result['issues']),'frames':result['measuredFrames']},ensure_ascii=False))
    return 0 if result['wholeFilmNumericPass'] else 2

if __name__=='__main__':raise SystemExit(main())
