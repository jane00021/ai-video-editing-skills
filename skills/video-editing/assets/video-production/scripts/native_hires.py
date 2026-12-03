"""Instance raster backend: native logical geometry, higher pixel density.
No source edits and no choreography replacements. Pillow drawing/real fonts,
crop, affine, masks and composites use the same native coordinates at scale.
"""
import sys,math,types,inspect,ast,textwrap
import numpy as np
import cv2
from PIL import Image as I,ImageDraw as D,ImageFont as F,ImageOps as O,ImageFilter as L,ImageChops as C,ImageEnhance as E
S=1.0
def dim(v):return max(1,round(v*S))
def xy(v):
 if isinstance(v,(list,tuple)):return [xy(x) for x in v]
 return v*S
def raw(x):return x.p if isinstance(x,Surface) else x.f if isinstance(x,Font) else x
def wrap(im,size=None):
 if isinstance(im,Surface):
  if size is None and abs(im.s-S)<1e-6:return im
  return Surface(im.p.resize((dim((size or im.size)[0]),dim((size or im.size)[1])),I.Resampling.LANCZOS),size or im.size)
 size=size or im.size
 return Surface(im.resize((dim(size[0]),dim(size[1])),I.Resampling.LANCZOS),size)
class Surface:
 def __init__(self,p,size):self.p=p;self.size=tuple(map(round,size));self.s=p.width/self.size[0]
 @property
 def width(self):return self.size[0]
 @property
 def height(self):return self.size[1]
 @property
 def mode(self):return self.p.mode
 def _new(self,p,size=None):return Surface(p,size or self.size)
 def convert(self,*a,**k):return self._new(self.p.convert(*a,**k))
 def copy(self):return self._new(self.p.copy())
 def resize(self,size,resample=I.Resampling.BICUBIC,box=None,**kw):
  return self._new(self.p.resize((dim(size[0]),dim(size[1])),resample,box=tuple(xy(box)) if box else None,**kw),size)
 def thumbnail(self,size,resample=I.Resampling.BICUBIC,reducing_gap=2.0):
  factor=min(1,size[0]/self.width,size[1]/self.height)
  logical=(max(1,round(self.width*factor)),max(1,round(self.height*factor)))
  self.p=self.p.resize((dim(logical[0]),dim(logical[1])),resample,reducing_gap=reducing_gap)
  self.size=logical;self.s=self.p.width/logical[0]
 def crop(self,box):
  if box is None:return self.copy()
  return self._new(self.p.crop(tuple(round(x*self.s) for x in box)),(round(box[2]-box[0]),round(box[3]-box[1])))
 def alpha_composite(self,im,dest=(0,0),source=(0,0)):
  im=wrap(im);self.p.alpha_composite(im.p,tuple(round(x*self.s) for x in dest),tuple(round(x*self.s) for x in source))
 def paste(self,im,box=None,mask=None):
  if isinstance(im,Surface):im=im.p
  elif isinstance(im,I.Image):im=wrap(im).p
  self.p.paste(im,tuple(round(x*self.s) for x in box) if box else None,raw(mask))
 def getchannel(self,c):return self._new(self.p.getchannel(c))
 def putalpha(self,a):
  mask=raw(a)
  if isinstance(mask,I.Image) and mask.size!=self.p.size:mask=mask.resize(self.p.size,I.Resampling.LANCZOS)
  self.p.putalpha(mask)
 def point(self,*a,**k):return self._new(self.p.point(*a,**k))
 def filter(self,f):
  if self.p.size!=(dim(self.width),dim(self.height)):return wrap(self).filter(f)
  if isinstance(f,(L.MaxFilter,L.MinFilter)) and self.p.mode=='L':
   a=np.asarray(self.p);kernel=np.ones((f.size,f.size),np.uint8)
   result=cv2.dilate(a,kernel) if isinstance(f,L.MaxFilter) else cv2.erode(a,kernel)
   return self._new(I.fromarray(result))
  return self._new(self.p.filter(f))
 def getbbox(self,*a,**k):
  b=self.p.getbbox(*a,**k)
  return (math.floor(b[0]/self.s),math.floor(b[1]/self.s),math.ceil(b[2]/self.s),math.ceil(b[3]/self.s)) if b else None
 def getextrema(self):return self.p.getextrema()
 def rotate(self,angle,resample=I.Resampling.NEAREST,expand=False,center=None,translate=None,fillcolor=None):
  p=self.p.rotate(angle,resample,expand,xy(center) if center else None,xy(translate) if translate else None,fillcolor)
  return self._new(p,(round(p.width/self.s),round(p.height/self.s)))
 def transform(self,size,method,data=None,resample=I.Resampling.NEAREST,fill=1,fillcolor=None):
  data=list(data) if data is not None else None
  if method==I.Transform.AFFINE:data[2]*=self.s;data[5]*=self.s
  elif method==I.Transform.PERSPECTIVE:
   data[2]*=self.s;data[5]*=self.s;data[6]/=self.s;data[7]/=self.s
  elif method==I.Transform.QUAD:data=xy(data)
  return self._new(self.p.transform((dim(size[0]),dim(size[1])),method,data,resample,fill,fillcolor),size)
 def split(self):return tuple(self._new(p) for p in self.p.split())
 def save(self,*a,**k):return self.p.save(*a,**k)
 def tobytes(self,*a,**k):return self.p.tobytes(*a,**k)
 def getpixel(self,p):return self.p.getpixel(tuple(round(x*self.s) for x in p))
 def __enter__(self):return self
 def __exit__(self,*args):self.p.close()
 def __array__(self,dtype=None,copy=None):
  # Array-generated masks retain native pixel semantics; vector/text operations
  # stay high density. Native OpenCV distortions are recorded as such.
  return np.array(self.p.resize(self.size,I.Resampling.LANCZOS),dtype=dtype)
 @property
 def __array_interface__(self):
  self._array_cache=np.array(self.p.resize(self.size,I.Resampling.LANCZOS))
  return self._array_cache.__array_interface__
 def __getattr__(self,k):return getattr(self.p,k)
