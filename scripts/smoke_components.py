"""Offline Blender check: components, saved scene edits, grouping, GLB and five renders."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ttc3d.blender_session import BlenderSession
from ttc3d.components import apply_patch, build_source, mesh_budget


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    out=Path(args.output).resolve()
    out.mkdir(parents=True,exist_ok=False)
    patch={"room":{"size":[8,12,3.5]},"upsert":[
        {"id":"desk","kind":"desk","position":[0,1,.4],"size":[2,.9,.8]},
        {"id":"panels","kind":"panel_array","position":[-3.9,-4,1.8],"size":[.12,.6,1.2],"count":8,"axis":"y","spacing":1.1},
        {"id":"speaker","kind":"speaker","position":[1.5,1,1.4],"size":[.5,.4,.8],"rotation":25},
        {"id":"chair","kind":"chair","position":[0,-.2,.5],"size":[.55,.6,1]},
        {"id":"screen","kind":"screen","position":[0,5.9,2],"size":[3,.08,1.6]},
        {"id":"light","kind":"light","position":[0,0,3.3],"size":[1,.8,.08],"color":"#FFF3DD"},
        {"id":"mic","kind":"microphone","position":[-1,-1,.9],"size":[.3,.3,1.8]},
        {"id":"rack","kind":"rack","position":[2,4,1.2],"rack":{"bays":1,"height_m":2.4}},
        {"id":"stage","kind":"box","position":[0,4,.1],"size":[3,2,.2]},
        {"id":"cylinder","kind":"cylinder","position":[-2,3,.3],"size":[.4,.4,.6]},
    ]}
    scene=apply_patch(None,patch,"studio")
    session=BlenderSession(out/"session")
    result=session.execute_blender_code(build_source(scene))
    assert result["object_count"]==4+sum(mesh_budget(x) for x in scene["components"]),result
    # Custom state on an unchanged part must survive an edit.
    session.execute_blender_code("bpy.data.objects['desk/top']['sentinel']=27")
    session.export_model(out/"first")
    child=BlenderSession(out/"child",parent=out/"first")
    edited=apply_patch(scene,{"upsert":[{"id":"speaker","position":[2,1,1.4],"color":"#8F3838"}],
                              "remove":["cylinder"]},"studio")
    child.execute_blender_code(build_source(edited)+"\nassert bpy.data.objects['desk/top']['sentinel']==27\nassert bpy.data.objects.get('cylinder/cylinder') is None\n")
    info=child.get_object_info("speaker/cabinet")
    assert abs(info["location"][0]-2)<.03,info
    child.export_model(out/"edited")
    inventory=json.loads((out/"edited"/"scene_inventory.json").read_text())
    panels=next(x for x in inventory["groups"] if x["name"]=="panels")
    assert panels["count"]==8,panels
    assert inventory["mesh_count"]==result["object_count"]-1
    (out/"edited"/"scene_description.json").write_text(json.dumps(edited,ensure_ascii=False,indent=2))
    print("COMPONENTS_OK",out/"edited",flush=True)


if __name__=="__main__":
    main()
