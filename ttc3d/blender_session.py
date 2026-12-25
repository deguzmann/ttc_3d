"""Local file-backed Blender scene session. No listening socket required."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from .blender import find_blender, validate_glb

TOOLS = {
    "execute_blender_code": {"code":"Full Python source using bpy; edit current scene, don't reset unless starting over."},
    "get_scene_info": {},
    "get_object_info": {"name":"Exact object name"},
    "render_scene": {"view":"angle|front|side|back|top"},
    "get_blender_docs": {"symbol":"bpy.ops.mesh.primitive_uv_sphere_add or bpy.types.BevelModifier"},
    "save_checkpoint": {"name":"Short checkpoint name"},
    "restore_checkpoint": {"name":"Existing checkpoint name"},
    "export_model": {},
}
VIEWS=("angle","front","side","back","top")
MAX_CODE=64000


class BlenderSession:
    def __init__(self, root, executable="", timeout=240, parent=None):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.executable=find_blender(executable)
        self.timeout=timeout
        self.current=self.root/"current.blend"
        self.info={"object_count":0,"objects":[]}
        self.checkpoints={}
        self.counter=0
        self.sources=[]
        if parent:
            parent=Path(parent)
            shutil.copyfile(parent/"scene.blend",self.current)
            self.info=json.loads((parent/"session_info.json").read_text(encoding="utf-8"))

    def _run(self, op, **kwargs):
        self.counter+=1
        taskdir=self.root/f"call-{self.counter}"
        taskdir.mkdir()
        task={"op":op,"result":str(taskdir/"result.json"),**kwargs}
        if self.current.is_file(): task["input"]=str(self.current)
        taskfile=taskdir/"task.json"
        taskfile.write_text(json.dumps(task),encoding="utf-8")
        # Do not deliberately pass API credentials to the Blender process. This is NOT isolation.
        env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ("API_KEY","TOKEN","SECRET","PASSWORD"))}
        worker=Path(__file__).with_name("blender_worker.py")
        command=[self.executable,"-b","--factory-startup","--disable-autoexec","--python-exit-code","1",
                 "--python",str(worker),"--",str(taskfile)]
        log=taskdir/"blender.log"
        with log.open("wb") as f:
            p=subprocess.run(command,cwd=taskdir,env=env,stdout=f,stderr=subprocess.STDOUT,
                             timeout=self.timeout,check=False)
        if p.returncode or not (taskdir/"result.json").is_file():
            raise RuntimeError("Blender: "+log.read_bytes()[-2500:].decode("utf-8",errors="replace"))
        return json.loads((taskdir/"result.json").read_text(encoding="utf-8"))

    def execute_blender_code(self, code):
        if not isinstance(code,str) or not code.strip() or len(code)>MAX_CODE:
            raise ValueError(f"Python: 1–{MAX_CODE} characters")
        compile(code,"<generated bpy>","exec")
        source=self.root/f"source-{self.counter+1}.py"
        source.write_text(code,encoding="utf-8")
        candidate=self.root/f"candidate-{self.counter+1}.blend"
        info=self._run("execute",source=str(source),output=str(candidate))
        if not candidate.is_file() or not candidate.stat().st_size:
            raise RuntimeError("Missing Blender checkpoint")
        candidate.replace(self.current)
        self.info=info
        self.sources.append(code)
        return info

    def get_scene_info(self):
        return self.info

    def get_object_info(self,name):
        if not isinstance(name,str) or len(name)>200: raise ValueError("Invalid object name")
        return self._run("object",name=name)

    def get_blender_docs(self,symbol):
        if not isinstance(symbol,str) or len(symbol)>160: raise ValueError("Invalid symbol")
        return self._run("docs",symbol=symbol)

    def save_checkpoint(self,name):
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name):
            raise ValueError("Checkpoint name: A-Z, a-z, 0-9, _, -")
        if not self.current.is_file(): raise ValueError("No scene yet")
        if name in self.checkpoints: raise ValueError("Checkpoint already exists")
        path=self.root/f"checkpoint-{name}.blend"
        shutil.copyfile(self.current,path)
        self.checkpoints[name]=(path,json.loads(json.dumps(self.info)),list(self.sources))
        return {"checkpoint":name}

    def restore_checkpoint(self,name):
        if name not in self.checkpoints: raise ValueError("Unknown checkpoint")
        path,info,sources=self.checkpoints[name]
        shutil.copyfile(path,self.current)
        self.info=info
        self.sources=list(sources)
        return info

    def render_scene(self,view):
        if view not in VIEWS or not self.info["object_count"]: raise ValueError("Invalid view or empty scene")
        out=self.root/f"preview-{self.counter+1}"
        out.mkdir()
        self._run("render",output=str(out),views=[view],export=False)
        return out/(view+".png")

    def export_model(self,out=None):
        if not self.info["object_count"]: raise ValueError("No geometry")
        out=Path(out) if out is not None else self.root/f"export-{self.counter+1}"
        out.mkdir(parents=True,exist_ok=False)
        self._run("render",output=str(out),views=list(VIEWS),export=True)
        validate_glb(out/"rack.glb")
        for file in ("rack.blend","angle.png","front.png","side.png","top.png","back.png","scene_inventory.json"):
            if not (out/file).is_file(): raise RuntimeError("Missing "+file)
        shutil.copyfile(self.current,out/"scene.blend")
        (out/"session_info.json").write_text(json.dumps(self.info,ensure_ascii=False),encoding="utf-8")
        # Source log is not a standalone script for a child of an existing scene.
        (out/"model.py").write_text("\n\n# --- next edit ---\n\n".join(self.sources),encoding="utf-8")
        return out

    def call(self, tool, args):
        if tool not in TOOLS or not isinstance(args,dict) or set(args)!=set(TOOLS[tool]):
            raise ValueError("Unknown tool or invalid arguments")
        return getattr(self,tool)(**args)
