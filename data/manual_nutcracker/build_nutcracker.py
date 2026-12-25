from pathlib import Path
import json, math as m, struct, random
import numpy as np
O=Path(__file__).resolve().parent
R=random.Random(35)
PI=m.pi
B=bytearray(); views=[]; accessors=[]; meshes=[]; nodes=[]
mats=[]; scale=.01
def material(name,c,metal=0,rough=.48):
    mats.append({'name':name,'pbrMetallicRoughness':{'baseColorFactor':[*c,1.0],'metallicFactor':metal,'roughnessFactor':rough}})
    return len(mats)-1
wood=material('Natural beech wood',(.66,.38,.19),0,.53)
woodedge=material('Light end grain',(.78,.50,.27),0,.52)
black=material('Black painted wood',(.017,.017,.019),0,.35)
gold=material('Antique gold',(.76,.48,.105),.67,.35)
red=material('Scarlet lacquer',(.77,.018,.028),0,.31)
darkred=material('Scarlet cuffs',(.59,.012,.018),0,.38)
skin=material('Face and hands • wood',(.83,.51,.27),0,.45)
nosecol=material('Warm nose',(.90,.54,.25),0,.42)
white=material('Ivory white paint',(.92,.91,.85),0,.36)
brown=material('Brown moustache',(.16,.047,.023),0,.62)
brow=material('Chestnut eyebrows',(.27,.085,.043),0,.6)
blue=material('Blue iris',(.018,.18,.65),0,.22)
pupil=material('Pupil',(.006,.005,.007),0,.24)
pink=material('Painted cheeks',(.86,.16,.10),0,.65)
gray=material('Grey wool backing',(.22,.205,.18),0,.83)
furcols=[material('Wool fibres '+str(i),c,0,.91) for i,c in enumerate([(.19,.18,.16),(.31,.30,.27),(.43,.42,.39),(.56,.55,.51),(.64,.63,.58),(.25,.25,.23)])]
mouth=material('Red mouth',(.72,.015,.018),0,.45)
teeth=material('Teeth',(.98,.94,.86),0,.37)
def accessor(arr,component,kind,target):
    while len(B)%4:B.append(0)
    arr=np.ascontiguousarray(arr); off=len(B); B.extend(arr.tobytes())
    views.append({'buffer':0,'byteOffset':off,'byteLength':arr.nbytes,'target':target})
    d={'bufferView':len(views)-1,'componentType':component,'count':len(arr),'type':kind}
    if kind=='VEC3' and target==34962:d.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
    accessors.append(d); return len(accessors)-1
def cv(v):return (v[0]*scale,v[2]*scale,-v[1]*scale)
def add(name,v,f,mat,smooth=True):
    v=np.array(v,float); f=np.array(f,int)
    if not len(f):return
    if not smooth:
        v=v[f].reshape(-1,3); f=np.arange(len(v)).reshape(-1,3)
    n=np.zeros_like(v)
    for k in range(0,len(f),5000):
        q=f[k:k+5000]; ns=np.cross(v[q[:,1]]-v[q[:,0]],v[q[:,2]]-v[q[:,0]])
        for i in range(3):np.add.at(n,q[:,i],ns)
    norm=np.linalg.norm(n,axis=1); n/=np.maximum(norm[:,None],1e-12)
    p=np.array([cv(x) for x in v],dtype='<f4')
    no=np.array([(x[0],x[2],-x[1]) for x in n],dtype='<f4')
    pa=accessor(p,5126,'VEC3',34962); na=accessor(no,5126,'VEC3',34962); ia=accessor(f.flatten().astype('<u4'),5125,'SCALAR',34963)
    meshes.append({'name':name,'primitives':[{'attributes':{'POSITION':pa,'NORMAL':na},'indices':ia,'material':mat}]}); nodes.append({'name':name,'mesh':len(meshes)-1})
