from pathlib import Path
import ast, json, struct, numpy as np
OUT=Path(__file__).resolve().parent
H,W,D,U,V,T=5.5,2.7,1.1,.105,.085,.003
source=ast.parse((OUT/'build_rack.py').read_text())
exec(compile(ast.Module(body=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='panel_boxes'],type_ignores=[]),'<panel>','exec'))
blob=bytearray(); views=[]; accessors=[]; meshes=[]; nodes=[]
materials=[]
for name,c,metal,rough in [('Galvanized steel',[.52,.55,.56],.78,.4),('Bracing steel',[.30,.33,.33],.73,.42),('Orange powdercoat',[.48,.071,.026],.33,.32),('Beam ridges',[.55,.093,.032],.35,.34),('Fasteners',[.55,.58,.59],.76,.32)]:
    materials.append({'name':name,'pbrMetallicRoughness':{'baseColorFactor':c+[1],'metallicFactor':metal,'roughnessFactor':rough}})
def acc(a,component,kind,target):
    while len(blob)%4: blob.append(0)
    a=np.ascontiguousarray(a); offset=len(blob); blob.extend(a.tobytes())
    views.append({'buffer':0,'byteOffset':offset,'byteLength':a.nbytes,'target':target})
    d={'bufferView':len(views)-1,'componentType':component,'count':len(a),'type':kind}
    if kind=='VEC3' and target==34962: d.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
    accessors.append(d); return len(accessors)-1
def convert(v): return (v[0],v[2],-v[1])
def emit(name,parts,mat):
    p=[]; norm=[]; idx=[]
    for loc,dim,rot in parts:
        loc=np.array(loc); dim=np.array(dim); rot=np.eye(3) if rot is None else rot
        corners=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])*dim/2
        corners=corners@rot.T+loc
        for q,n in [((3,2,1,0),(0,0,-1)),((4,5,6,7),(0,0,1)),((0,1,5,4),(0,-1,0)),((1,2,6,5),(1,0,0)),((2,3,7,6),(0,1,0)),((3,0,4,7),(-1,0,0))]:
            m=len(p); p.extend(convert(corners[i]) for i in q); norm.extend([convert(rot@np.array(n))]*4); idx.extend([m,m+1,m+2,m,m+2,m+3])
    pa=acc(np.array(p,dtype='<f4'),5126,'VEC3',34962); na=acc(np.array(norm,dtype='<f4'),5126,'VEC3',34962); ia=acc(np.array(idx,dtype='<u4'),5125,'SCALAR',34963)
    meshes.append({'name':name,'primitives':[{'attributes':{'POSITION':pa,'NORMAL':na},'indices':ia,'material':mat}]})
    nodes.append({'name':name,'mesh':len(meshes)-1})
def box(name,loc,dim,mat): emit(name,[(loc,dim,None)],mat)
def rod(name,a,b,dim,mat):
    a,b=np.array(a),np.array(b); d=b-a; z=d/np.linalg.norm(d); x=np.array([1.,0.,0.]); y=np.cross(z,x); y/=np.linalg.norm(y)
    rot=np.column_stack((x,y,z)); emit(name,[((a+b)/2,(*dim,np.linalg.norm(d)),rot)],mat)
for x,side in [(-W/2,'Left'),(W/2,'Right')]:
    for y,end in [(-D/2,'Front'),(D/2,'Rear')]:
        s=1 if y>0 else -1
        b=panel_boxes((x,y+s*(V-T)/2,0),'y',U,[(-.027,-.013),(.013,.027)])
        for sign in (-1,1):
            b+=panel_boxes((x+sign*(U-T)/2,y,0),'x',V-2*T,[(-.006,.006)],.105,.013)
            b.append(((x+sign*(U/2-.012),y-s*(V-T)/2,H/2),(.024,T,H-.05)))
        emit(side+' '+end+' perforated upright',[(a,d,None) for a,d in b],0)
        box(side+' '+end+' foot plate',(x,y,.009),(.19,.16,.018),0)
        for ox in (-.064,.064): box('Anchor head',(x+ox,y,.021),(.016,.016,.009),4)
    zs=[.51,1.42,2.34,3.25,4.16,5.02]
    ys=[D/2-V/2 if i%2==0 else -D/2+V/2 for i in range(6)]
    for i in range(5): rod(f'{side} diagonal {i+1}',(x,ys[i],zs[i]),(x,ys[i+1],zs[i+1]),(.025,.032),1)
    for z in (zs[0],zs[-1]): rod(f'{side} horizontal brace',(x,-D/2+V/2,z),(x,D/2-V/2,z),(.026,.029),1)
    for i,z in enumerate(zs):
        y=D/2 if i%2==0 else -D/2
        box('Brace bolt',(x+(-1 if x<0 else 1)*(U/2+.003),y,z),(.009,.017,.017),4)
for j,z in enumerate((2.66,5.025),1):
    for y,side in ((-D/2,'Front'),(D/2,'Rear')):
        s=-1 if y<0 else 1; width=W-U
        box(f'{side} load beam {j}',(0,y,z),(width,.063,.135),2)
        emit(f'{side} rolled beam ridges {j}',[((0,y+s*.034,z+dz),(width,.009,.013),None) for dz in (-.049,0,.049)],3)
        for x in (-W/2,W/2):
            inward=-1 if x>0 else 1
            box('Beam hook plate',(x+inward*.039,y+s*(V/2+.004),z),(.044,.008,.33),2)
            box('Beam end bracket',(x+inward*.057,y,z),(.013,.075,.31),2)
            for off in (-.102,.102): box('Beam locking clip',(x+inward*.035,y+s*(V/2+.010),z+off),(.015,.005,.020),4)
d={'asset':{'version':'2.0','generator':'TTC 3D manual photo reconstruction'},'scene':0,'scenes':[{'name':'Single bay pallet rack','nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'buffers':[{'byteLength':len(blob)}],'bufferViews':views,'accessors':accessors}
j=json.dumps(d,separators=(',',':')).encode()
while len(j)%4:j+=b' '
while len(blob)%4:blob.append(0)
file=OUT/'rack_single_bay.glb'
file.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(blob))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
print(file, file.stat().st_size, 'bytes;',len(nodes),'separate parts')