class Font:
 def __init__(self,f,size,path=None,index=0):self.f=f;self.size=size;self.path=path;self.index=index
 def getbbox(self,text,*a,**k):
  if 'stroke_width' in k:k['stroke_width']=round(k['stroke_width']*S)
  return tuple(x/S for x in self.f.getbbox(text,*a,**k))
 def getlength(self,*a,**k):return self.f.getlength(*a,**k)/S
 def getmetrics(self):return tuple(x/S for x in self.f.getmetrics())
 def __getattr__(self,k):return getattr(self.f,k)
class Fonts:
 def truetype(self,font,size=10,index=0,**k):return Font(F.truetype(font,dim(size),index=index,**k),size,font,index)
 def __getattr__(self,k):return getattr(F,k)
class Draw:
 def __init__(self,im,mode=None):self.d=D.Draw(raw(im),mode);self.s=im.s if isinstance(im,Surface) else 1
 def __getattr__(self,key):
  fun=getattr(self.d,key)
  if key in ['textbbox','multiline_textbbox']:
   def bbox(pos,*a,**k):
    if 'font' in k:k['font']=raw(k['font'])
    if 'stroke_width' in k:k['stroke_width']=round(k['stroke_width']*self.s)
    return tuple(x/self.s for x in fun(xy(pos),*a,**k))
   return bbox
  def draw(coords,*a,**k):
   if 'font' in k:
    f=k['font']
    if not isinstance(f,Font) and hasattr(f,'path'):f=Fonts().truetype(f.path,f.size,index=getattr(f,'index',0))
    k['font']=raw(f)
   for name in ['width','radius','stroke_width','spacing','font_size']:
    if name in k:k[name]=round(k[name]*self.s)
   return fun(xy(coords),*a,**k)
  return draw
class Draws:
 def Draw(self,*a,**k):return Draw(*a,**k)
 def __getattr__(self,k):return getattr(D,k)
class Images:
 Image=Surface
 def new(self,mode,size,color=0):return Surface(I.new(mode,(dim(size[0]),dim(size[1])),color),size)
 def open(self,*a,**k):
  im=I.open(*a,**k);return Surface(im,im.size)
 def fromarray(self,a,*args,**kw):
  if hasattr(a,'_hd_size'):return Surface(I.fromarray(np.asarray(a),*args,**kw),a._hd_size)
  im=I.fromarray(a,*args,**kw);return Surface(im,im.size)
 def frombytes(self,mode,size,*a,**k):return Surface(I.frombytes(mode,size,*a,**k),size)
 def blend(self,a,b,alpha):return wrap(a)._new(I.blend(raw(a),raw(b),alpha))
 def composite(self,a,b,mask):return wrap(a)._new(I.composite(raw(a),raw(b),raw(mask)))
 def alpha_composite(self,a,b):return wrap(a)._new(I.alpha_composite(raw(a),raw(b)))
 def merge(self,mode,bands):return wrap(I.merge(mode,[raw(x) for x in bands]),bands[0].size)
 def __getattr__(self,k):return getattr(I,k)
class Ops:
 def fit(self,im,size,method=I.Resampling.BICUBIC,bleed=0.0,centering=(.5,.5)):
  return Surface(O.fit(raw(im),(dim(size[0]),dim(size[1])),method,bleed,centering),size)
 def contain(self,im,size,method=I.Resampling.BICUBIC):
  p=O.contain(raw(im),(dim(size[0]),dim(size[1])),method);return Surface(p,(round(p.width/S),round(p.height/S)))
 def pad(self,im,size,method=I.Resampling.BICUBIC,color=None,centering=(.5,.5)):
  return Surface(O.pad(raw(im),(dim(size[0]),dim(size[1])),method,color,centering),size)
 def __getattr__(self,k):
  f=getattr(O,k)
  def op(im,*a,**kw):return wrap(im)._new(f(raw(im),*a,**kw))
  return op