def lathe(name,profile,mat,c=(0,0),sy=1,n=64):
    v=[]; f=[]
    for z,r in profile:
        for i in range(n):
            t=2*PI*i/n;v.append((c[0]+r*m.cos(t),c[1]+sy*r*m.sin(t),z))
    for j in range(len(profile)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.extend([(a,b,b+n),(a,b+n,a+n)])
    for j,rev in [(0,True),(len(profile)-1,False)]:
        k=len(v);v.append((*c,profile[j][0]))
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.append((k,b,a) if rev else (k,a,b))
    add(name,v,f,mat)
def ell(name,center,radii,mat,n=40,steps=20):
    x,y,z=center;rx,ry,rz=radii
    v=[];f=[]
    for j in range(steps+1):
        t=PI*j/steps
        for i in range(n):
            q=2*PI*i/n;v.append((x+rx*m.sin(t)*m.cos(q),y+ry*m.sin(t)*m.sin(q),z-rz*m.cos(t)))
    for j in range(steps):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.extend([(a,b,b+n),(a,b+n,a+n)])
    add(name,v,f,mat)
def rect(name,c,d,mat,bevel=.12):
    # Convex rounded chamfered rectangle extruded through bevel rings.
    x,y,z=c; a,b,h=[q/2 for q in d]; t=min(bevel,a*.45,b*.45,h*.45)
    v=[];f=[]
    for zz,aa,bb in [(-h,a-t,b-t),(-h+t,a,b),(h-t,a,b),(h,a-t,b-t)]:
        for s in [(1,1),(-1,1),(-1,-1),(1,-1)]:
            v.append((x+s[0]*aa,y+s[1]*bb,z+zz))
    for j in range(3):
        for i in range(4):
            a=j*4+i;b=j*4+(i+1)%4;f.extend([(a,b,b+4),(a,b+4,a+4)])
    f.extend([(0,2,1),(0,3,2),(12,13,14),(12,14,15)])
    add(name,v,f,mat,False)
def tube(name,pts,r,mat,sides=12):
    pts=np.array(pts,float); v=[];f=[]
    rs=[r]*len(pts) if isinstance(r,(int,float)) else r
    for i,p in enumerate(pts):
        t=pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)];t/=max(np.linalg.norm(t),1e-9)
        q=np.array([0,1,0.]) if abs(t[1])<.9 else np.array([1,0,0.])
        u=np.cross(t,q);u/=np.linalg.norm(u);w=np.cross(t,u)
        for j in range(sides):
            th=2*PI*j/sides;v.append(p+rs[i]*(m.cos(th)*u+m.sin(th)*w))
    for k in range(len(pts)-1):
        for i in range(sides):
            a=k*sides+i;b=k*sides+(i+1)%sides; f.extend([(a,b,b+sides),(a,b+sides,a+sides)])
    add(name,v,f,mat)
# Beveled wooden plinth, boots and white trousers.
rect('Square beech plinth',(0,0,1.5),(9.25,8.8,3.0),wood,.23)
for s in [-1,1]:
    x=s*1.56
    rect('Squared black boot toe',(x,-.97,3.92),(2.5,3.52,1.8),black,.16)
    lathe('Turned boot shaft',[(3.1,1.05),(3.6,1.16),(5.0,1.17),(6.6,1.30),(8.6,1.42),(9.25,1.29),(9.5,1.23),(9.9,1.43),(11.1,1.55),(11.55,1.60)],black,(x,0),.92)
    lathe('Ivory trousers',[(11.51,1.56),(11.68,1.62),(13.3,1.64),(15.3,1.62),(16.65,1.48),(16.9,1.42)],white,(x,0),.96)
# Red turned wooden jacket.
lathe('Flared scarlet coat skirt',[(16.15,2.85),(16.45,3.35),(17.2,3.57),(18.3,3.45),(19.65,2.88),(20.0,2.85)],red,sy=.81)
lathe('Upper scarlet coat',[(19.8,2.84),(20.3,3.00),(22,3.27),(24.4,3.38),(25.55,3.20),(25.85,2.66)],red,sy=.77)
lathe('Black waist belt',[(19.83,2.92),(20.78,2.98)],black,sy=.827)
# Chest and lower black panels follow curvature of jacket.
def panel(name,z0,z1,ang0,ang1,r0,r1):
    v=[];f=[]; n=30
    for i in range(n+1):
        t=ang0+(ang1-ang0)*i/n
        for z,r in [(z0,r0),(z1,r1)]:v.append((r*m.sin(t),-r*.80*m.cos(t)-.035,z))
    for i in range(n):
        a=i*2;f.extend([(a,a+2,a+3),(a,a+3,a+1)])
    add(name,v,f,black)
    for angle in [ang0,ang1]:
        tube('Gold panel edging',[(r0*m.sin(angle),-r0*.80*m.cos(angle)-.07,z0),(r1*m.sin(angle),-r1*.80*m.cos(angle)-.07,z1)],.065,gold)
    return lambda u,t: ((r0+(r1-r0)*t)*m.sin(ang0+(ang1-ang0)*u),-(r0+(r1-r0)*t)*.80*m.cos(ang0+(ang1-ang0)*u)-.11,z0+(z1-z0)*t)
def lace(fn,levels):
    for i in range(levels):
        for s in [0,1]:
            pts=[fn(s+(1-2*s)*t,(i+t)/levels) for t in np.linspace(0,1,13)]
            tube('Gold crossed braid',pts,.055,gold,8)
    for i in range(levels+1):
        for side in (0,1):ell('Small gold braid stud',fn(side,i/levels),(.105,.095,.105),gold,16,8)
