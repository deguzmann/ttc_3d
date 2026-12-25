from pathlib import Path
import math as M, struct, json, random, io
import numpy as np
from PIL import Image,ImageDraw
OUT=Path(__file__).resolve().parent
rng=np.random.default_rng(287)
R=random.Random(287)
W,L,H=7.9,13.0,6.0
blob=bytearray(); views=[]; accs=[]; meshes=[]; nodes=[]; mats=[]; images=[]; textures=[]; groups={}; cameras=[]; lights=[]
def append_bytes(raw,target=None):
    while len(blob)%4:blob.append(0)
    o=len(blob);blob.extend(raw);d={'buffer':0,'byteOffset':o,'byteLength':len(raw)}
    if target:d['target']=target
    views.append(d);return len(views)-1
def accessor(ar,typ,ctype,target):
    ar=np.ascontiguousarray(ar); i=append_bytes(ar.tobytes(),target); d={'bufferView':i,'componentType':ctype,'count':len(ar),'type':typ}
    if typ=='VEC3' and target==34962:d.update(min=ar.min(0).tolist(),max=ar.max(0).tolist())
    accs.append(d);return len(accs)-1
def tex(name,arr):
    im=Image.fromarray(np.clip(arr,0,255).astype('uint8'),'RGB'); b=io.BytesIO();im.save(b,format='JPEG',quality=92)
    images.append({'name':name,'bufferView':append_bytes(b.getvalue()),'mimeType':'image/jpeg'})
    textures.append({'name':name,'sampler':0,'source':len(images)-1});return len(textures)-1
def noise(w,h,nx,ny):
    ar=rng.uniform(0,255,(ny,nx)).astype('uint8'); im=Image.fromarray(ar).resize((w,h),Image.Resampling.BICUBIC)
    return np.array(im,dtype=float)/255-.5
# Wood grain textures from procedural elongated grain, with natural variation and finish.
woodtex=[]
for i in range(9):
    w,h=512,1024
    y,x=np.indices((h,w)); warp=noise(w,h,11,8)*4.6
    stripes=np.sin((x+warp+2*np.sin(y/170+x/84))*0.27)+.42*np.sin((x+warp)*.91)
    n=noise(w,h,65,5)*47+noise(w,h,20,12)*19+noise(w,h,200,20)*17+stripes*5+noise(w,h,9,3)*31
    base=np.array([143,100,57])+np.array([R.uniform(-14,16),R.uniform(-10,14),R.uniform(-6,9)])
    rgb=base[None,None,:]+n[:,:,None]*np.array([1.15,1,.76])[None,None,:]
    woodtex.append(tex('Vertical walnut oak veneer '+str(i),rgb))
w=h=1024
n=noise(w,h,130,130)*10+noise(w,h,16,16)*5+rng.normal(0,5,(h,w))
carpet_tex=tex('Burgundy carpet microtexture',np.array([143,67,80])+n[:,:,None]*np.array([1,.8,.85]))
# perforated light acoustic metal/fiberboard, elongated square slots.
im=Image.new('RGB',(512,512),(215,211,207));d=ImageDraw.Draw(im)
for yy in range(35,500,45):
    for xx in range(38,500,45):
        d.rounded_rectangle((xx-4,yy-12,xx+4,yy+12),radius=2,fill=(115,110,109))
ceiltex=tex('Perforated ceiling acoustic board',np.asarray(im))
def mat(name,color,metal=0,rough=.5,texture=None,emissive=None,alpha=None):
    pb={'baseColorFactor':[*color,alpha if alpha is not None else 1.0],'metallicFactor':metal,'roughnessFactor':rough}
    if texture is not None:pb['baseColorTexture']={'index':texture}
    d={'name':name,'pbrMetallicRoughness':pb}
    if emissive:d['emissiveFactor']=emissive
    if alpha is not None:d['alphaMode']='BLEND';d['doubleSided']=True
    mats.append(d);return len(mats)-1