class Filters:
 def GaussianBlur(self,radius=2):return L.GaussianBlur(radius*S)
 def BoxBlur(self,radius):return L.BoxBlur(radius*S)
 def MaxFilter(self,size=3):return L.MaxFilter(max(3,round((size-1)*S)//2*2+1))
 def MinFilter(self,size=3):return L.MinFilter(max(3,round((size-1)*S)//2*2+1))
 def __getattr__(self,k):return getattr(L,k)
class Chops:
 def __getattr__(self,k):
  f=getattr(C,k)
  def op(*a,**kw):
   p=f(*[raw(x) for x in a],**kw);return a[0]._new(p) if isinstance(p,I.Image) else p
  return op
class Enhances:
 def __getattr__(self,k):
  cls=getattr(E,k)
  def init(im):
   ob=cls(raw(im))
   return types.SimpleNamespace(enhance=lambda factor:wrap(im)._new(ob.enhance(factor)))
  return init
MAP={'Image':Images(),'ImageDraw':Draws(),'ImageFont':Fonts(),'ImageOps':Ops(),'ImageFilter':Filters(),'ImageChops':Chops(),'ImageEnhance':Enhances()}
ORIGINAL={'Image':I,'ImageDraw':D,'ImageFont':F,'ImageOps':O,'ImageFilter':L,'ImageChops':C,'ImageEnhance':E}
class HDArray(np.ndarray):pass
class GradientNumpy:
 def zeros(self,shape,*a,**k):
  ar=np.zeros((dim(shape[0]),dim(shape[1]),*shape[2:]),*a,**k).view(HDArray);ar._hd_size=(shape[1],shape[0]);return ar
 def arange(self,n,*a,**k):return np.arange(dim(n),*a,**k)/S
 def asarray(self,a,*args,**kw):return np.asarray(raw(a),*args,**kw)
 def __getattr__(self,k):return getattr(np,k)

def local_pil_imports(f,g):
 if 'PIL' not in f.__code__.co_names or getattr(f,'_hd_local_imports',False) or f.__code__.co_freevars:return
 try:tree=ast.parse(textwrap.dedent(inspect.getsource(f)))
 except (OSError,TypeError,IndentationError):return
 changed=False
 class Rewrite(ast.NodeTransformer):
  def visit_ImportFrom(self,n):
   nonlocal changed
   if n.module=='PIL':
    for alias in n.names:
     if alias.name not in MAP:return n
    for alias in n.names:g[alias.asname or alias.name]=MAP[alias.name]
    changed=True;return ast.copy_location(ast.Pass(),n)
   return n
 tree=Rewrite().visit(tree)
 if not changed:return
 for n in ast.walk(tree):
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):n.decorator_list=[]
 ast.fix_missing_locations(tree);space={};exec(compile(tree,f.__code__.co_filename,'exec'),g,space)
 replacement=space.get(f.__name__)
 if replacement and replacement.__code__.co_freevars==f.__code__.co_freevars:f.__code__=replacement.__code__;f._hd_local_imports=True
def install(scale,roots):
 global S
 S=scale;count=0
 queue=[];seen=set()
 for name,m in list(sys.modules.items()):
  path=str(getattr(m,'__file__','')).replace('\\','/')
  if not any(root.replace('\\','/') in path for root in roots):continue
  queue.append(vars(m))
 while queue:
  g=queue.pop()
  if id(g) in seen:continue
  seen.add(id(g))
  if str(g.get('__file__','')).replace('\\','/').endswith('/emphasis_text.py'):g['np']=GradientNumpy()
  for key,original in ORIGINAL.items():
   if g.get(key) is original:g[key]=MAP[key];count+=1
  for key,v in list(g.items()):
   if isinstance(v,I.Image):g[key]=wrap(v)
   elif isinstance(v,types.ModuleType):
    vp=str(getattr(v,'__file__','')).replace('\\','/')
    if any(root.replace('\\','/') in vp for root in roots):queue.append(vars(v))
   elif callable(v) and hasattr(v,'cache_clear'):
    v.cache_clear()
   f=getattr(v,'__wrapped__',v)
   if hasattr(f,'__globals__'):
    file=str(getattr(f,'__code__',None).co_filename).replace('\\','/')
    if any(root.replace('\\','/') in file for root in roots):local_pil_imports(f,f.__globals__);queue.append(f.__globals__)
 return count
def pixels(im,size=None):
 p=raw(im)
 return p.resize(size,I.Resampling.LANCZOS) if size else p
