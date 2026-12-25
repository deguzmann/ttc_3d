import bpy
import bmesh
import math
from math import pi, sin, cos, radians

# Clear scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

# ==================== MATERIALS ====================
def make_mat(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (*color, 1.0)
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_wood = make_mat('Wood', (0.75, 0.6, 0.4), 0.7)
mat_red = make_mat('Red', (0.7, 0.05, 0.05), 0.5)
mat_black = make_mat('Black', (0.02, 0.02, 0.02), 0.4)
mat_gold = make_mat('Gold', (0.85, 0.7, 0.1), 0.3, 0.8)
mat_white = make_mat('White', (0.95, 0.95, 0.9), 0.5)
mat_grey = make_mat('Grey', (0.65, 0.62, 0.6), 0.8)
mat_skin = make_mat('Skin', (0.85, 0.7, 0.55), 0.6)
mat_blue = make_mat('Blue', (0.3, 0.5, 0.8), 0.4)
mat_darkbrown = make_mat('DarkBrown', (0.3, 0.15, 0.05), 0.6)

# ==================== HELPER FUNCTIONS ====================
def add_cylinder(name, radius, depth, location, rotation=(0,0,0), material=None, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    return obj

def add_sphere(name, radius, location, material=None, segments=32, ring_count=16):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=segments, ring_count=ring_count)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    return obj

def add_cube(name, size, location, scale=(1,1,1), material=None):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if material:
        obj.data.materials.append(material)
    return obj

def add_cone(name, radius1, radius2, depth, location, rotation=(0,0,0), material=None, vertices=32):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.append(material)
    return obj

# ==================== BASE ====================
base = add_cube('Base', 1.0, (0, 0, 0.04), scale=(0.12, 0.08, 0.02), material=mat_wood)
# Bevel base edges
mod = base.modifiers.new('Bevel', 'BEVEL')
mod.width = 0.005
mod.segments = 3

# ==================== LEGS (BOOTS) ====================
# Left boot
boot_l = add_cube('Boot_L', 1.0, (-0.04, -0.01, 0.1), scale=(0.025, 0.035, 0.04), material=mat_black)
mod = boot_l.modifiers.new('Bevel', 'BEVEL')
mod.width = 0.003
mod.segments = 2

# Right boot
boot_r = add_cube('Boot_R', 1.0, (0.04, -0.01, 0.1), scale=(0.025, 0.035, 0.04), material=mat_black)
mod = boot_r.modifiers.new('Bevel', 'BEVEL')
mod.width = 0.003
mod.segments = 2

# Boot toes (rounded front)
toe_l = add_sphere('Toe_L', 0.025, (-0.04, -0.04, 0.07), material=mat_black)
toe_l.scale = (1.0, 1.3, 0.8)
toe_r = add_sphere('Toe_R', 0.025, (0.04, -0.04, 0.07), material=mat_black)
toe_r.scale = (1.0, 1.3, 0.8)

# ==================== LEVER (back mechanism) ====================
lever = add_cube('Lever', 1.0, (0, 0.05, 0.2), scale=(0.008, 0.008, 0.12), material=mat_wood)
# Lever handle at top
lever_handle = add_cube('LeverHandle', 1.0, (0, 0.05, 0.33), scale=(0.025, 0.008, 0.008), material=mat_wood)

# ==================== BODY (TORSO) ====================
body = add_cylinder('Body', 0.055, 0.14, (0, 0, 0.22), material=mat_red, vertices=32)
# Slight barrel shape - scale middle
body.scale = (1.0, 0.85, 1.0)

# ==================== UNIFORM DETAILS ====================
# Cross pattern on chest - vertical bar
cross_v = add_cube('CrossV', 1.0, (0, -0.048, 0.22), scale=(0.005, 0.003, 0.04), material=mat_gold)
# Cross pattern - horizontal bar
cross_h = add_cube('CrossH', 1.0, (0, -0.048, 0.22), scale=(0.025, 0.003, 0.005), material=mat_gold)

# Buttons (black with gold)
for i, z in enumerate([0.26, 0.23, 0.20]):
    btn = add_sphere(f'Button_{i}', 0.004, (0, -0.05, z), material=mat_gold)

# Collar/fur ring around neck
collar = add_cylinder('Collar', 0.06, 0.025, (0, 0, 0.295), material=mat_grey, vertices=32)
# Make collar fuzzy-looking with displacement
mod = collar.modifiers.new('Displace', 'SUBSURF')
mod.levels = 2
mod.render_levels = 2

# ==================== ARMS ====================
# Left arm
arm_l = add_cylinder('Arm_L', 0.015, 0.1, (-0.07, -0.01, 0.23), rotation=(0, radians(15), 0), material=mat_red, vertices=16)
# Right arm (slightly forward, holding scepter)
arm_r = add_cylinder('Arm_R', 0.015, 0.1, (0.07, -0.01, 0.23), rotation=(0, radians(-15), 0), material=mat_red, vertices=16)

# Hands (wood colored)
hand_l = add_sphere('Hand_L', 0.015, (-0.09, -0.01, 0.18), material=mat_skin)
hand_r = add_sphere('Hand_R', 0.015, (0.09, -0.01, 0.18), material=mat_skin)

# ==================== SCEPTER (in right hand) ====================
scepter_base_z = 0.10
scepter_x = 0.09
scepter_y = -0.01
# Main rod
rod = add_cylinder('ScepterRod', 0.004, 0.2, (scepter_x, scepter_y, 0.22), material=mat_black, vertices=12)
# Alternating spheres and gold rings
for i in range(5):
    z = 0.14 + i * 0.04
    sphere = add_sphere(f'ScepterSphere_{i}', 0.008, (scepter_x, scepter_y, z), material=mat_gold)
    if i < 4:
        ring = add_cylinder(f'ScepterRing_{i}', 0.006, 0.01, (scepter_x, scepter_y, z + 0.02), material=mat_black, vertices=12)
# Top ornament
scepter_top = add_sphere('ScepterTop', 0.012, (scepter_x, scepter_y, 0.34), material=mat_gold)

# ==================== HEAD ====================
head = add_sphere('Head', 0.04, (0, 0, 0.33), material=mat_skin)
head.scale = (0.9, 0.85, 1.0)

# ==================== FACE DETAILS ====================
# Nose
nose = add_cone('Nose', 0.008, 0.003, 0.025, (0, -0.04, 0.325), rotation=(radians(-90), 0, 0), material=mat_skin, vertices=12)

# Eyes
eye_l = add_sphere('Eye_L', 0.006, (-0.015, -0.035, 0.34), material=mat_white)
eye_r = add_sphere('Eye_R', 0.006, (0.015, -0.035, 0.34), material=mat_white)
# Pupils
pupil_l = add_sphere('Pupil_L', 0.003, (-0.015, -0.04, 0.34), material=mat_blue)
pupil_r = add_sphere('Pupil_R', 0.003, (0.015, -0.04, 0.34), material=mat_blue)

# Eyebrows
brow_l = add_cube('Brow_L', 1.0, (-0.015, -0.037, 0.348), scale=(0.008, 0.003, 0.002), material=mat_darkbrown)
brow_r = add_cube('Brow_R', 1.0, (0.015, -0.037, 0.348), scale=(0.008, 0.003, 0.002), material=mat_darkbrown)

# Mustache
mustache = add_cube('Mustache', 1.0, (0, -0.04, 0.315), scale=(0.02, 0.005, 0.004), material=mat_darkbrown)
# Mustache curves (two halves)
must_l = add_sphere('MustL', 0.008, (-0.015, -0.04, 0.315), material=mat_darkbrown)
must_l.scale = (1.2, 0.6, 0.5)
must_r = add_sphere('MustR', 0.008, (0.015, -0.04, 0.315), material=mat_darkbrown)
must_r.scale = (1.2, 0.6, 0.5)

# Mouth/Teeth
mouth = add_cube('Mouth', 1.0, (0, -0.04, 0.305), scale=(0.012, 0.004, 0.006), material=mat_white)
# Red lips outline
lips = add_cube('Lips', 1.0, (0, -0.042, 0.305), scale=(0.014, 0.002, 0.008), material=mat_red)

# Beard (grey, below mouth)
beard = add_cube('Beard', 1.0, (0, -0.035, 0.29), scale=(0.015, 0.008, 0.015), material=mat_grey)
# Beard shape - rounded bottom
beard_bottom = add_sphere('BeardBottom', 0.015, (0, -0.035, 0.28), material=mat_grey)
beard_bottom.scale = (1.0, 0.6, 0.8)

# Ears
ear_l = add_sphere('Ear_L', 0.008, (-0.038, 0, 0.33), material=mat_skin)
ear_l.scale = (0.4, 0.6, 1.0)
ear_r = add_sphere('Ear_R', 0.008, (0.038, 0, 0.33), material=mat_skin)
ear_r.scale = (0.4, 0.6, 1.0)

# ==================== HAT ====================
hat = add_cylinder('Hat', 0.04, 0.08, (0, 0, 0.41), material=mat_black, vertices=32)
# Hat brim
hat_brim = add_cylinder('HatBrim', 0.045, 0.008, (0, 0, 0.37), material=mat_black, vertices=32)

# Gold triangle ornament on hat
tri_verts = [
    (0, -0.041, 0.39),
    (-0.015, -0.041, 0.375),
    (0.015, -0.041, 0.375)
]
tri_mesh = bpy.data.meshes.new('TriMesh')
tri_mesh.from_pydata(tri_verts, [], [[0, 1, 2]])
tri_obj = bpy.data.objects.new('HatTriangle', tri_mesh)
bpy.context.collection.objects.link(tri_obj)
tri_obj.data.materials.append(mat_gold)

# Second triangle (slightly offset for visibility)
tri_verts2 = [
    (0, -0.042, 0.395),
    (-0.012, -0.042, 0.38),
    (0.012, -0.042, 0.38)
]
tri_mesh2 = bpy.data.meshes.new('TriMesh2')
tri_mesh2.from_pydata(tri_verts2, [], [[0, 1, 2]])
tri_obj2 = bpy.data.objects.new('HatTriangle2', tri_mesh2)
bpy.context.collection.objects.link(tri_obj2)
tri_obj2.data.materials.append(mat_gold)

# ==================== ADDITIONAL DETAILS ====================
# Epaulettes (shoulder decorations)
epaulette_l = add_sphere('Epaulette_L', 0.012, (-0.055, 0, 0.28), material=mat_gold)
epaulette_l.scale = (1.0, 0.8, 0.5)
epaulette_r = add_sphere('Epaulette_R', 0.012, (0.055, 0, 0.28), material=mat_gold)
epaulette_r.scale = (1.0, 0.8, 0.5)

# Belt
belt = add_cylinder('Belt', 0.057, 0.012, (0, 0, 0.16), material=mat_black, vertices=32)
belt.scale = (1.0, 0.85, 1.0)
# Belt buckle
buckle = add_cube('Buckle', 1.0, (0, -0.05, 0.16), scale=(0.01, 0.003, 0.008), material=mat_gold)

# ==================== SMOOTH SHADING ====================
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()

print("Nutcracker model built successfully.")


# --- next edit ---

import bpy
import bmesh
import math
from mathutils import Vector

# --- 1. SETUP & CLEANUP ---
# Remove all existing objects to start fresh with correct geometry
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# --- 2. MATERIALS ---
def get_mat(name, color, rough=0.5, metallic=0.0):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = rough
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Colors defined as RGBA
mat_red = get_mat("Red", (0.8, 0.05, 0.05, 1), rough=0.4)
mat_black = get_mat("Black", (0.02, 0.02, 0.02, 1), rough=0.6)
mat_white = get_mat("White", (0.9, 0.9, 0.9, 1), rough=0.5)
mat_wood = get_mat("Wood", (0.6, 0.4, 0.2, 1), rough=0.7)
mat_skin = get_mat("Skin", (0.9, 0.7, 0.5, 1), rough=0.6)
mat_gold = get_mat("Gold", (0.8, 0.6, 0.1, 1), rough=0.3, metallic=0.8)
mat_grey = get_mat("Grey", (0.4, 0.4, 0.4, 1), rough=0.9)
mat_blue = get_mat("Blue", (0.1, 0.3, 0.8, 1), rough=0.2)
mat_brown = get_mat("DarkBrown", (0.2, 0.1, 0.05, 1), rough=0.8)

# --- 3. HELPERS ---
def add_cyl(name, loc, r, d, mat, rot=(0,0,0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj

def add_cube(name, loc, dim, mat, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (dim[0], dim[1], dim[2])
    obj.data.materials.append(mat)
    return obj

def add_sphere(name, loc, r, mat, scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=16)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj

def add_cone(name, loc, r1, r2, d, mat, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r1, radius2=r2, depth=d, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj

# --- 4. GEOMETRY CONSTRUCTION ---

# 1. Base
base = add_cube("Base", (0, 0, 0.01), (0.12, 0.12, 0.02), mat_wood)
mod = base.modifiers.new("Bevel", 'BEVEL')
mod.width = 0.005
mod.segments = 3

# 2. Legs & Boots
# White Pants (Upper Leg)
add_cyl("Pant_L", (-0.025, 0, 0.16), 0.022, 0.10, mat_white)
add_cyl("Pant_R", (0.025, 0, 0.16), 0.022, 0.10, mat_white)

# Black Boots (Lower Leg)
boot_L = add_cyl("Boot_L", (-0.025, 0, 0.06), 0.020, 0.12, mat_black)
boot_R = add_cyl("Boot_R", (0.025, 0, 0.06), 0.020, 0.12, mat_black)

# Feet (Heel + Toe)
for side, x in [("L", -0.025), ("R", 0.025)]:
    # Heel block
    add_cube(f"Heel_{side}", (x, 0.02, 0.02), (0.025, 0.04, 0.04), mat_black)
    # Toe block
    add_cube(f"Toe_{side}", (x, -0.03, 0.015), (0.025, 0.06, 0.03), mat_black)

# 3. Lever (Back Mechanism)
# Long wooden plank
lev = add_cube("Lever", (0, 0.055, 0.20), (0.025, 0.01, 0.28), mat_wood)
# Handle at top
add_cube("LeverHandle", (0, 0.055, 0.34), (0.08, 0.01, 0.01), mat_wood)

# 4. Body (Coat)
# Main red cylinder
torso = add_cyl("Body", (0, 0, 0.26), 0.055, 0.14, mat_red)
# Flare at bottom (skirt)
add_cone("CoatSkirt", (0, 0, 0.20), 0.065, 0.055, 0.04, mat_red)

# Belt
bpy.ops.mesh.primitive_torus_add(major_radius=0.056, minor_radius=0.005, location=(0,0, 0.22))
belt = bpy.context.active_object
belt.name = "Belt"
belt.scale.z = 2.0
belt.data.materials.append(mat_black)
bpy.ops.object.shade_smooth()

# Buckle
add_cube("Buckle", (0, -0.058, 0.22), (0.02, 0.005, 0.015), mat_gold)

# 5. Chest Details (Cross-belts)
# We create thin cubes rotated on the front surface
for i, rot in enumerate([0.4, -0.4]):
    strap = add_cube(f"Strap_{i}", (0, -0.056, 0.28), (0.01, 0.002, 0.08), mat_black)
    strap.rotation_euler.y = rot
    # Gold buttons on straps
    for z_off in [-0.02, 0.02]:
        btn = add_sphere(f"Btn_{i}_{z_off}", (0, -0.058, 0.28 + z_off), 0.004, mat_gold)

# 6. Arms
# Shoulders
add_sphere("Shoulder_L", (-0.055, 0, 0.31), 0.025, mat_red)
add_sphere("Shoulder_R", (0.055, 0, 0.31), 0.025, mat_red)

# Upper Arms (Red)
add_cyl("Arm_Upper_L", (-0.065, 0, 0.26), 0.020, 0.08, mat_red)
add_cyl("Arm_Upper_R", (0.065, 0, 0.26), 0.020, 0.08, mat_red)

# Lower Arms (Red)
add_cyl("Arm_Lower_L", (-0.065, 0, 0.18), 0.018, 0.08, mat_red)
add_cyl("Arm_Lower_R", (0.065, 0, 0.18), 0.018, 0.08, mat_red)

# Hands (Wood)
add_sphere("Hand_L", (-0.065, 0, 0.13), 0.018, mat_wood, scale=(1, 1, 1.2))
add_sphere("Hand_R", (0.065, 0, 0.13), 0.018, mat_wood, scale=(1, 1, 1.2))

# 7. Scepter (Right Hand)
# Rod
add_cyl("ScepterRod", (0.065, 0, 0.25), 0.004, 0.24, mat_gold)
# Decorative spheres
for z in [0.15, 0.20, 0.25, 0.30]:
    add_sphere(f"Sph_{z}", (0.065, 0, z), 0.012, mat_gold)
# Top
add_cone("ScepterTop", (0.065, 0, 0.38), 0.015, 0.0, 0.03, mat_gold)

# 8. Head & Face
head = add_sphere("Head", (0, 0, 0.38), 0.045, mat_skin, scale=(1, 1, 1.1))

# Nose
add_cone("Nose", (0, -0.045, 0.38), 0.012, 0.008, 0.03, mat_skin, rot=(math.radians(90), 0, 0))

# Eyes
for side, x in [("L", -0.02), ("R", 0.02)]:
    add_sphere(f"EyeWhite_{side}", (x, -0.038, 0.39), 0.008, mat_white)
    add_sphere(f"Pupil_{side}", (x, -0.044, 0.39), 0.004, mat_blue)
    # Eyebrow
    add_cube(f"Brow_{side}", (x, -0.042, 0.40), (0.015, 0.005, 0.003), mat_brown)

# Mustache
add_sphere("Must_L", (-0.015, -0.045, 0.37), 0.012, mat_brown, scale=(1.5, 0.5, 0.6))
add_sphere("Must_R", (0.015, -0.045, 0.37), 0.012, mat_brown, scale=(1.5, 0.5, 0.6))

# Mouth/Teeth
add_cube("Mouth", (0, -0.042, 0.355), (0.02, 0.01, 0.01), mat_black)
add_cube("Teeth", (0, -0.046, 0.355), (0.018, 0.005, 0.008), mat_white)

# Beard (Grey)
add_cone("Beard", (0, -0.03, 0.33), 0.025, 0.005, 0.06, mat_grey, rot=(math.radians(15), 0, 0))

# 9. Collar (Fur)
# Torus around neck
bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.02, location=(0, 0, 0.33))
collar = bpy.context.active_object
collar.name = "Collar"
collar.scale = (1.2, 1.2, 0.8)
collar.data.materials.append(mat_grey)
# Add displacement for fur look
tex = bpy.data.textures.new("FurTex", 'CLOUDS')
disp = collar.modifiers.new("FurDisp", 'DISPLACE')
disp.texture = tex
disp.strength = 0.01
bpy.ops.object.shade_smooth()

# 10. Hat
# Brim
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.06, depth=0.01, location=(0, 0, 0.42))
brim = bpy.context.active_object
brim.name = "HatBrim"
brim.data.materials.append(mat_black)
bpy.ops.object.shade_smooth()

# Crown (Cylinder)
add_cyl("HatCrown", (0, 0, 0.48), 0.055, 0.12, mat_black)

# Gold Triangles (Zigzag)
# Create a ring of triangles
for i in range(12):
    angle = i * (2 * math.pi / 12)
    x = 0.056 * math.cos(angle)
    y = 0.056 * math.sin(angle)
    # Create triangle mesh
    mesh = bpy.data.meshes.new("TriMesh")
    obj = bpy.data.objects.new(f"HatTri_{i}", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, y, 0.44)
    obj.rotation_euler = (0, 0, angle + math.pi/2)
    
    bm = bmesh.new()
    # Simple triangle pointing up
    v1 = bm.verts.new((-0.01, 0, -0.02))
    v2 = bm.verts.new((0.01, 0, -0.02))
    v3 = bm.verts.new((0, 0, 0.02))
    bm.faces.new((v1, v2, v3))
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat_gold)

# 11. Epaulettes (Gold pads on shoulders)
for side, x in [("L", -0.055), ("R", 0.055)]:
    add_cube(f"Ep_{side}", (x, 0, 0.32), (0.03, 0.03, 0.01), mat_gold)
    # Fringe
    add_cyl(f"EpFringe_{side}", (x, 0, 0.31), 0.015, 0.02, mat_gold)

print("Nutcracker model rebuilt successfully.")

# --- next edit ---

import bpy
import math

# Clear existing objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# --- MATERIALS ---
def create_mat(name, color, rough=0.5, metal=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    return mat

mat_red = create_mat('Red', (0.7, 0.05, 0.05), 0.4)
mat_black = create_mat('Black', (0.02, 0.02, 0.02), 0.4)
mat_white = create_mat('White', (0.9, 0.9, 0.9), 0.5)
mat_wood = create_mat('Wood', (0.6, 0.4, 0.2), 0.6)
mat_gold = create_mat('Gold', (0.8, 0.6, 0.1), 0.3, 0.8)
mat_skin = create_mat('Skin', (0.8, 0.5, 0.3), 0.6)
mat_grey = create_mat('Grey', (0.5, 0.5, 0.5), 0.9)
mat_blue = create_mat('Blue', (0.1, 0.2, 0.8), 0.3)
mat_brown = create_mat('DarkBrown', (0.2, 0.1, 0.05), 0.6)

def set_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)

# --- HELPERS ---
def add_cyl(name, loc, r, d, mat, verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    set_mat(obj, mat)
    return obj

def add_cube(name, loc, sx, sy, sz, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    set_mat(obj, mat)
    return obj

def add_sph(name, loc, r, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=16, ring_count=8)
    obj = bpy.context.active_object
    obj.name = name
    set_mat(obj, mat)
    return obj

# --- GEOMETRY ---
# Base
add_cube('Base', (0, 0, 0.01), 0.12, 0.12, 0.02, mat_wood)

# Legs (Pants and Boots)
for side, x in [('L', -0.025), ('R', 0.025)]:
    add_cyl(f'Pant_{side}', (x, 0, 0.16), 0.022, 0.1, mat_white)
    add_cyl(f'Boot_{side}', (x, 0, 0.06), 0.02, 0.12, mat_black)
    # Toe and Heel
    add_cube(f'Toe_{side}', (x, -0.025, 0.015), 0.025, 0.05, 0.03, mat_black)
    add_cube(f'Heel_{side}', (x, 0.02, 0.02), 0.025, 0.03, 0.04, mat_black)

# Lever (Back plank)
add_cube('Lever', (0, 0.055, 0.2), 0.03, 0.01, 0.28, mat_wood)
add_cube('LeverHandle', (0, 0.055, 0.34), 0.08, 0.01, 0.01, mat_wood)

# Body (Barrel)
body = add_cyl('Body', (0, 0, 0.26), 0.055, 0.14, mat_red)
body.scale = (1, 0.8, 1)
bpy.ops.object.transform_apply(scale=True)

# Belt and Buckle
add_cyl('Belt', (0, 0, 0.22), 0.056, 0.02, mat_black)
add_cube('Buckle', (0, -0.045, 0.22), 0.02, 0.005, 0.015, mat_gold)

# Chest details (Cross straps)
for i in range(2):
    strap = add_cube(f'Strap_{i}', (0, -0.045, 0.28), 0.005, 0.002, 0.08, mat_black)
    strap.rotation_euler[1] = math.radians(45 if i==0 else -45)

# Arms
for side, x in [('L', -0.065), ('R', 0.065)]:
    add_sph(f'Shoulder_{side}', (x, 0, 0.31), 0.025, mat_red)
    add_cyl(f'Arm_Upper_{side}', (x, 0, 0.26), 0.02, 0.08, mat_red)
    add_cyl(f'Arm_Lower_{side}', (x, 0, 0.18), 0.018, 0.08, mat_red)
    add_cyl(f'Hand_{side}', (x, 0, 0.13), 0.018, 0.04, mat_wood)

# Scepter
add_cyl('ScepterRod', (0.065, 0, 0.25), 0.004, 0.24, mat_gold)
for z in [0.15, 0.2, 0.25, 0.3]:
    add_sph(f'Sph_{z}', (0.065, 0, z), 0.012, mat_gold)
add_sph('ScepterTop', (0.065, 0, 0.38), 0.015, mat_gold)

# Head
head = add_sph('Head', (0, 0, 0.38), 0.045, mat_skin)
head.scale = (1, 1, 1.1)
bpy.ops.object.transform_apply(scale=True)

# Face details
add_sph('Nose', (0, -0.045, 0.38), 0.012, mat_skin)
for side, x in [('L', -0.02), ('R', 0.02)]:
    add_sph(f'EyeWhite_{side}', (x, -0.038, 0.39), 0.008, mat_white)
    add_sph(f'Pupil_{side}', (x, -0.044, 0.39), 0.004, mat_blue)
    add_cube(f'Brow_{side}', (x, -0.042, 0.4), 0.015, 0.005, 0.003, mat_brown)
    add_cube(f'Must_{side}', (x*0.75, -0.045, 0.37), 0.036, 0.012, 0.014, mat_brown)

add_cube('Mouth', (0, -0.042, 0.355), 0.02, 0.01, 0.01, mat_black)
add_cube('Teeth', (0, -0.046, 0.355), 0.018, 0.005, 0.008, mat_white)
add_cube('Beard', (0, -0.03, 0.33), 0.05, 0.06, 0.07, mat_grey)

# Collar (Fur)
collar = add_cyl('Collar', (0, 0, 0.33), 0.08, 0.03, mat_grey)
mod = collar.modifiers.new('Fur', 'DISPLACE')
tex = bpy.data.textures.new('FurTex', 'CLOUDS')
mod.texture = tex
mod.strength = 0.02

# Hat
add_cyl('HatBrim', (0, 0, 0.42), 0.06, 0.01, mat_black)
add_cyl('HatCrown', (0, 0, 0.48), 0.055, 0.12, mat_black)

# Hat triangles
for i in range(6):
    angle = i * math.pi / 3
    x = 0.056 * math.cos(angle)
    y = 0.056 * math.sin(angle)
    tri = add_cube(f'HatTri_{i}', (x, y, 0.44), 0.02, 0.002, 0.04, mat_gold)
    tri.rotation_euler[2] = angle

print("Nutcracker model rebuilt successfully.")