woods=[mat('Walnut veneer – '+str(i),(1,1,1),0,.36,t) for i,t in enumerate(woodtex)]
wood_dark=mat('Dark veneered edge',(.22,.115,.05),0,.45,woodtex[2])
substrate=mat('Wall backing – shadow gap',(.045,.032,.025),0,.83)
carpet=mat('Wine red carpet',(1,1,1),0,.97,carpet_tex)
ceiling=mat('Ivory perforated acoustic tile',(1,1,1),0,.72,ceiltex)
ceil_edge=mat('Ivory acoustic slopes',(.71,.67,.63),0,.68)
ceil_base=mat('Dark ceiling perimeter',(.075,.061,.05),0,.8)
light_mat=mat('Lit ceiling downlight',(1,1,1),0,.23,emissive=[1,1,1])
black=mat('Charcoal black equipment',(.024,.027,.029),0,.53)
black_rubber=mat('Speaker rubber surround',(.034,.035,.037),0,.79)
speaker=mat('Graphite PA cabinet',(.06,.072,.084),0,.48)
grille=mat('Speaker grille charcoal',(.013,.015,.017),.3,.88)
metal=mat('Brushed silver metal',(.55,.58,.60),.85,.24)
grey=mat('Grey upholstered cube',(.18,.22,.24),0,.84)
reds=mat('Red upholstered seat',(.58,.025,.037),0,.55)
redtop=mat('Red fabric highlights',(.66,.045,.051),0,.7)
mirror=mat('Mirror polished silver',(.94,.94,.96),1,.015)
screen=mat('Projection screen – white',(.91,.95,.99),0,.8,emissive=[.16,.18,.20])
glass=mat('Control room glass',(.20,.43,.51),.12,.13,alpha=.5)
glass_dark=mat('High window dark glass',(.035,.075,.09),.22,.19)
white=mat('White electrical fittings',(.81,.79,.72),0,.48)
panelblack=mat('Black acoustic baffle',(.018,.025,.03),0,.92)
control=mat('Control room cool interior',(.62,.73,.74),0,.7,emissive=[.05,.07,.08])
cablemat=mat('Black signal cable',(.015,.014,.014),0,.75)
# local XYZ is Z-up; glTF converts to X,Y-up,-Z.
def cv(a):return np.stack((a[:,0],a[:,2],-a[:,1]),axis=-1)
def group(name):
    if name not in groups:
        groups[name]=len(nodes);nodes.append({'name':name,'children':[]})
    return groups[name]
def mesh(name,verts,faces,mid,grp,uv=None,smooth=False):
    v=np.array(verts,float); f=np.array(faces,int)
    uv=np.array(uv,float) if uv is not None else None
    if not smooth:
        if uv is not None: uv=uv[f].reshape(-1,2)
        v=v[f].reshape(-1,3);f=np.arange(len(v)).reshape(-1,3)
    normals=np.zeros_like(v); ns=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    for k in range(3):np.add.at(normals,f[:,k],ns)
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-10)
    pa=accessor(cv(v).astype('<f4'),'VEC3',5126,34962);na=accessor(cv(normals).astype('<f4'),'VEC3',5126,34962)
    ia=accessor(f.flatten().astype('<u4'),'SCALAR',5125,34963)
    attr={'POSITION':pa,'NORMAL':na}
    if uv is not None:attr['TEXCOORD_0']=accessor(uv.astype('<f4'),'VEC2',5126,34962)
    meshes.append({'name':name,'primitives':[{'attributes':attr,'indices':ia,'material':mid}]})
    g=group(grp);idx=len(nodes);nodes.append({'name':name,'mesh':len(meshes)-1});nodes[g]['children'].append(idx)
def transform(v,center,angle):
    c,s=M.cos(angle),M.sin(angle);a=np.array(v,float);a[:,:2]=a[:,:2]@np.array([[c,s],[-s,c]])
    return a+np.array(center)
def box(name,center,dims,mid,grp,angle=0,uvscale=(1,1),bevel=0):
    ax,ay,az=np.array(dims)/2
    # six individually UV mapped quads, and optional cross-section chamfer.
    v0=[(-ax,-ay,-az),(ax,-ay,-az),(ax,ay,-az),(-ax,ay,-az),(-ax,-ay,az),(ax,-ay,az),(ax,ay,az),(-ax,ay,az)]
    quads=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    v=[];uv=[];f=[]
    for q in quads:
        k=len(v);v.extend(v0[i] for i in q);u,t=uvscale;uv.extend([(0,t),(u,t),(u,0),(0,0)]);f.extend([(k,k+1,k+2),(k,k+2,k+3)])
    mesh(name,transform(v,center,angle),f,mid,grp,uv)