for a0,a1 in [(-.98,-.27),(.27,.98)]:
    lace(panel('Black breast panel',20.88,25.33,a0,a1,3.12,3.40),4)
lace(panel('Black laced coat front',16.4,19.76,-.46,.46,3.42,2.93),2)
# Arms with wooden hands, separate red cuffs.
for s in [-1,1]:
    x=s*4.08
    lathe('Rounded red sleeve',[(18.35,.93),(18.85,1.10),(20.3,1.18),(22.7,1.28),(24.5,1.19),(25.45,.98),(25.85,.65),(25.95,.26)],red,(x,0),.88)
    lathe('Red sleeve cuff',[(17.15,1.03),(17.30,1.12),(18.50,1.09),(18.65,1.0)],darkred,(x,0),.89)
    ell('Natural wood hand',(x,-.02,16.9),(.92,.87,1.03),skin)
# Back lever: rounded wooden paddle leaning rearwards down toward the boots.
v=[];f=[]
sections=[(25.2,2.28,.98),(22.0,2.45,1.13),(16.2,3.13,1.12),(11.0,3.88,.92),(8.8,4.18,.63),(8.5,4.22,.44)]
for z,y,w in sections:
    v.extend([(-w,y-.20,z),(w,y-.20,z),(w,y+.20,z),(-w,y+.20,z)])
for j in range(len(sections)-1):
    for i in range(4):
        a=j*4+i;b=j*4+(i+1)%4;f.extend([(a,a+4,b+4),(a,b+4,b)])
f.extend([(0,1,2),(0,2,3),(20,22,21),(20,23,22)])
add('Natural wood nutcracker lever',v,f,wood,False)
# Head form, eyes, nose and cheek paint.
lathe('Painted wooden head',[(25.5,2.25),(25.7,2.77),(26.2,2.98),(27.5,3.09),(29.7,3.12),(30.1,3.01),(30.3,2.7)],skin,sy=.82)
for s in [-1,1]:
    x=s*1.46
    ell('White painted eye',(x,-2.34,29.02),(.64,.15,.64),white)
    ell('Blue iris',(x,-2.48,29.03),(.39,.075,.43),blue,36,18)
    ell('Black pupil',(x,-2.547,29.03),(.22,.041,.29),pupil,32,16)
    ell('Eye highlight',(x-.09,-2.588,29.19),(.07,.020,.09),white,20,10)
    pts=[(x+s*t,-2.45+abs(t)*.10,29.82+.09*m.cos(t*3)) for t in np.linspace(-.86,.86,15)]
    tube('Carved arched eyebrow',pts,[.07+.16*m.sin(PI*i/14)**.7 for i in range(15)],brow,16)
    ell('Red painted cheek',(s*2.19,-1.91,27.55),(.54,.055,.65),pink,32,16)
ell('Turned wooden nose',(0,-2.91,28.25),(.58,.78,.58),nosecol)
# Sculpted moustache with swept tips.
for s in [-1,1]:
    pts=[(s*x,-2.40-.20*m.cos(x*.75),z) for x,z in [(0,27.2),(.35,27.31),(.85,27.17),(1.32,27.08),(1.8,27.16),(2.11,27.49)]]
    tube('Curled wooden moustache',pts,[.24,.39,.47,.39,.23,.005],brown,24)
rect('Red mouth and moving jaw',(0,-2.47,25.84),(2.42,.63,1.19),mouth,.14)
for i in range(4):
    x=(i-1.5)*.50
    ell('Upper white tooth',(x,-2.835,26.18),(.235,.09,.27),teeth,20,10)
    ell('Lower white tooth',(x,-2.835,25.61),(.225,.085,.16),teeth,20,10)
# Crown tapered black cylinder; gold painted triangular crown band.
lathe('Tall black royal hat',[(30.04,3.31),(30.21,3.52),(35.65,3.97),(35.84,3.94),(35.91,3.75)],black,sy=.98)
v=[];f=[];N=480
for i in range(N+1):
    t=2*PI*i/N
    # Peaks face outward, full wrap of eight gold triangles.
    period=(i/N*8+.5)%1;tri=1-abs(2*period-1)
    z=31.0+4.31*tri
    for zz in (30.26,z):
        rr=3.53+(zz-30.21)*(3.97-3.52)/(35.65-30.21)+.020
        v.append((rr*m.cos(t),rr*.98*m.sin(t),zz))
for i in range(N):
    a=2*i;f.extend([(a,a+2,a+3),(a,a+3,a+1)])
