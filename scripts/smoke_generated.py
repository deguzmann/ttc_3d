"""Test new workflow on the original rack photo. Never modifies working projects."""
import argparse
from pathlib import Path

from ttc3d.blender import BlenderRunner
from ttc3d.config import Settings
from ttc3d.context import normalize_image
from ttc3d.generated_pipeline import execute_generated
from ttc3d.llm import VisionModel
from ttc3d.storage import Store

# Manual reference geometry only to exercise local modeling without API.
DEMO = """
gray = "#777D80"
red = "#C84A20"
for x in [-1, 1]:
    for y in [-0.4, 0.4]:
        box("Upright", (x,y,1.5), (.06,.06,3), gray, .65)
        box("Foot", (x,y,.015), (.14,.13,.03), gray, .65)
    for k in range(5):
        z1=.24+k*.50
        z2=z1+.50
        y1=-.4
        if k%2==1:
            y1=.4
        beam("Brace",(x,y1,z1),(x,-y1,z2),(.028,.028),gray,.6)
    for z in [.24,2.74]:
        box("Tie",(x,0,z),(.04,.8,.04),gray,.5)
for z in [1.38,2.70]:
    for y in [-.4,.4]:
        box("Load beam",(0,y,z),(1.94,.07,.10),red,.15)
        for x in [-.96,.96]:
            box("End plate",(x,y,z),(.025,.085,.18),red,.2)
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api",action="store_true",help="Send the sample photo to configured model API")
    parser.add_argument("--output",type=Path,default=Path("data/generated-smoke"))
    args=parser.parse_args()
    settings=Settings.load()
    runner=BlenderRunner(settings.blender_path,settings.blender_timeout)
    if not args.api:
        runner.build_generated(DEMO,args.output/"manual")
        print("Manual geometry test:",(args.output/"manual").resolve())
        return
    store=Store(args.output/"api")
    pid=store.create_project("Генеративный тест — 01_single_bay")
    path=Path("examples/rack_photos/01_single_bay.jpg")
    photo=store.add_photo(pid,path.name,normalize_image(path.read_bytes()))
    request=("Создай визуально похожий стеллаж по фотографии. Определи количество секций, положение "
             "обоих ярусов, раскосы, опоры, форму профилей и материалы. Размеры без масштаба оценочные. "
             "Не используй готовый параметрический шаблон.")
    vid,seq=execute_generated(store,pid,None,request,[photo],VisionModel(settings),runner,
                              max_repairs=0,history_turns=0,progress=lambda s:print(s,flush=True))
    print("Generated version",seq,store.artifact_dir(pid,vid))


if __name__=="__main__":
    main()