def rounded_box(name,center,dims,mid,grp,angle=0,r=.04):
    # Rounded rectangle cross-section, bevel in height.
    a,b,h=np.array(dims)/2;r=min(r,a*.55,b*.55,h*.6)
    v=[];f=[];ns=24
    for z,off in [(-h,r*.45),(-h+r*.57,0),(h-r*.57,0),(h,r*.45)]:
        for sx,sy,start in [(1,1,0),(-1,1,M.pi/2),(-1,-1,M.pi),(1,-1,3*M.pi/2)]:
            rr=r-off
            for q in np.linspace(start,start+M.pi/2,6):
                v.append((sx*(a-r)+rr*M.cos(q),sy*(b-r)+rr*M.sin(q),z))
    for j in range(3):
        for i in range(ns):
            t=j*ns+i;k=j*ns+(i+1)%ns;f.extend([(t,k,k+ns),(t,k+ns,t+ns)])
    f.extend([(0,i+1,i) for i in range(1,ns-1)])
    f.extend([(3*ns,3*ns+i,3*ns+i+1) for i in range(1,ns-1)])
    mesh(name,transform(v,center,angle),f,mid,grp,smooth=True)
def cylinder(name,a,b,r1,r2,mid,grp,n=20):
    a,b=np.array(a,float),np.array(b,float);t=b-a; ln=np.linalg.norm(t)
    if ln<1e-8:return
    t/=ln;q=np.array([0,0,1.]) if abs(t[2])<.9 else np.array([1.,0,0]);u=np.cross(t,q);u/=np.linalg.norm(u);w=np.cross(t,u)
    v=[p+(u*M.cos(2*M.pi*i/n)+w*M.sin(2*M.pi*i/n))*r for p,r in ((a,r1),(b,r2)) for i in range(n)]
    f=[]
    for i in range(n):
        k=(i+1)%n;f.extend([(i,k,k+n),(i,k+n,i+n)])
    v.extend([a,b])
    for i in range(n):
        k=(i+1)%n;f.extend([(2*n,k,i),(2*n+1,i+n,k+n)])
    mesh(name,v,f,mid,grp,smooth=True)
def ellipsoid(name,center,radii,mid,grp,n=32,steps=16):
    v=[];f=[]
    for j in range(steps+1):
        t=M.pi*j/steps
        for i in range(n):
            a=2*M.pi*i/n;v.append(np.array(center)+np.array(radii)*[M.sin(t)*M.cos(a),M.sin(t)*M.sin(a),-M.cos(t)])
    for j in range(steps):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.extend([(a,b,b+n),(a,b+n,a+n)])
    mesh(name,v,f,mid,grp,smooth=True)
def line(name,pts,r,mid,grp):
    for a,b in zip(pts,pts[1:]):cylinder(name,a,b,r,r,mid,grp,n=10)
# Room shell dimensions measured at nominal inside wall faces.
box('Burgundy carpet room floor',(0,0,-.075),(W,L,.15),carpet,'Floor',uvscale=(8,13))
box('Ceiling backing slab',(0,0,6.055),(W+.32,L+.32,.15),ceil_base,'Ceiling')
# Wall coordinate mapping – u follows length; offset follows inward normal.
wall_defs={
    'Left wood wall':(-W/2,0,M.pi/2,L), 'Right wood wall':(W/2,0,-M.pi/2,L),
    'Screen end wall':(0,L/2,0,W), 'Control room end wall':(0,-L/2,M.pi,W)}
def wbox(wall,name,u,z,width,height,depth,offset,mid):
    x,y,a,length=wall_defs[wall];cx=x+u*M.cos(a)+offset*M.sin(a);cy=y+u*M.sin(a)-offset*M.cos(a)
    box(name,(cx,cy,z),(width,depth,height),mid,wall,a)
