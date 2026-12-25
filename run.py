"""Universal launcher: python3.13 run.py (macOS) / py -3.13 run.py (Windows)."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-only",action="store_true")
    parser.add_argument("--port",type=int,default=8501)
    args=parser.parse_args()
    if sys.version_info[:2] != (3,13):
        parser.error("TTC 3D requires Python 3.13. Install CPython 3.13 and rerun.")
    env=ROOT/".venv"
    exe=env/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
    if not exe.is_file():
        subprocess.run([sys.executable,"-m","venv",str(env)],check=True)
    subprocess.run([str(exe),"-c","import sys; assert sys.version_info[:2] == (3,13), 'Recreate .venv with Python 3.13'"],check=True)
    req=ROOT/"requirements.txt"
    digest=hashlib.sha256(req.read_bytes()).hexdigest()
    stamp=env/".ttc-requirements-sha256"
    if not stamp.is_file() or stamp.read_text(encoding="ascii")!=digest:
        subprocess.run([str(exe),"-m","pip","install","--upgrade","pip"],check=True,cwd=ROOT)
        subprocess.run([str(exe),"-m","pip","install","--only-binary=:all:","-r",str(req)],check=True,cwd=ROOT)
        subprocess.run([str(exe),"-m","pip","check"],check=True)
        stamp.write_text(digest,encoding="ascii")
    if not (ROOT/".env").exists():
        shutil.copyfile(ROOT/".env.example",ROOT/".env")
        print("Created .env — configure OPENAI_MODEL, OPENAI_BASE_URL and BLENDER_PATH if needed.")
    if not args.install_only:
        subprocess.run([str(exe),"-m","streamlit","run","app.py","--server.port",str(args.port)],cwd=ROOT,check=True)


if __name__=="__main__":
    main()
