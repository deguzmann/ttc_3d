"""Trusted local bpy worker. Executed by the installed Blender, not by system Python.

This is deliberately NOT a sandbox. The source is executed with the local user rights.
The input and output filenames are assigned by the host, not by the model.
"""
import json
import sys
import inspect
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_scene import finish

GEOMETRY = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


def object_info(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    points = [evaluated.matrix_world @ Vector(v) for v in evaluated.bound_box]
    lo = [round(min(v[i] for v in points), 6) for i in range(3)]
    hi = [round(max(v[i] for v in points), 6) for i in range(3)]
    return {"name": obj.name, "type": obj.type, "location": list(obj.location),
            "rotation": list(obj.rotation_euler), "dimensions": [round(b-a,6) for a,b in zip(lo,hi)],
            "bounds_min":lo,"bounds_max":hi,
            "materials":[s.material.name for s in obj.material_slots if s.material],
            "modifiers":[{"name": m.name, "type": m.type} for m in obj.modifiers],
            "vertices":len(obj.data.vertices) if obj.type=="MESH" else None,
            "faces":len(obj.data.polygons) if obj.type=="MESH" else None}


def scene_info():
    bpy.context.view_layer.update()
    objs=[o for o in bpy.context.scene.objects if o.type in GEOMETRY]
    return {"blender_version":bpy.app.version_string,"object_count":len(objs),
            "objects":[object_info(o) for o in objs[:120]],"truncated":len(objs)>120}


def documentation(symbol):
    # Local installed RNA documentation. No network, no execution of user expressions.
    bits=symbol.split(".")
    if len(bits)<3 or bits[0]!="bpy" or bits[1] not in {"ops","types"} or any(not x.isidentifier() or x.startswith("_") for x in bits):
        raise ValueError("Use bpy.ops.<category>.<operator> or bpy.types.<Class>[.<property>]")
    obj=bpy
    for bit in bits[1:]:
        obj=getattr(obj,bit)
    if bits[1]=="ops" and len(bits)==4:
        rna=obj.get_rna_type()
    else:
        rna=getattr(obj,"bl_rna",None)
    props=[]
    if rna is not None:
        for p in rna.properties:
            if p.identifier=="rna_type": continue
            info={"name":p.identifier,"type":p.type,"description":p.description}
            if p.type=="ENUM":
                info["choices"]=[x.identifier for x in p.enum_items][:60]
            props.append(info)
    return {"symbol":symbol,"doc":(inspect.getdoc(obj) or "")[:4000],
            "properties":props[:100],"online_reference":"https://docs.blender.org/api/current/"}


def prepare_render():
    # Work in a disposable process; raw .blend checkpoint is never changed here.
    bpy.context.view_layer.update()
    for o in list(bpy.context.scene.objects):
        if o.type in {"CAMERA","LIGHT"}:
            bpy.data.objects.remove(o,do_unlink=True)
    # Convert evaluated curves/text/surfaces to meshes for consistent bounds and GLB export.
    for o in list(bpy.context.scene.objects):
        if o.type in GEOMETRY-{"MESH"} and o.name in bpy.context.view_layer.objects:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active=o
            bpy.ops.object.convert(target="MESH")
    for o in bpy.context.scene.objects:
        if o.type=="MESH":
            if "ttc_group" not in o:
                o["ttc_group"]=o.name
            if "ttc_kind" not in o:
                o["ttc_kind"]="mesh"
    bpy.context.view_layer.update()


def main():
    args=sys.argv[sys.argv.index("--")+1:]
    task=json.loads(Path(args[0]).read_text(encoding="utf-8"))
    op=task["op"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if task.get("input"):
        bpy.ops.wm.open_mainfile(filepath=task["input"],use_scripts=False)
    bpy.context.scene.unit_settings.system="METRIC"
    if op=="execute":
        source=Path(task["source"]).read_text(encoding="utf-8")
        # Explicit trusted execution, without AST geometry restrictions.
        exec(compile(source,task["source"],"exec"),{"__name__":"__main__","bpy":bpy})
        if bpy.context.object and bpy.context.object.mode!="OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.update()
        result=scene_info()
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=task["output"])
    elif op=="object":
        obj=bpy.context.scene.objects.get(task["name"])
        if obj is None: raise ValueError("Object not found")
        result=object_info(obj)
    elif op=="docs":
        result=documentation(task["symbol"])
    elif op=="render":
        prepare_render()
        out=Path(task["output"])
        finish(bpy.context.scene,out,generated=True,view_names=task["views"],
               export=task["export"],save_blend=task["export"])
        result={"views":task["views"]}
    else:
        raise ValueError("Unknown worker operation")
    Path(task["result"]).write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")


if __name__=="__main__":
    main()