def woodpanel(wall,u,z,width,height,depth,offset=0,variant=None):
    wbox(wall,'Veneered acoustic panel',u,z,width,height,depth,offset+depth/2,R.choice(woods) if variant is None else woods[variant%len(woods)])
def partition(total,lo=.7,hi=1.3):
    p=-total/2;out=[]
    while p<total/2-.01:
        q=min(p+R.uniform(lo,hi),total/2)
        if total/2-q<lo*.55:q=total/2
        out.append((p,q));p=q
    return out
for wall,(_,_,a,length) in wall_defs.items():
    wbox(wall,'Dark structural wall',0,3.0,length+.12,6,.13,-.085,substrate)
    wbox(wall,'Dark continuous skirting',0,.06,length,.12,.11,.055,substrate)
    wbox(wall,'Ceiling shadow soffit',0,5.83,length,.31,.22,.12,ceil_base)
    if 'wood wall' in wall:
        # Tall lower vertical panels, alternating veneer and projection depth.
        for j,(p,q) in enumerate(partition(length,.72,1.17)):
            h=R.uniform(2.55,2.83);woodpanel(wall,(p+q)/2,.13+h/2,q-p-.021,h,R.uniform(.08,.16),variant=j)
        # staggered modules in the upper acoustic field
        for j,(p,q) in enumerate(partition(length,.67,1.28)):
            b=R.uniform(2.58,3.08); cut=R.uniform(4.05,4.85);top=5.72
            woodpanel(wall,(p+q)/2,(b+cut)/2,q-p-.019,cut-b,R.uniform(.09,.29),variant=j+3)
            woodpanel(wall,(p+q)/2,(cut+top)/2,q-p-.014,top-cut,R.uniform(.07,.22),variant=j+1)
        for j in range(7):
            u=R.uniform(-length/2+.55,length/2-.55);h=R.uniform(.82,1.75);z=R.uniform(3.25,4.8)
            woodpanel(wall,u,z,R.uniform(.49,.87),h,R.uniform(.12,.24),.20,j+4)
    else:
        # end wall field above doors and studio window.
        for i,(p,q) in enumerate(partition(length,.55,1.14)):
            b=2.36 if wall=='Screen end wall' else 2.68
            cut=R.uniform(3.65,4.45);top=5.72
            woodpanel(wall,(p+q)/2,(b+cut)/2,q-p-.018,cut-b,R.uniform(.10,.30),variant=i)
            woodpanel(wall,(p+q)/2,(cut+top)/2,q-p-.019,top-cut,R.uniform(.06,.24),variant=i+4)
        for i in range(4):
            u=R.uniform(-length/2+.5,length/2-.5);z=R.uniform(3.2,4.65);woodpanel(wall,u,z,R.uniform(.55,.98),R.uniform(.76,1.12),.18,.22,i)
        if wall=='Screen end wall':
            for lo,hi in [(-3.95,-3.47),(-1.88,3.95)]:
                for p in np.arange(lo,hi,.77):
                    q=min(p+.77,hi);woodpanel(wall,(p+q)/2,1.20,q-p-.02,2.28,.105)
        else:
            for lo,hi in [(-3.95,-3.10),(-1.83,-.85),(1.55,3.95)]:
                for p in np.arange(lo,hi,.78):
                    q=min(p+.78,hi);woodpanel(wall,(p+q)/2,1.29,q-p-.018,2.46,.11)
# Door frames and wooden leaves.
def door(wall,u,width=1.45,double=False):
    wbox(wall,'Dark door recess',u,1.14,width+.10,2.27,.055,.05,substrate)
    if double:
        for sign in [-1,1]:wbox(wall,'Wooden door leaf',u+sign*width/4,1.12,width/2-.015,2.215,.07,.095,woods[4])
    else:wbox(wall,'Wooden door leaf',u,1.12,width-.024,2.215,.07,.095,woods[4])
    for off in [-width/2,width/2]:wbox(wall,'Door jamb',u+off,1.15,.063,2.30,.095,.16,woods[2])
    wbox(wall,'Door lintel',u,2.28,width+.07,.065,.095,.16,woods[2])
    for h in ([-.08,.08] if double else [.36]):wbox(wall,'Metal door handle',u+h,1.05,.035,.19,.045,.193,metal)