add('Gold zig-zag crown band',v,f,gold)
# Grey faux-fur hair wraps sides and rear, open forehead and face.
vv=[];ff=[];N=70;J=15
for j in range(J+1):
    u=j/J;z=25.12+u*5.37;wave=m.sin(PI*u)
    for i in range(N+1):
        t=-.61+(2*PI-2*(PI/2-.61))*0 # unused
        # angle range starting right-front edge, through back to left-front edge
        t=-.68+(PI+1.36)*i/N
        r=3.02+.40*wave+.18*(1-u)
        vv.append((r*m.cos(t),r*.86*m.sin(t),z+.13*m.sin(5*t)*(1-u)))
for j in range(J):
    for i in range(N):
        a=j*(N+1)+i;b=a+1;ff.extend([(a,b,b+N+1),(a,b+N+1,a+N+1)])
add('Grey wool side and back hair volume',vv,ff,gray)
ell('Grey beard backing',(0,-2.73,23.68),(1.20,.67,1.87),gray)
# Thousands of tapered fibre ribbons, grouped per wool shade, keep hair visibly textured.
fibv=[[] for _ in furcols]; fibf=[[] for _ in furcols]
def fibre(p,t,w,length,matid):
    p=np.array(p);t=np.array(t); w=np.array(w);k=len(fibv[matid])
    end=p+t*length;mid=p+t*length*.48+np.array([0,0,.03])
    fibv[matid].extend([p-w,p+w,mid+w*.62,mid-w*.62,end]);fibf[matid].extend([(k,k+1,k+2),(k,k+2,k+3),(k+3,k+2,k+4)])
for i in range(11500):
    t=R.uniform(-.68,PI+.68); u=R.random(); z=25.18+u*5.29
    r=3.04+.40*m.sin(PI*u)+.18*(1-u)+R.uniform(.005,.14)
    p=(r*m.cos(t),r*.86*m.sin(t),z)
    w=(m.sin(t)*R.uniform(.018,.039),-m.cos(t)*R.uniform(.018,.039),0)
    fibre(p,(m.cos(t)*R.uniform(.07,.24),m.sin(t)*R.uniform(.09,.28),-1),w,R.uniform(.23,.64),R.randrange(len(furcols)))
for i in range(3500):
    t=R.uniform(0,2*PI); u=R.uniform(-.97,.98); k=m.sqrt(1-u*u)
    p=(1.20*k*m.cos(t),-2.73+.67*k*m.sin(t),23.68+1.87*u)
    if p[1]>-2.64:continue
    fibre(p,(R.uniform(-.14,.14),-.15,-1),(R.uniform(.018,.035),0,0),R.uniform(.16,.48),R.randrange(len(furcols)))
for i,mat in enumerate(furcols):add('Grey wool fibres '+str(i),fibv[i],fibf[i],mat)
# Golden sceptre in the left hand, with turned decorative beads and finial.
x,y=-4.1,-1.53
lathe('Golden sceptre shaft',[(16.53,.16),(24.6,.16)],gold,(x,y))
for z,r in [(16.9,.61),(19.1,.46),(20.3,.50),(21.55,.48),(24.74,.72)]:
    ell('Turned gold sceptre bead',(x,y,z),(r,r,r),gold,40,20)
for z in (18.6,19.6,20.8,22.0,24.05):
    lathe('Gold sceptre collar',[(z-.13,.27),(z,.35),(z+.13,.27)],gold,(x,y),n=32)
# Add subtle wood grain lines to plinth and lever as painted colour geometry rather than photo projection.
grain=material('Fine beech grain',(.59,.32,.145),0,.62)
for i in range(50):
    x0=R.uniform(-4.12,4.12); y0=R.uniform(-4.02,4.02); length=R.uniform(.18,1.7)
    pts=[(x0,y0,3.006),(min(4.15,x0+length*.5),y0+R.uniform(-.035,.035),3.006),(min(4.15,x0+length),y0+R.uniform(-.05,.05),3.006)]
    tube('Fine plinth grain',pts,.006,grain,4)
# Export GLB in metres with editable components. 
for mat in mats:
    if mat['name'].startswith('Wool fibres'):mat['doubleSided']=True
doc={'asset':{'version':'2.0','generator':'TTC 3D • manual reconstruction from four reference photographs'},'scene':0,'scenes':[{'name':'Wooden red and gold nutcracker king','nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':mats,'buffers':[{'byteLength':len(B)}],'bufferViews':views,'accessors':accessors}
j=json.dumps(doc,separators=(',',':')).encode()
while len(j)%4:j+=b' '
while len(B)%4:B.append(0)
P=O/'nutcracker_king.glb'
P.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(B))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(B),b'BIN\0')+B)
print(P,P.stat().st_size,'bytes;',len(nodes),'mesh objects')
