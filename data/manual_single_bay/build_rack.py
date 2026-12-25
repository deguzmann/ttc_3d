import bpy, math, os
from mathutils import Vector, Quaternion
from pathlib import Path

OUT=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.length_unit='METERS'

def collection(n):
    c=bpy.data.collections.new(n); scene.collection.children.link(c); return c
rack=collection('01 • Паллетный стеллаж')
frames=collection('02 • Боковые рамы и раскосы')
beams=collection('03 • Несущие балки')
hardware=collection('04 • Крепления')
studio=collection('05 • Свет и камера')
def move(obj, col):
    for c in list(obj.users_collection): c.objects.unlink(obj)
    col.objects.link(obj)
def mat(name, c, metallic, rough):
    m=bpy.data.materials.new(name); m.diffuse_color=(*c,1); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Metallic'].default_value=metallic; p.inputs['Roughness'].default_value=rough
    return m
steel=mat('Оцинкованная сталь',(.52,.55,.56),.78,.40)
n=steel.node_tree.nodes; l=steel.node_tree.links; p=n.get('Principled BSDF')
tex=n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=115; tex.inputs['Detail'].default_value=2
coord=n.new('ShaderNodeTexCoord'); l.new(coord.outputs['Object'],tex.inputs['Vector'])
r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.23; r.color_ramp.elements[0].color=(.28,.31,.32,1)
r.color_ramp.elements[1].position=.8; r.color_ramp.elements[1].color=(.68,.72,.73,1); l.new(tex.outputs['Fac'],r.inputs[0]); l.new(r.outputs[0],p.inputs['Base Color'])
brace=mat('Сталь раскосов',(.30,.33,.33),.73,.42)
red=mat('Оранжево-красная порошковая краска',(.48,.071,.026),.33,.32)
edge=mat('Оранжевая кромка',(.55,.093,.032),.35,.34)
bolt=mat('Оцинкованный крепёж',(.55,.58,.59),.76,.32)

def mesh_boxes(name, boxes, material, col):
    v=[]; f=[]
    for (x,y,z),(a,b,c) in boxes:
        off=len(v)
        v += [(x+sx*a/2,y+sy*b/2,z+sz*c/2) for sx,sy,sz in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        f += [tuple(off+i for i in q) for q in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]]
    m=bpy.data.meshes.new(name); m.from_pydata(v,[],f); m.update()
    ob=bpy.data.objects.new(name,m); col.objects.link(ob); ob.data.materials.append(material)
    return ob

def box(name, loc, dims, material, col, bevel=.0015):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    move(o,col); o.data.materials.append(material)
    if bevel:
        mod=o.modifiers.new('Скругление проката','BEVEL'); mod.width=bevel; mod.segments=2
        mod=o.modifiers.new('Нормали','WEIGHTED_NORMAL')
    return o

def rod(name,a,b,section,material,col):
    a,b=Vector(a),Vector(b); vec=b-a
    ob=box(name,(a+b)/2,(section[0],section[1],vec.length),material,col,.001)
    ob.rotation_euler=vec.to_track_quat('Z','Y').to_euler()
    return ob

# Actual dimensions are estimates from the photograph, not fabrication drawings.
H=5.5; W=2.7; D=1.1; U=.105; V=.085; T=.003
# Perforations are true open rectangular slots in sheet metal, two rows on the beam-facing face.
def panel_boxes(center,axis,width,slots,pitch=.105,slot_h=.029):
    x,y,z=center; boxes=[]; z0=.035; z1=H-.025
    def patch(a,b,c,d):
        if b-a<1e-6 or d-c<1e-6: return
        u=(a+b)/2; h=(c+d)/2
        if axis=='x': boxes.append(((x,y+u,h),(T,b-a,d-c)))
        else: boxes.append(((x+u,y,h),(b-a,T,d-c)))
    prev=z0; k=.16
    while k+slot_h/2<z1:
        lo=k-slot_h/2; hi=k+slot_h/2
        patch(-width/2,width/2,prev,lo)
        pos=-width/2
        for a,b in slots:
            patch(pos,a,lo,hi); pos=b
        patch(pos,width/2,lo,hi)
        prev=hi; k+=pitch
    patch(-width/2,width/2,prev,z1)
    return boxes