door('Screen end wall',-2.72,1.42,True)
door('Control room end wall',-2.47,1.16)
# Screen and black gridded acoustic wall under it.
G='Projection screen and stage'
box('Screen black frame',(.56,6.15,3.31),(3.76,.13,2.15),black,G)
box('White projection surface',(.56,6.074,3.31),(3.58,.028,1.98),screen,G)
box('Black acoustic grid backing',(.56,6.00,1.08),(3.78,.24,1.94),substrate,G)
for i in range(11):
    for j in range(5):
        x=.56-1.86+.186+i*.337;z=.17+.188+j*.374
        box('Dark acoustic square',(x,5.86,z),(.305,.06,.337),R.choice([black,wood_dark,substrate]),G)
for i in range(12):
    x=.56-1.85+i*(3.70/11);box('Vertical grid rail',(x,5.80,1.08),(.025,.055,1.92),black,G)
for j in range(6):
    z=.13+j*.38;box('Horizontal grid rail',(.56,5.80,z),(3.73,.055,.025),black,G)
# Rear studio observation window, glass and frame; small illuminated view through window.
G='Control room observation window'
x=.15; y=-6.34;z=1.77
box('Window recess',(x,y-.065,z),(2.64,.10,1.64),black,G)
box('Visible cooled control room backdrop',(x,y-.115,z),(2.39,.04,1.42),control,G)
box('Control room glass',(x,y+.013,z),(2.39,.018,1.42),glass,G)
for dx in [-1.28,1.28]:box('Oak window jamb',(x+dx,y+.015,z),(.10,.16,1.64),woods[2],G)
for dz in [-.80,.80]:box('Oak window top and sill',(x,y+.06,z+dz),(2.66,.22,.10),woods[2],G)
box('Window metal edging',(x,y+.024,z-.73),(2.43,.035,.033),metal,G)
# High strip window on rear wall.
for i in range(3):
    xp=-1.6+i*1.37
    box('High dark observation window',(xp,-6.11,5.30),(1.34,.095,.53),glass_dark,G)
    for dx in [-.68,.68]:box('Silver high window mullion',(xp+dx,-6.05,5.30),(.035,.04,.58),metal,G)
# ceiling: 7 × 12 sculpted, sloping perforated cassettes surrounded by lighting/black fixtures.
G='Ceiling'
nx,ny=7,12
wx=(W-.24)/nx;wy=(L-.28)/ny
for ix in range(nx):
    for iy in range(ny):
        x=-W/2+.12+(ix+.5)*wx;y=-L/2+.14+(iy+.5)*wy
        # Square dish: upper border at near-ceiling, low perforated center; bevel slopes.
        v=[];f=[]
        for hx,hy,z in [(wx*.49,wy*.49,5.995),(wx*.33,wy*.34,5.64)]:
            v.extend([(x-hx,y-hy,z),(x+hx,y-hy,z),(x+hx,y+hy,z),(x-hx,y+hy,z)])
        for i in range(4):
            k=(i+1)%4;f.extend([(i,i+4,k+4),(i,k+4,k)])
        mesh('Sloping acoustic ceiling cassette',v,f,ceil_edge,G)
        # downward-facing perforated flat center
        mesh('Perforated cassette face',v[4:],[(0,2,1),(0,3,2)],ceiling,G,[(0,0),(1,0),(1,1),(0,1)])
# Ceiling lighting: downlights at junctions alternating with small dark cylindrical fixtures.
LG='Ceiling lights and fixtures'
def point_light(name,x,y,z,intensity):
    lights.append({'name':name,'type':'point','color':[1.0,.94,.86],'intensity':intensity,'range':11})
    g=group(LG);idx=len(nodes);nodes.append({'name':name,'translation':[x,z,-y],'extensions':{'KHR_lights_punctual':{'light':len(lights)-1}}});nodes[g]['children'].append(idx)
