"""Generate a demo GLB, BLEND and two previews without invoking the model."""
import argparse
from pathlib import Path
from ttc3d.config import Settings
from ttc3d.spec import RackSpec
from ttc3d.blender import BlenderRunner


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=Path("data/blender-smoke"))
    args=parser.parse_args()
    settings=Settings.load()
    BlenderRunner(settings.blender_path,settings.blender_timeout).build(RackSpec(),args.output)
    print("Generated:",args.output.resolve())


if __name__=="__main__":
    main()
