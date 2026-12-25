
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