for ix in range(1,nx):
    for iy in range(1,ny):
        x=-W/2+.12+ix*wx;y=-L/2+.14+iy*wy
        if (ix+iy)%2==0:
            cylinder('Recessed chrome light trim',(x,y,5.77),(x,y,5.86),.115,.115,metal,LG,32)
            cylinder('Glowing downlight lens',(x,y,5.753),(x,y,5.775),.086,.086,light_mat,LG,32)
            point_light('Warm white recessed light',x,y,5.69,155)
        else:
            cylinder('Black suspended cylindrical fixture',(x,y,5.63),(x,y,5.86),.085,.085,black,LG,20)
            cylinder('Dark fixture aperture',(x,y,5.61),(x,y,5.65),.072,.072,grille,LG,20)
# PA equipment: shaped black cabinet with separate grille and horn, silver tripod.
G='PA speakers and stands'
def pa(x,y,angle):
    def pos(a,b,c):return tuple(transform([(a,b,c)],(x,y,0),angle)[0])
    rounded_box('Rounded graphite PA speaker',pos(0,0,1.95),(.55,.405,.78),speaker,G,angle,r=.065)
    rounded_box('Speaker recessed front',pos(0,-.215,1.95),(.48,.024,.70),black,G,angle,r=.022)
    def local_cyl(name,a,b,r1,r2,mid,n=32):cylinder(name,pos(*a),pos(*b),r1,r2,mid,G,n)
    local_cyl('Woofer outer rubber ring',(0,-.237,1.84),(0,-.247,1.84),.217,.217,black_rubber)
    local_cyl('Circular speaker grille',(0,-.254,1.84),(0,-.266,1.84),.193,.193,grille)
    rounded_box('Rectangular recessed high frequency horn',pos(0,-.244,2.205),(.36,.028,.125),speaker,G,angle,.025)
    rounded_box('Dark horn mouth',pos(0,-.266,2.205),(.275,.010,.060),black,G,angle,.012)
    for dx in [-.132,.132]:rounded_box('Vented speaker port',pos(dx,-.255,2.075),(.13,.013,.05),grille,G,angle,.009)
    box('Red manufacturer badge',pos(0,-.277,1.675),(.041,.009,.028),reds,G,angle)
    cylinder('Chrome tripod upright',(x,y,.34),(x,y,1.56),.022,.022,metal,G)
    cylinder('Stand black adjustment collar',(x,y,.57),(x,y,.7),.04,.04,black,G)
    for i in range(3):
        t=angle+2*M.pi*i/3;f=(x+.55*M.cos(t),y+.55*M.sin(t),.045)
        cylinder('Tripod leg',(x,y,.56),f,.025,.018,metal,G)
        cylinder('Tripod brace',(x,y,.26),(x+.37*M.cos(t),y+.37*M.sin(t),.19),.013,.013,black,G)
        ellipsoid('Rubber foot',f,(.04,.04,.028),black,G,n=16,steps=8)
    line('Hanging signal cable',[(x-.13,y+.13,1.65),(x-.16,y+.13,1.29),(x-.12,y+.10,.63),(x-.22,y+.08,.035),(x-.4,y+.25,.018)],.006,cablemat,G)
pa(-3.09,-1.48,.13);pa(3.04,-1.39,-.16)
# Freestanding full height mirror, two rolling panels at right side.
G='Rolling rehearsal mirrors'
for j in range(2):
    y=-3.62-j*1.67; x=3.39
    box('Black steel mirror frame',(x,y,1.18),(.078,1.65,2.25),black,G)
    box('Large reflective glass mirror',(x-.048,y,1.18),(.012,1.56,2.15),mirror,G)
    for dy in [-.78,.78]:
        box('Mirror rolling stand foot',(x-.15,y+dy,.075),(.86,.045,.045),black,G)
        for dx in [-.51,.24]:
            cylinder('Caster wheel',(x+dx,y+dy-.028,.043),(x+dx,y+dy+.028,.043),.036,.036,black,G,16)
# Red round quilted bar chairs and small black stool.
G='Seating and studio furniture'
def chair(x,y,red=True):
    m=reds if red else black
    cylinder('Chrome disc base',(x,y,.035),(x,y,.067),.265,.265,metal,G,40)
    cylinder('Stool pedestal',(x,y,.067),(x,y,.69),.035,.035,metal,G)
    ellipsoid('Sculpted rounded seat',(x,y,.72),(.34,.29,.095),m,G)
    if red:
        ellipsoid('Curved red bucket back',(x,y+.155,.92),(.31,.105,.27),m,G)
        # upholstered tuft buttons on front of backrest.
        for i in [-1,0,1]:
            for j in [-1,0,1]:
                xx=x+i*.12;zz=.92+j*.12
                ellipsoid('Tufted seat button',(xx,y+.045,zz),(.018,.012,.018),redtop,G,n=12,steps=6)
    cylinder('Pedestal footrest',(x-.14,y-.18,.28),(x+.14,y-.18,.28),.014,.014,metal,G)
