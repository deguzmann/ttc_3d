import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from ttc3d.storage import Store
from ttc3d.scene_pipeline import execute_scene
from ttc3d.blender_session import BlenderSession


class MockSession:
    instances=[]
    def __init__(self,root,executable,timeout,parent=None):
        self.root=root
        self.checkpoints={}
        self.count=1 if parent else 0
        self.parent=parent
        self.calls=[]
        self.instances.append(self)
    def get_scene_info(self):
        return {"object_count":self.count,"objects":[]}
    def save_checkpoint(self,name):
        self.checkpoints[name]=self.count
    def restore_checkpoint(self,name):
        self.count=self.checkpoints[name]
    def call(self,tool,args):
        self.calls.append((tool,args))
        if tool=="execute_blender_code":
            if args["code"]=="fail":
                raise RuntimeError("invalid Blender operation")
            self.count+=1
            return {"object_count":self.count,"objects":[]}
        if tool=="get_scene_info":
            return self.get_scene_info()
        raise ValueError(tool)
    def export_model(self,out):
        out.mkdir(parents=True)
        for name in ("rack.glb","rack.blend","front.png","angle.png","scene.blend","session_info.json","model.py"):
            (out/name).write_text("test")
        return out


class Model:
    def __init__(self,fail_repair=False):
        self.calls=0
        self.reviews=0
        self.fail_repair=fail_repair
    def choose_scene_action(self,content):
        self.calls+=1
        if self.fail_repair and self.calls>3:
            return {"tool":"execute_blender_code","args":{"code":"fail"}}
        if self.calls%3==1:
            return {"tool":"get_scene_info","args":{}}
        if self.calls%3==2:
            return {"tool":"execute_blender_code","args":{"code":"import bpy\nbpy.ops.mesh.primitive_uv_sphere_add()"}}
        return {"tool":"done","summary":"done"}
    def analyze_reference(self,*args):
        return "photo"
    def review_generated(self,*args):
        self.reviews+=1
        return {"status":"needs_changes" if self.reviews==1 else "pass","summary":"review"}


class SceneWorkflowTests(unittest.TestCase):
    def test_finalize_skips_done_and_preserves_visual_review_and_repair(self):
        class FastModel(Model):
            def choose_scene_action(self,content):
                self.calls+=1
                return {"tool":"execute_blender_code","args":{"code":"import bpy"},
                        "finalize":True,"summary":"ready"}
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("fast bpy")
            model=FastModel()
            runner=SimpleNamespace(executable="",timeout=5)
            execute_scene(store,pid,None,"build",[],model,runner,max_repairs=1,session_factory=MockSession)
            review=store.versions(pid)[0]["review"]
            self.assertEqual(model.calls,2)  # Same two stages that required six calls in the old workflow.
            self.assertEqual(model.reviews,2)
            self.assertEqual(review["repairs_completed"],1)
            self.assertEqual(review["status"],"pass")
            self.assertEqual([x["model_calls"] for x in review["timings"]["attempts"]],[1,1])
            self.assertTrue(all(x["finalize"] for x in review["tool_audit"]))
            self.assertGreaterEqual(review["timings"]["total_seconds"],0)

    def test_failed_finalize_retries_with_code_without_resending_photos(self):
        class RetryModel(Model):
            def choose_scene_action(self,content):
                self.calls+=1
                self.contents.append(content)
                return {"tool":"execute_blender_code","args":{"code":"fail" if self.calls==1 else "import bpy"},
                        "finalize":True,"summary":"ready"}
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("fast bpy retry")
            photo=store.add_photo(pid,"front.jpg",b"reference")
            model=RetryModel()
            model.contents=[]
            runner=SimpleNamespace(executable="",timeout=5)
            execute_scene(store,pid,None,"build",[photo],model,runner,session_factory=MockSession)
            review=store.versions(pid)[0]["review"]
            self.assertEqual(model.calls,2)
            self.assertEqual(model.reviews,1)
            self.assertEqual([sum(b["type"]=="image_url" for b in c) for c in model.contents],[1,0])
            self.assertEqual(json.loads(model.contents[1][0]["text"])["failed_code"],"fail")
            self.assertEqual(review["tool_audit"][0]["status"],"error")
            self.assertTrue(review["tool_audit"][1]["finalize"])

    def test_agent_tools_and_version_from_scene(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("bpy test")
            model=Model()
            runner=SimpleNamespace(executable="",timeout=5)
            vid,seq=execute_scene(store,pid,None,"build",[],model,runner,max_repairs=1,session_factory=MockSession)
            row=store.versions(pid)[0]
            self.assertEqual(seq,1)
            self.assertEqual(row["spec"],{"mode":"bpy","object_count":2})
            self.assertEqual(row["review"]["repairs_completed"],1)
            self.assertEqual(row["review"]["status"],"pass")
            self.assertEqual(model.calls,6)
            self.assertTrue((store.artifact_dir(pid,vid)/"scene.blend").is_file())
            execute_scene(store,pid,row,"edit",[],Model(),runner,session_factory=MockSession)
            self.assertEqual(MockSession.instances[-1].parent,store.artifact_dir(pid,vid))
            self.assertEqual(store.versions(pid)[0]["parent_id"],vid)
            self.assertFalse(list(Path(temp).rglob("*.work")))

    def test_failed_repair_rolls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("bpy test")
            runner=SimpleNamespace(executable="",timeout=5)
            execute_scene(store,pid,None,"build",[],Model(True),runner,max_repairs=1,session_factory=MockSession)
            row=store.versions(pid)[0]
            self.assertTrue(row["review"]["repair_failed"])
            self.assertEqual(row["spec"]["object_count"],1)
            self.assertEqual(row["review"]["repairs_completed"],0)

    def test_bpy_review_batches_no_more_than_four_images(self):
        import json
        from PIL import Image
        from ttc3d.llm import VisionModel
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            for view in ("front","side","back","angle","top"):
                Image.new("RGB",(10,10),"white").save(out/(view+".png"))
            (out/"scene_inventory.json").write_text(json.dumps({"mesh_count":3,"dimensions_m":[1,1,1]}))
            m=VisionModel.__new__(VisionModel)
            batches=[]
            def ask(system,content):
                batches.append(sum(b["type"]=="image_url" for b in content))
                return {"status":"needs_changes" if len(batches)==2 else "pass","summary":"review"}
            m.ask=ask
            result=m.review_bpy("build",[b"img"]*4,["front","side","back","opposite_side"],out,"observations")
            self.assertEqual(batches,[4,4])
            self.assertEqual(result["status"],"needs_changes")

    def test_dispatch_strict_arguments(self):
        session=BlenderSession.__new__(BlenderSession)
        session.info={"object_count":1}
        self.assertEqual(session.call("get_scene_info",{}),session.info)
        for tool,args in (("open",{}),("get_scene_info",{"file":".env"}),("execute_blender_code",{})):
            with self.assertRaises(ValueError):
                session.call(tool,args)


if __name__=="__main__":
    unittest.main()
