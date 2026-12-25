"""Executed by Blender's bundled Python; no external packages."""
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector


def material(name, color, metallic=0.0):
    rgb = [int(color[i:i+2], 16)/255 for i in (1,3,5)]
    # Convert sRGB to scene-linear.
    rgb = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb,1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb,1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = .48
    return mat


def box(name, center, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return obj


def brace(name, a, b, size, mat):
    a, b = Vector(a), Vector(b)
    obj = box(name, (a+b)/2, (size,size,(b-a).length), mat)
    obj.rotation_euler = (b-a).to_track_quat("Z","Y").to_euler()


def track(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def create_generated(objects):
    materials={}
    for item in objects:
        key=(item["color"],item["metallic"])
        if key not in materials:
            materials[key]=material("Material "+key[0],*key)
        mat=materials[key]
        kind,name,data=item["kind"],item["name"],item["data"]
        if kind=="box":
            obj=box(name,*data,mat)
        elif kind=="beam":
            a,b=Vector(data[0]),Vector(data[1])
            obj=box(name,(a+b)/2,(*data[2],(b-a).length),mat)
            obj.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler()
        elif kind=="cylinder":
            a,b=Vector(data[0]),Vector(data[1])
            bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=data[2],depth=(b-a).length,location=(a+b)/2)
            obj=bpy.context.object
            obj.name=name
            obj.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler()
            obj.data.materials.append(mat)
        elif kind=="mesh":
            mesh=bpy.data.meshes.new(name)
            mesh.from_pydata(data[0],[],data[1])
            mesh.validate(verbose=False)
            mesh.update()
            obj=bpy.data.objects.new(name,mesh)
            bpy.context.collection.objects.link(obj)
            obj.data.materials.append(mat)
        else:
            raise ValueError("Неизвестная геометрия")
        obj["ttc_group"]=name
        obj["ttc_kind"]=kind


def main():
    args = sys.argv[sys.argv.index("--")+1:]
    spec_path, out = Path(args[0]), Path(args[1])
    s = json.loads(spec_path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    if s.get("mode")=="generated":
        create_generated(s["objects"])
        finish(scene,out,generated=True)
        return
    p,w,d,h,b,t = (s[k] for k in ("post_m","bay_width_m","depth_m","height_m","beam_m","deck_m"))
    n,l = s["bays"],s["levels"]
    width = n*w+p
    frame = material("Стойки",s["frame_color"],.42)
    beam = material("Балки",s["beam_color"],.35)
    deck = material("Настил",s["deck_color"],.12)
    ys = [-(d-p)/2,(d-p)/2]
    xs = [(i-n/2)*w for i in range(n+1)]
    bottom, top = .18+b,h-t-.06
    levels = [bottom] if l == 1 else [bottom+i*(top-bottom)/(l-1) for i in range(l)]
    for i,x in enumerate(xs):
        for j,y in enumerate(ys):
            box(f"Upright_{i}_{j}",(x,y,h/2),(p,p,h),frame)
        # side frames: horizontal ties + alternating diagonal braces
        if s["bracing"]:
            for j,z in enumerate((p,h-p)):
                box(f"Tie_{i}_{j}",(x,0,z),(p*.55,d-2*p,p*.55),frame)
            sections = max(1, math.ceil(h/1.4))
            for j in range(sections):
                z1 = p+(h-2*p)*j/sections
                z2 = p+(h-2*p)*(j+1)/sections
                y1,y2 = ys[j%2],ys[1-j%2]
                brace(f"Brace_{i}_{j}",(x,y1,z1),(x,y2,z2),p*.34,frame)
    for i in range(n):
        x=(xs[i]+xs[i+1])/2
        for j,z in enumerate(levels):
            for k,y in enumerate(ys):
                box(f"Beam_{i}_{j}_{k}",(x,y,z-b/2),(w-p,p,b),beam)
            if s["decking"]:
                box(f"Deck_{i}_{j}",(x,0,z+t/2),(w-p,d-2*p,t),deck)
    finish(scene,out)


def finish(scene,out,generated=False,view_names=None,export=True,save_blend=True):
    # Compute the actual world-space bounds of all generated meshes.
    bpy.context.view_layer.update()
    depsgraph=bpy.context.evaluated_depsgraph_get()
    def mesh_bounds(obj):
        evaluated=obj.evaluated_get(depsgraph)
        return [evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box]
    points=[v for obj in scene.objects if obj.type=="MESH" for v in mesh_bounds(obj)]
    if not points:
        raise ValueError("Нет геометрии")
    lo=Vector(tuple(min(v[i] for v in points) for i in range(3)))
    hi=Vector(tuple(max(v[i] for v in points) for i in range(3)))
    center=(lo+hi)/2
    width,d,h=hi-lo
    span=max(width,d,h,.1)
    if generated:
        from collections import Counter
        groups={}
        for obj in scene.objects:
            if obj.type!="MESH":
                continue
            key=(obj.get("ttc_group",obj.name),obj.get("ttc_kind","mesh"))
            entry=groups.setdefault(key,{"name":key[0],"kind":key[1],"count":0,"z_min":float("inf"),"z_max":float("-inf"),"centers":[Counter(),Counter(),Counter()]})
            entry["count"]+=1
            corners=mesh_bounds(obj)
            entry["z_min"]=min(entry["z_min"],min(v.z for v in corners))
            entry["z_max"]=max(entry["z_max"],max(v.z for v in corners))
            for axis in range(3):
                entry["centers"][axis][round((min(v[axis] for v in corners)+max(v[axis] for v in corners))/2,3)]+=1
        entries=list(groups.values())
        for entry in entries:
            for axis,counts in zip("xyz",entry.pop("centers")):
                entry[f"center_{axis}_counts"]=dict(counts.most_common(12))
            for field in ("z_min","z_max"):
                entry[field]=round(entry[field],4)
        (out/"scene_inventory.json").write_text(json.dumps({
            "mesh_count":sum(g["count"] for g in entries),
            "dimensions_m":[round(v,4) for v in (width,d,h)],
            "groups":entries,
        },ensure_ascii=False,indent=2),encoding="utf-8")
    if export:
        bpy.ops.export_scene.gltf(filepath=str(out/"rack.glb"), export_format="GLB", export_apply=True)
    floor=material("Фон","#D4D9DF")
    ground=box("Render floor",(center.x,center.y,lo.z-.06),(span*100,span*100,.1),floor)
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.65,.68,.72,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value=.3
    for pos,power,size in (((span,-span,span*1.5),65*span**2,span),
                           ((-span,-span*.4,span),30*span**2,span),
                           ((0,span,span*1.4),45*span**2,span*.8)):
        data=bpy.data.lights.new("Softbox","AREA")
        data.energy=power
        data.shape="DISK"
        data.size=size
        obj=bpy.data.objects.new("Softbox",data)
        scene.collection.objects.link(obj)
        obj.location=center+Vector(pos)
        track(obj,center)
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1000
    scene.render.resolution_y=750
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    camera_data=bpy.data.cameras.new("Camera")
    camera=bpy.data.objects.new("Camera",camera_data)
    scene.collection.objects.link(camera)
    scene.camera=camera
    camera_data.type="ORTHO"
    camera_data.ortho_scale=1.25*max(width+d,h*4/3+d*.5)
    camera_data.clip_end=max(1000, span*200)
    views=(("angle",(span*1.1,-span*1.7,span*.45)),("front",(0,-span*2,0)))
    if generated:
        views+=(("side",(span*2,0,0)),("top",(0,0,span*2)),("back",(0,span*2,0)))
    if view_names is None:
        view_names=("angle","front","side","top") if generated else ("angle","front")
    views=tuple((name,pos) for name,pos in views if name in view_names)
    if not views:
        raise ValueError("Нет выбранных ракурсов")
    for name,pos in views:
        camera.location=center+Vector(pos)
        track(camera,center)
        ground.hide_render=name!="angle"
        camera_data.ortho_scale=1.25*max(width+d,h*4/3+d*.5) if name=="angle" else 1.25*max((width if name!="side" else d), (d if name=="top" else h)*4/3)
        scene.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)
    camera.location=center+Vector(views[0][1])
    track(camera,center)
    ground.hide_render=False
    camera_data.ortho_scale=1.25*max(width+d,h*4/3+d*.5)
    scene.render.filepath="//angle.png"
    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(out/"rack.blend"))


if __name__ == "__main__":
    main()
