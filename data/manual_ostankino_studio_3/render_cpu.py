from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np, json, struct, io, math, time
O=Path(__file__).resolve().parent
R=O/'renders';R.mkdir(exist_ok=True)
root=O.parent.parent
p=O/'ostankino_studio_3.glb';data=p.read_bytes();l=struct.unpack_from('<I',data,12)[0];d=json.loads(data[20:20+l]);bin=data[28+l:]
W,H=1120,660
def acc(i):
 a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];t={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']];k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
 return np.frombuffer(bin,dtype=t,count=a['count']*k,offset=v['byteOffset']+a.get('byteOffset',0)).reshape(-1,k)
textures=[]
for t in d['textures']:
 im=d['images'][t['source']]; v=d['bufferViews'][im['bufferView']]; tex=Image.open(io.BytesIO(bin[v['byteOffset']:v['byteOffset']+v['byteLength']])).convert('RGB')
 textures.append(np.asarray(tex,dtype=np.float32)/255)
mats=d['materials']; objs=[]
for m in d['meshes']:
 for q in m['primitives']:
  at=q['attributes']; p=acc(at['POSITION']); n=acc(at['NORMAL']); uv=acc(at['TEXCOORD_0']) if 'TEXCOORD_0' in at else np.zeros((len(p),2),np.float32)
  idx=acc(q['indices']).reshape(-1,3);objs.append((p,n,uv,idx,q['material'],m['name']))
lights=np.array([n['translation'] for n in d['nodes'] if 'KHR_lights_punctual' in n.get('extensions',{})],dtype=np.float32)
mirids={i for i,m in enumerate(mats) if 'Mirror polished' in m['name']}
def basis(p,t):
 p=np.array(p,float); f=np.array(t,float)-p;f/=np.linalg.norm(f);right=np.cross(f,[0,1,0]);right/=np.linalg.norm(right);up=np.cross(right,f)
 return p,np.column_stack([right,up,f])
def clip_poly(poly,fn):
 out=[]
 for a,b in zip(poly,np.roll(poly,-1,axis=0)):
  va,vb=fn(a),fn(b);ina=va>=0;inb=vb>=0
  if ina:out.append(a)
  if ina!=inb:out.append(a+(b-a)*(va/(va-vb)))
 return np.array(out)
def raster(p,axes,fov,mirrorpass=False):
 f=H/(2*math.tan(math.radians(fov)/2));zbuf=np.full((H,W),np.inf,np.float32);base=np.zeros((H,W,3),np.float32);normal=np.zeros_like(base);world=np.zeros_like(base);material=np.full((H,W),-1,np.int16)
 for pv,nv,uv,idx,matid,name in objs:
  if mirrorpass and matid in mirids:continue
  cp=(pv-p)@axes
  if np.max(cp[:,2])<.055:continue
  if mirrorpass and min(pv[:,0])>3.335:continue
  allv=np.column_stack([cp,pv,nv,uv])
  # quick frustum reject for objects entirely in view depth;
  if np.min(cp[:,2])>.055:
   xs=f*cp[:,0]/cp[:,2]+W/2;ys=H/2-f*cp[:,1]/cp[:,2]
   if xs.max()<0 or xs.min()>=W or ys.max()<0 or ys.min()>=H:continue
  bm=mats[matid]['pbrMetallicRoughness'];col=np.array(bm['baseColorFactor'][:3],np.float32);texture=textures[bm['baseColorTexture']['index']] if 'baseColorTexture' in bm else None
  for tri in idx:
   v=allv[tri]
   if mirrorpass:
    if min(v[:,3])>3.335:continue
    if max(v[:,3])>3.335:
     v=clip_poly(v,lambda a:3.335-a[3])
     if len(v)<3:continue
   if min(v[:,2])<.055:
    v=clip_poly(v,lambda a:a[2]-.055)
    if len(v)<3:continue
   for k in range(1,len(v)-1):
    a=v[[0,k,k+1]];z=a[:,2];s=np.column_stack([W/2+f*a[:,0]/z,H/2-f*a[:,1]/z])
    x0=max(0,int(np.floor(s[:,0].min())));x1=min(W-1,int(np.ceil(s[:,0].max())))
    y0=max(0,int(np.floor(s[:,1].min())));y1=min(H-1,int(np.ceil(s[:,1].max())))
    if x1<x0 or y1<y0:continue
    ax,ay=s[0];bx,by=s[1];cx,cy=s[2];den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
    if abs(den)<1e-7:continue
    xx=np.arange(x0,x1+1,dtype=np.float32)[None,:]+.5;yy=np.arange(y0,y1+1,dtype=np.float32)[:,None]+.5
    w0=((by-cy)*(xx-cx)+(cx-bx)*(yy-cy))/den;w1=((cy-ay)*(xx-cx)+(ax-cx)*(yy-cy))/den;w2=1-w0-w1
    select=(w0>=-1e-5)&(w1>=-1e-5)&(w2>=-1e-5)
    inv=w0/z[0]+w1/z[1]+w2/z[2];depth=1/np.maximum(inv,1e-10)
    zb=zbuf[y0:y1+1,x0:x1+1];mask=select&(depth<zb)
    if not mask.any():continue
    ii,jj=np.where(mask);gi=ii+y0;gj=jj+x0;pd=depth[mask]
    weight=np.stack([w0[mask]/z[0],w1[mask]/z[1],w2[mask]/z[2]],axis=1)*pd[:,None]
    val=weight@a[:,3:]
    zbuf[gi,gj]=pd;normal[gi,gj]=val[:,3:6];world[gi,gj]=val[:,:3];material[gi,gj]=matid
    if texture is not None:
     th,tw=texture.shape[:2];tx=np.floor(np.mod(val[:,6],1)*tw).astype(int)%tw;ty=np.floor(np.mod(val[:,7],1)*th).astype(int)%th
     base[gi,gj]=texture[ty,tx]*col
    else:base[gi,gj]=np.power(np.clip(col,0,1),1/2.2)
 return base,normal,world,material,zbuf
def shade(buff,p):
 base,n,pos,matid,depth=buff;hit=matid>=0;n/=np.maximum(np.linalg.norm(n,axis=2,keepdims=True),1e-6)
 # orient normals toward camera for backfaces, including the ceiling cassette underside.
 view=p[None,None,:]-pos
 n*=np.where((n*view).sum(2,keepdims=True)<0,-1,1)
 view/=np.maximum(np.linalg.norm(view,axis=2,keepdims=True),1e-6)
 diffuse=np.full((H,W),.33,np.float32);spec=np.zeros((H,W),np.float32)
 rough=np.array([m['pbrMetallicRoughness'].get('roughnessFactor',.5) for m in mats])[np.maximum(matid,0)]
 metal=np.array([m['pbrMetallicRoughness'].get('metallicFactor',0) for m in mats])[np.maximum(matid,0)]
 # room lighting: each real luminaire contributes diffuse and highlight.
 for x in lights:
  delta=x-pos;dist=np.sum(delta*delta,axis=2);u=delta/np.sqrt(np.maximum(dist,1e-5))[...,None]
  dot=np.maximum((n*u).sum(2),0)
  irradiance=1.27/(dist+.85)
  diffuse+=irradiance*dot
  half=u+view;half/=np.maximum(np.linalg.norm(half,axis=2,keepdims=True),1e-6)
  hdot=np.maximum((half*n).sum(2),0)
  spec+=irradiance*(hdot**(4+42*(1-rough)**2))*(.08+.28*metal)
 # local ambient occlusion based on nearby projected depth discontinuities.
 ao=np.zeros((H,W),np.float32)
 for dy,dx in [(3,0),(-3,0),(0,3),(0,-3),(7,0),(-7,0),(0,7),(0,-7),(10,10),(-10,10),(10,-10),(-10,-10)]:
  z=np.roll(depth,(dy,dx),(0,1)); valid=hit&np.isfinite(z)
  dist=np.zeros_like(depth);np.subtract(depth,z,out=dist,where=valid)
  ao+=np.clip((dist-.055)/.36,0,1)*valid
 ao=1-ao*.023
 linear=np.power(np.clip(base,0,1),2.2)*(diffuse*ao)[...,None]+spec[...,None]*np.array([1.,.96,.9])
 for j,m in enumerate(mats):
  if 'emissiveFactor' in m:
   mask=matid==j;linear[mask]+=np.array(m['emissiveFactor'])*.78
 # compress overexposed highlights, retaining the wood's warm colour.
 color=np.clip(np.power(np.clip(linear,0,1.15),1/2.2),0,1)
 color[~hit]=[.12,.10,.09]
 return color
def render(shot):
 name,photo,p,t,fov=shot;p,axes=basis(p,t);print('Rendering',name,flush=True)
 buff=raster(p,axes,fov);c=shade(buff,p)
 mask=np.isin(buff[3],list(mirids));print('mirror pixels',mask.sum(),flush=True)
 if mask.any():
  rp=p.copy();rp[0]=2*3.335-rp[0];ra=axes.copy();ra[0,:]*=-1
  rb=raster(rp,ra,fov,True);rc=shade(rb,rp);c[mask]=rc[mask]*.88+np.array([.025,.024,.025])
 im=Image.fromarray(np.uint8(np.clip(c,0,1)*255));im.save(R/name)
 return im
shots=[
 ('01_screen.png','00_cover_ta-3-2-2.jpg',[.25,2.04,6.16],[.12,2.0,-5.95],62),
 ('02_diagonal.png','02_ta-3-3-1.jpg',[1.03,2.04,6.12],[-2.9,2.0,-5.65],62),
 ('03_control_room.png','03_ta-3-4-1.jpg',[1.90,2.0,-4.35],[-2.3,1.93,5.7],64)]
if __name__=='__main__':
 ims=[render(s) for s in shots]
 from PIL import ImageOps
 margin=24;gap=12;header=98;label=37
 out=Image.new('RGB',(W*2+2*margin+gap,header+3*(H+label)+margin),'#f7f6f3');draw=ImageDraw.Draw(out)
 def font(size,bold=False):
  return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf',size)
 draw.text((margin,15),'Студия звукозаписи №3 · Останкино',font=font(35,True),fill='#202020')
 draw.text((margin,63),'Исходная фотография',font=font(25),fill='#555')
 draw.text((margin+W+gap,63),'Рендер 3D-модели',font=font(25),fill='#555')
 labels=['01 — вид на экран','02 — диагональный ракурс','03 — вид на аппаратную']
 for i,(s,im) in enumerate(zip(shots,ims)):
  y=header+i*(H+label);draw.text((margin,y+5),labels[i],fill='#333',font=font(21,True))
  ph=Image.open(root/'examples/ostankino_studio_3_photos'/s[1]).convert('RGB')
  ph=ImageOps.fit(ph,(W,H),method=Image.Resampling.LANCZOS)
  out.paste(ph,(margin,y+label));out.paste(im,(margin+W+gap,y+label))
 out.save(O/'ostankino_studio_3_compare.png')
 print('Saved collage',out.size,flush=True)