chair(-1.78,5.25);chair(.05,5.13);chair(2.65,5.25);chair(2.91,3.43,False)
# Red and grey upholstered cubes in a small stepped pile, and ottomans.
def cube(x,y,z,m):rounded_box('Upholstered modular cube',(x,y,z),(.51,.51,.46),m,G,r=.055)
for x,y,z,m in [(-3.29,5.35,.24,grey),(-2.73,5.35,.24,reds),(-2.17,5.35,.24,reds),(-2.73,5.90,.24,grey),(-3.0,5.85,.70,grey),(-2.46,5.82,.70,reds),(-2.76,5.84,1.16,grey)]:cube(x,y,z,m)
def bench(x,y,l,angle=0):
    rounded_box('Red upholstered storage ottoman',(x,y,.22),(l,.49,.44),reds,G,angle,r=.045)
    rounded_box('Ottoman separate cushion',(x,y,.455),(l,.50,.07),redtop,G,angle,r=.025)
bench(3.22,3.75,1.04,M.pi/2);bench(-.97,-5.88,.81);bench(-.05,-5.88,.81)
# Rear wooden desk below the control window.
x=.40;y=-5.95
box('Wooden console desk top',(x,y,.79),(2.31,.64,.075),woods[1],G)
box('Wooden desk modesty panel',(x,y+.23,.45),(2.16,.08,.59),woods[2],G)
for xx in [-1.0,1.0]:
    for yy in [-.23,.23]:box('Desk squared leg',(x+xx,y+yy,.39),(.06,.06,.76),woods[2],G)
box('Desk control intercom',(x-.55,y,.85),(.31,.19,.045),black,G)
# Small projector over window.
G='Studio fittings and fittings'
rounded_box('White projector',(.15,-6.02,2.70),(.44,.27,.15),white,G,r=.018)
cylinder('Projector lens',(.15,-5.87,2.70),(.15,-5.80,2.70),.045,.045,black,G)
# Rolling black acoustic baffle gobos near door and window.
G='Movable acoustic baffles'
for x,y,ang in [(-2.95,-5.55,.08),(-2.28,-5.64,-.1),(2.32,-5.66,.12),(3.00,-5.57,-.06),(-3.66,1.65,M.pi/2)]:
    rounded_box('Tall fabric acoustic gobo',(x,y,1.00),(.65,.15,1.89),panelblack,G,ang,r=.022)
    for dx in [-.25,.25]:box('Gobo foot',(x+dx*M.cos(ang),y+dx*M.sin(ang),.055),(.26,.30,.045),black,G,ang)
# Microphone stands, clips, boom and cable.
G='Microphones and audio cabling'
def mic(x,y,h=1.63,angled=False):
    cylinder('Black microphone upright',(x,y,.10),(x,y,h),.013,.011,black,G)
    for i in range(3):
        a=2*M.pi*i/3+.32;end=(x+.38*M.cos(a),y+.38*M.sin(a),.025)
        cylinder('Mic tripod foot',(x,y,.15),end,.013,.01,black,G)
    if angled:
        a=(x,y,h);b=(x-.37,y-.05,h+.18);cylinder('Adjustable microphone boom',a,b,.011,.011,black,G);end=b
    else:end=(x,y,h)
    cylinder('Dynamic microphone barrel',end,(end[0],end[1],end[2]+.13),.028,.026,speaker,G)
    ellipsoid('Microphone grille',(end[0],end[1],end[2]+.15),(.033,.033,.042),metal,G,n=18,steps=10)
    line('Microphone cable',[(x,y,h),(x+.04,y,1.1),(x+.02,y,.40),(x+.10,y,.025),(x+.61,y-.05,.018),(x+1.4,y-.23,.018),(x+2.7,y-.33,.018)],.006,cablemat,G)
