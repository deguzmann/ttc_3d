"""Check CPython 3.13 binary-wheel dependency resolution without installing."""
import argparse
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import venv

ROOT=Path(__file__).resolve().parents[1]
TARGETS={"mac-arm":"macosx_14_0_arm64","mac-intel":"macosx_14_0_x86_64","win-x64":"win_amd64"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",choices=[*TARGETS,"all","native"],default="all")
    args=parser.parse_args()
    if args.target=="native" and sys.version_info[:2]!=(3,13):
        parser.error("Native check must run under Python 3.13")
    targets=list(TARGETS) if args.target=="all" else [args.target]
    # A disposable environment avoids PEP 668 restrictions on Homebrew Python.
    # No changes to the user's global Python or the project's .venv.
    if sys.prefix == sys.base_prefix or importlib.util.find_spec('pip') is None:
        with tempfile.TemporaryDirectory(prefix="ttc3d-compat-") as tmp:
            venv.EnvBuilder(with_pip=True).create(tmp)
            python = Path(tmp) / ("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
            return check_targets(str(python), targets)
    return check_targets(sys.executable, targets)


def check_targets(python, targets):
    failed=[]
    for target in targets:
        cmd=[python,"-m","pip","install","--dry-run","--ignore-installed",
             "--only-binary=:all:","-r",str(ROOT/"requirements.txt")]
        if target!="native":
            cmd+=["--python-version","3.13.15","--implementation","cp","--abi","cp313","--platform",TARGETS[target]]
        print(f"=== {target}: {' '.join(cmd)}",flush=True)
        if subprocess.run(cmd,cwd=ROOT).returncode:
            failed.append(target)
    print("Resolution failures: "+", ".join(failed) if failed else "Wheel resolution passed. Runtime imports still need native checks.")
    return bool(failed)


if __name__=="__main__":
    raise SystemExit(main())
