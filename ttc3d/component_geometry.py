"""Trusted component library. Executed inside Blender, also embedded in model.py."""
import json
import math

import bpy

PREFIX = "TTC component:"


def component_material(color, emission=False):
    name = "TTC material:" + color + (":lit" if emission else "")
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    rgb = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = .55
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = 2
    return mat


class Builder:
    def __init__(self, collection, component):
        self.collection = collection
        self.component = component
        self.angle = math.radians(component.get("rotation", 0))
        self.origin = component.get("position", [0, 0, 0])

    def part(self, name, center, dims, color, kind="box", tilt=0, emission=False):
        # Data API avoids one Blender operator/dependency-graph update per repeated panel.
        mesh = bpy.data.meshes.new(self.component["id"] + "/" + name)
        w, d, h = [v/2 for v in dims]
        if kind == "cylinder":
            n = 24
            verts = [(w*math.cos(i*2*math.pi/n), d*math.sin(i*2*math.pi/n), z)
                     for z in (-h, h) for i in range(n)]
            faces = [(i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n)]
            faces += [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        else:
            verts = [(-w,-d,-h), (w,-d,-h), (w,d,-h), (-w,d,-h),
                     (-w,-d,h), (w,-d,h), (w,d,h), (-w,d,h)]
            faces = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(self.component["id"] + "/" + name, mesh)
        self.collection.objects.link(obj)
        c, s = math.cos(self.angle), math.sin(self.angle)
        x, y, z = center
        obj.location = (self.origin[0]+c*x-s*y, self.origin[1]+s*x+c*y, self.origin[2]+z)
        obj.rotation_euler = (tilt, 0, self.angle)
        mesh.materials.append(component_material(color, emission))
        obj["ttc_group"] = self.component["id"]
        obj["ttc_kind"] = self.component.get("kind", "room")
        if kind == "cylinder":
            for polygon in mesh.polygons[:-2]:
                polygon.use_smooth = True
        return obj

    def beam(self, name, a, b, thickness, color):
        from mathutils import Vector
        a, b = Vector(a), Vector(b)
        obj = self.part(name, (a+b)/2, (thickness, thickness, (b-a).length), color)
        local_rotation = (b-a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        from mathutils import Matrix
        obj.rotation_euler = (Matrix.Rotation(self.angle, 4, "Z") @ local_rotation).to_euler()

    def room(self, room):
        w, d, h = room["size"]
        t = room["wall_thickness"]
        self.part("floor", (0, 0, -t/2), (w+2*t, d+2*t, t), room["floor_color"])
        for side in (-1, 1):
            self.part("wall_x_"+str(side), (side*(w+t)/2, 0, h/2), (t, d+2*t, h), room["wall_color"])
        self.part("wall_back", (0, (d+t)/2, h/2), (w, t, h), room["wall_color"])
        if not room["open_front"]:
            self.part("wall_front", (0, -(d+t)/2, h/2), (w, t, h), room["wall_color"])
        if room["ceiling"]:
            self.part("ceiling", (0, 0, h+t/2), (w+2*t, d+2*t, t), room["ceiling_color"])

    def rack(self):
        r = self.component["rack"]
        w, d, h = self.component["size"]
        p, bay, beam, deck = (r[k] for k in ("post_m", "bay_width_m", "beam_m", "deck_m"))
        xs = [(i-r["bays"]/2)*bay for i in range(r["bays"]+1)]
        ys = [-(d-p)/2, (d-p)/2]
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                self.part(f"post_{i}_{j}", (x, y, 0), (p, p, h), r["frame_color"])
            if r["bracing"]:
                for j, z in enumerate((p, h-p)):
                    self.part(f"tie_{i}_{j}", (x, 0, z-h/2), (p*.55, d-2*p, p*.55), r["frame_color"])
                n = max(1, math.ceil(h/1.4))
                for j in range(n):
                    z1, z2 = [p+(h-2*p)*k/n-h/2 for k in (j, j+1)]
                    self.beam(f"brace_{i}_{j}", (x, ys[j%2], z1), (x, ys[1-j%2], z2), p*.34, r["frame_color"])
        bottom, top = .18+beam, h-deck-.06
        heights = [bottom] if r["levels"] == 1 else [bottom+i*(top-bottom)/(r["levels"]-1) for i in range(r["levels"])]
        for i in range(r["bays"]):
            x = (xs[i]+xs[i+1])/2
            for j, z in enumerate(heights):
                for k, y in enumerate(ys):
                    self.part(f"beam_{i}_{j}_{k}", (x, y, z-beam/2-h/2), (bay-p, p, beam), r["beam_color"])
                if r["decking"]:
                    self.part(f"deck_{i}_{j}", (x, 0, z+deck/2-h/2), (bay-p, d-2*p, deck), r["deck_color"])

    def build(self):
        item = self.component
        w, d, h = item["size"]
        color, kind = item["color"], item["kind"]
        if kind == "rack":
            self.rack()
        elif kind == "panel_array":
            for i in range(item["count"]):
                center = [0, 0, 0]
                center["xyz".index(item["axis"])] = i*item["spacing"]
                self.part(f"panel_{i}", center, (w, d, h), color)
        elif kind == "speaker":
            inset = min(d*.06, .025)
            self.part("cabinet", (0, inset/2, 0), (w, d-inset, h), color)
            self.part("front", (0, -d/2+inset*.65, 0), (w*.94, inset*.7, h*.94), "#17191C")
            for name, radius, z in (("woofer", min(w*.36, h*.23), -h*.18), ("tweeter", min(w*.14, h*.11), h*.27)):
                self.part(name, (0, -d/2+inset*.15, z), (radius*2, radius*2, inset*.3), "#34383E", "cylinder", math.pi/2)
        elif kind == "desk":
            t = min(.06, h*.12)
            leg = min(w*.065, d*.09, .08)
            self.part("top", (0, 0, h/2-t/2), (w, d, t), color)
            for i, x in enumerate((-(w-leg)/2, (w-leg)/2)):
                for j, y in enumerate((-(d-leg)/2, (d-leg)/2)):
                    self.part(f"leg_{i}_{j}", (x, y, -t/2), (leg, leg, h-t), "#40454B")
        elif kind == "chair":
            seat_h = h*.48
            self.part("seat", (0, 0, seat_h-h/2), (w, d, h*.10), color)
            self.part("back", (0, d*.44, h*.24), (w, d*.12, h*.52), color)
            leg = min(w, d)*.10
            leg_h = seat_h-h*.05
            for i, x in enumerate((-(w-leg)/2, (w-leg)/2)):
                for j, y in enumerate((-(d-leg)/2, (d-leg)/2)):
                    self.part(f"leg_{i}_{j}", (x, y, leg_h/2-h/2), (leg, leg, leg_h), "#40454B")
        elif kind == "screen":
            self.part("frame", (0, d*.04, 0), (w, d*.92, h), color)
            self.part("screen", (0, -d*.46, 0), (w*.94, d*.08, h*.94), "#E8EDF2")
        elif kind == "microphone":
            self.part("base", (0, 0, -h*.47), (w, d, h*.06), color, "cylinder")
            self.part("stand", (0, 0, -h*.07), (min(w*.09, .025), min(d*.09, .025), h*.86), color, "cylinder")
            self.part("microphone", (0, 0, h*.41), (w*.3, d*.3, h*.18), "#30343B", "cylinder")
        else:
            self.part(kind, (0, 0, 0), (w, d, h), color,
                      "cylinder" if kind == "cylinder" else "box", emission=kind == "light")


def clear_component(collection):
    for obj in list(collection.objects):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(mesh, bpy.types.Mesh) and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    bpy.data.collections.remove(collection)


def apply_description(description):
    """Keep unchanged collections; rebuild changed components and remove explicit deletions."""
    wanted = {item["id"]: item for item in description["components"]}
    if description["room"]:
        wanted["__room"] = description["room"]
    for collection in list(bpy.data.collections):
        if collection.name.startswith(PREFIX) and collection.get("ttc_managed"):
            key = collection.name[len(PREFIX):]
            serialized = json.dumps(wanted.get(key), sort_keys=True)
            if key not in wanted or collection.get("ttc_description") != serialized:
                clear_component(collection)
    for key, item in wanted.items():
        name = PREFIX+key
        if bpy.data.collections.get(name):
            continue
        collection = bpy.data.collections.new(name)
        collection["ttc_managed"] = True
        collection["ttc_description"] = json.dumps(item, sort_keys=True)
        bpy.context.scene.collection.children.link(collection)
        if key == "__room":
            Builder(collection, {"id": key}).room(item)
        else:
            Builder(collection, item).build()
    for mat in list(bpy.data.materials):
        if mat.name.startswith("TTC material:") and mat.users == 0:
            bpy.data.materials.remove(mat)
