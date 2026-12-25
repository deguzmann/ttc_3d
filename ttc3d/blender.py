from pathlib import Path
import json
import os
import shutil
import struct
import subprocess
import sys

from .spec import RackSpec


def find_blender(configured=""):
    if configured:
        candidate = Path(configured.strip('"')).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
        if found := shutil.which(configured):
            return found
        raise FileNotFoundError("BLENDER_PATH не найден: укажите путь к исполняемому файлу Blender")
    if path := shutil.which("blender"):
        return path
    candidates = []
    if sys.platform == "darwin":
        candidates = [Path("/Applications/Blender.app/Contents/MacOS/Blender"),
                      Path.home()/"Applications/Blender.app/Contents/MacOS/Blender"]
    elif os.name == "nt":
        for var in ("ProgramFiles","ProgramFiles(x86)"):
            root = os.getenv(var)
            if root:
                candidates.extend(sorted((Path(root)/"Blender Foundation").glob("Blender*/blender.exe"), reverse=True))
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError("Blender не найден. Установите Blender 4.5+ и настройте BLENDER_PATH в .env")


def validate_glb(path):
    with Path(path).open("rb") as f:
        header = f.read(12)
    if len(header) != 12:
        raise ValueError("Повреждённый GLB")
    magic,version,length = struct.unpack("<4sII",header)
    if magic != b"glTF" or version != 2 or length != Path(path).stat().st_size:
        raise ValueError("Неверный заголовок GLB 2.0")


class BlenderRunner:
    def __init__(self, executable="", timeout=240):
        self.executable = executable
        self.timeout = timeout

    def build(self, spec, output):
        if not isinstance(spec,RackSpec):
            raise TypeError("Ожидается RackSpec")
        spec.level_heights()
        self._build(spec.to_dict(),output)

    def build_generated(self, source, output):
        from .generated import compile_scene
        objects=compile_scene(source)
        output=Path(output).resolve()
        output.mkdir(parents=True,exist_ok=True)
        (output/"model.py").write_text(source,encoding="utf-8")
        self._build({"mode":"generated","objects":objects},output)
        for name in ("side.png","top.png","scene_inventory.json"):
            if not (output/name).is_file() or not (output/name).stat().st_size:
                raise RuntimeError(f"Blender не создал {name}")

    def _build(self, scene, output):
        executable = find_blender(self.executable)
        output = Path(output).resolve()
        output.mkdir(parents=True, exist_ok=True)
        script = Path(__file__).with_name("blender_scene.py")
        spec_file = output/"spec.json"
        spec_file.write_text(json.dumps(scene, indent=2), encoding="utf-8")
        for name in ("rack.glb","rack.blend","front.png","angle.png","side.png","top.png","scene_inventory.json"):
            (output/name).unlink(missing_ok=True)
        command = [executable,"-b","--factory-startup","--python-exit-code","1",
                   "--python",str(script),"--",str(spec_file),str(output)]
        log = output/"blender.log"
        with log.open("wb") as f:
            process = subprocess.run(command, stdout=f, stderr=subprocess.STDOUT,
                                     timeout=self.timeout, check=False)
        if process.returncode:
            tail = log.read_bytes()[-3000:].decode("utf-8",errors="replace")
            raise RuntimeError(f"Blender завершился с кодом {process.returncode}:\n{tail}")
        for name in ("rack.glb","rack.blend","front.png","angle.png"):
            file = output/name
            if not file.is_file() or file.stat().st_size == 0:
                raise RuntimeError(f"Blender не создал {name}")
        validate_glb(output/"rack.glb")