def upright(x,y,label):
    s=1 if y>0 else -1
    b=[]
    b+=panel_boxes((x,y+s*(V-T)/2,0),'y',U,[(-.027,-.013),(.013,.027)])
    for sign in (-1,1):
        b+=panel_boxes((x+sign*(U-T)/2,y,0),'x',V-2*T,[(-.006,.006)],.105,.013)
        # inward flange of the open C channel
        b.append(((x+sign*(U/2-.012),y-s*(V-T)/2,H/2),(.024,T,H-.05)))
    mesh_boxes('Стойка • '+label,b,steel,rack)
    box('Опорная пластина • '+label,(x,y,.009),(.19,.16,.018),steel,hardware)
    for ox in (-.064,.064):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.009,depth=.009,location=(x+ox,y,.021))
        o=bpy.context.object; o.name='Анкер • '+label; move(o,hardware); o.data.materials.append(bolt)

for x,lx in [(-W/2,'левая'),(W/2,'правая')]:
    upright(x,-D/2,lx+' передняя')
    upright(x,D/2,lx+' задняя')
    # Five diagonals arranged as a continuous zigzag, and two end horizontals.
    # Bottom starts at rear, top ends at front, matching the reference.
    dz=[.51,1.42,2.34,3.25,4.16,5.02]
    ys=[D/2-V/2 if i%2==0 else -D/2+V/2 for i in range(6)]
    xx=x
    for i in range(5):
        rod(f'Диагональ {lx} {i+1}',(xx,ys[i],dz[i]),(xx,ys[i+1],dz[i+1]),(.025,.032),brace,frames)
    for z in (dz[0],dz[-1]):
        rod(f'Горизонтальная связь {lx} {z}',(xx,-D/2+V/2,z),(xx,D/2-V/2,z),(.026,.029),brace,frames)
    # Bolted connections on the visible sides of the upright.
    for i,z in enumerate(dz):
        yy=D/2 if i%2==0 else -D/2
        bx=x+(-1 if x<0 else 1)*(U/2+.003)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.009,depth=.008,location=(bx,yy,z),rotation=(0,math.pi/2,0))
        o=bpy.context.object; o.name='Болт раскоса'; move(o,hardware); o.data.materials.append(bolt)

for j,z in enumerate((2.66,5.025),1):
    for y,side in ((-D/2,'передняя'),(D/2,'задняя')):
        s=-1 if y<0 else 1
        width=W-U
        box(f'Балка {j} • {side}',(0,y,z),(width,.063,.135),red,beams,.003)
        for dz in (-.049,0,.049):
            box('Продольный профиль', (0,y+s*.034,z+dz),(width,.009,.013),edge,beams,.0016)
        for x in (-W/2,W/2):
            inward=-1 if x>0 else 1
            # End plate overlaps upright inward edge and extends above/below the beam.
            box('Зацеп балки',(x+inward*.039,y+s*(V/2+.004),z),(.044,.008,.33),red,hardware,.0016)
            box('Торцевой кронштейн',(x+inward*.057,y,z),(.013,.075,.31),red,hardware,.0012)
            for offset in (-.102,.102):
                box('Фиксатор балки',(x+inward*.035,y+s*(V/2+.010),z+offset),(.015,.005,.020),bolt,hardware,.0006)
# Studio, no ground plane to match isolated white product photo.
world=bpy.data.worlds.new('Белая студия'); world.use_nodes=True
world.node_tree.nodes['Background'].inputs['Color'].default_value=(1,1,1,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value=1
scene.world=world

def area(n,loc,power,size,target):
    d=bpy.data.lights.new(n,'AREA'); d.energy=power; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(n,d); studio.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Большой мягкий источник',(-5,-5,8),1200,5,(0,0,2.5))
area('Заполняющий свет',(5,-1,6),1000,5,(0,0,2.8))
area('Контровой свет',(0,4,7),1400,4,(0,0,2.7))
d=bpy.data.cameras.new('Камера • ракурс фотографии'); cam=bpy.data.objects.new(d.name,d); studio.objects.link(cam)
cam.location=(-7.4,-7.8,2.70); cam.rotation_euler=(Vector((0,0,2.75))-cam.location).to_track_quat('-Z','Y').to_euler(); d.lens=49
scene.camera=cam
scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=24; scene.cycles.use_denoising=True
scene.render.resolution_x=1080; scene.render.resolution_y=1080; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Standard'; scene.view_settings.look='None'
# Arrange opening view for editable model, not scene lighting.
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            a.spaces.active.region_3d.view_location=(0,0,H/2)
            a.spaces.active.region_3d.view_distance=9.8
            a.spaces.active.shading.color_type='MATERIAL'
            a.spaces.active.overlay.show_extras=False
bpy.ops.object.select_all(action='DESELECT')
scene['Reference']='01_single_bay.jpg • approximate dimensions 2.7 × 1.1 × 5.5 m; four posts, two beam levels, no shelves, five diagonal braces per side.'
scene.render.filepath=str(OUT/'preview.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'rack_single_bay.blend'),compress=True)
bpy.ops.render.render(write_still=True)
