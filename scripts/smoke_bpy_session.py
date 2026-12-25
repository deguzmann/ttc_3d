"""Offline smoke test: full bpy, modifiers, curves, docs, previews, rollback and GLB."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ttc3d.blender_session import BlenderSession

INITIAL = """
import bpy
from mathutils import Vector
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.35, location=(0,0,.65))
head=bpy.context.object
head.name='Sculpted ellipsoid'
head.scale=(.8,.7,1.2)
for p in head.data.polygons:
    p.use_smooth=True
mat=bpy.data.materials.new('Painted wood')
mat.use_nodes=True
mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.55,.19,.07,1)
head.data.materials.append(mat)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0,0,.12))
base=bpy.context.object
base.name='Rounded base'
base.scale=(.7,.6,.2)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
b=base.modifiers.new('Rounded edges','BEVEL')
b.width=.035
b.segments=4
base.modifiers.new('Normal weighting','WEIGHTED_NORMAL')
curve=bpy.data.curves.new('Ornament','CURVE')
curve.dimensions='3D'
curve.bevel_depth=.025
curve.bevel_resolution=4
spline=curve.splines.new('BEZIER')
spline.bezier_points.add(2)
for p,co in zip(spline.bezier_points,[(-.25,-.23,.62),(0,-.32,.7),(.25,-.23,.62)]):
    p.co=co
    p.handle_left_type='AUTO'
    p.handle_right_type='AUTO'
obj=bpy.data.objects.new('Curved ornament',curve)
bpy.context.collection.objects.link(obj)
"""
EDIT = """
import bpy
head=bpy.data.objects['Sculpted ellipsoid']
head.location.x=.15
"""
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    out=Path(args.output).resolve()
    out.mkdir(parents=True,exist_ok=False)
    session=BlenderSession(out/"session")
    result=session.execute_blender_code(INITIAL)
    assert result["object_count"]==3, result
    assert session.get_object_info("Rounded base")["modifiers"][0]["type"]=="BEVEL"
    docs=session.get_blender_docs("bpy.ops.mesh.primitive_uv_sphere_add")
    assert any(p["name"]=="radius" for p in docs["properties"])
    session.save_checkpoint("before")
    session.execute_blender_code(EDIT)
    assert abs(session.get_object_info("Sculpted ellipsoid")["location"][0]-.15)<1e-5
    try:
        session.execute_blender_code("import bpy\nbpy.data.objects['Sculpted ellipsoid'].location.x=.9\nraise RuntimeError('rollback test')")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Failed script unexpectedly succeeded")
    assert abs(session.get_object_info("Sculpted ellipsoid")["location"][0]-.15)<1e-5
    session.restore_checkpoint("before")
    assert abs(session.get_object_info("Sculpted ellipsoid")["location"][0])<1e-5
    assert session.render_scene("back").is_file()
    result=session.export_model(out/"export")
    assert (result/"scene.blend").is_file()
    assert (result/"rack.glb").is_file()
    print("BPY_SESSION_OK",result,flush=True)

if __name__=="__main__":
    main()