mic(.23,3.95);mic(2.97,3.35,1.35,True)
# Wall vent grilles, wall electrical strips and electrical sockets.
G='Studio fittings and fittings'
for x,y,ang in [(-3.80,4.9,M.pi/2),(3.80,5.0,-M.pi/2),(-3.80,-5.5,M.pi/2),(3.80,-5.4,-M.pi/2)]:
    box('High ventilation grille',(x,y,5.16),(.22,.045,.62),metal,G,ang)
    for z in np.linspace(4.92,5.40,10):box('Dark grille louvre',(x+.026*M.sin(ang),y-.026*M.cos(ang),z),(.185,.012,.013),black,G,ang)
for x,y,a in [(-3.75,-1.4,M.pi/2),(3.75,-1.40,-M.pi/2),(-3.75,2.7,M.pi/2),(3.75,2.7,-M.pi/2)]:
    box('Electrical outlet strip',(x,y,.73),(.46,.05,.07),white,G,a)
    for i in range(6):
        u=(i-2.5)*.062;xx=x+u*M.cos(a)+.028*M.sin(a);yy=y+u*M.sin(a)-.028*M.cos(a)
        box('Dark outlet opening',(xx,yy,.73),(.027,.008,.037),black,G,a)
# Camera orientations in glTF coordinate basis (camera looking down -Z, Y up).
def quaternion(matrix):
    tr=np.trace(matrix)
    if tr>0:
        s=M.sqrt(tr+1)*2; q=((matrix[2,1]-matrix[1,2])/s,(matrix[0,2]-matrix[2,0])/s,(matrix[1,0]-matrix[0,1])/s,.25*s)
    else:
        i=int(np.argmax(np.diag(matrix)));j=(i+1)%3;k=(i+2)%3
        s=M.sqrt(1+matrix[i,i]-matrix[j,j]-matrix[k,k])*2; q=[0.,0.,0.,0.];q[i]=.25*s;q[3]=(matrix[k,j]-matrix[j,k])/s;q[j]=(matrix[j,i]+matrix[i,j])/s;q[k]=(matrix[k,i]+matrix[i,k])/s
    return list(q)
def camera(name,p,target,fov):
    pp=cv(np.array([p],float))[0];tt=cv(np.array([target],float))[0];z=pp-tt;z/=np.linalg.norm(z);x=np.cross([0,1,0],z);x/=np.linalg.norm(x);y=np.cross(z,x)
    cameras.append({'name':name,'type':'perspective','perspective':{'yfov':M.radians(fov),'aspectRatio':1.69,'znear':.03,'zfar':100}})
    idx=len(nodes);nodes.append({'name':name,'camera':len(cameras)-1,'translation':pp.tolist(),'rotation':quaternion(np.column_stack([x,y,z]))});nodes[group('Reference camera views')]['children'].append(idx)
camera('01 – towards screen',(0,-5.48,1.66),(.2,5.5,2.75),59)
camera('02 – towards control room',(0,5.15,1.65),(.1,-5.7,2.72),59)
camera('03 – diagonal room overview',(-2.35,-4.55,2.04),(.7,5.7,2.7),62)
doc={'asset':{'version':'2.0','generator':'TTC 3D – photo-based recording studio reconstruction'},'extensionsUsed':['KHR_lights_punctual'],'extensions':{'KHR_lights_punctual':{'lights':lights}},'scene':0,'scenes':[{'name':'Recording studio 3 – Ostankino | 13 × 7.9 × 6 m','nodes':list(groups.values())}],'nodes':nodes,'meshes':meshes,'materials':mats,'cameras':cameras,'images':images,'textures':textures,'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'buffers':[{'byteLength':len(blob)}],'bufferViews':views,'accessors':accs}
j=json.dumps(doc,separators=(',',':')).encode()
while len(j)%4:j+=b' '
while len(blob)%4:blob.append(0)
P=OUT/'ostankino_studio_3.glb'
P.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(blob))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
print(P,len(nodes),'nodes',len(meshes),'meshes',len(lights),'lights',P.stat().st_size,'bytes')
