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
    def test_components_save_edit_cache_and_inherit_category(self):
        class ComponentModel(Model):
            analyses=0
            def analyze_reference(self,*args):
                self.analyses+=1
                return "same photo analysis"
            def choose_scene_action(self,*args):
                raise AssertionError("Structured scenes must not request Python from the LLM")
            def plan_components(self,content,object_type,profile):
                self.calls+=1
                self.last=json.loads(content[0]["text"])
                self.options=(object_type,profile)
                patch={"room":{"size":[8,12,3.5]},"upsert":[
                    {"id":"desk","kind":"desk","position":[0,0,.4],"size":[2,1,.8]}]}
                if self.last["scene_description"]:
                    patch={"upsert":[{"id":"desk","color":"#FF0000"}]}
                return {"patch":patch,"summary":"ready","assumptions":"estimated"}
            def review_generated(self,*args):
                return {"status":"pass","summary":"OK"}
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("studio")
            photo=store.add_photo(pid,"room.jpg",b"photo")
            model=ComponentModel()
            runner=SimpleNamespace(executable="",timeout=5)
            vid,_=execute_scene(store,pid,None,"build",[photo],model,runner,session_factory=MockSession,
                                object_type="studio",generation_profile="compact")
            base=store.versions(pid)[0]
            self.assertEqual(base["spec"]["object_type"],"studio")
            self.assertTrue((store.artifact_dir(pid,vid)/"scene_description.json").is_file())
            execute_scene(store,pid,base,"red desk",[photo],model,runner,session_factory=MockSession)
            edited=store.versions(pid)[0]
            self.assertEqual(model.analyses,1)
            self.assertTrue(edited["review"]["timings"]["reference_analysis_cached"])
            self.assertEqual(model.calls,2)
            self.assertEqual(model.options,("studio","compact"))
            self.assertEqual(edited["spec"]["scene_description"]["room"],base["spec"]["scene_description"]["room"])
            self.assertEqual(edited["spec"]["scene_description"]["components"][0]["color"],"#FF0000")
            self.assertEqual(edited["review"]["assumptions"],"estimated")
            self.assertNotIn("scene_description",model.last["base_spec"])
            self.assertEqual(edited["review"]["timings"]["attempts"][0]["model_calls"],1)
            with self.assertRaises(ValueError):
                execute_scene(store,pid,base,"change type",[],model,runner,object_type="product")

    def test_component_validation_retries_without_photos(self):
        class ComponentModel(Model):
            contents=[]
            def plan_components(self,content,*args):
                self.calls+=1
                self.contents.append(content)
                return {"patch":{"room":{"size":[8,12,3.5] if self.calls>1 else [0,12,3.5]}},
                        "summary":"room","assumptions":""}
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("studio retry")
            photo=store.add_photo(pid,"room.jpg",b"photo")
            model=ComponentModel()
            execute_scene(store,pid,None,"build",[photo],model,SimpleNamespace(executable="",timeout=5),
                          session_factory=MockSession,object_type="studio")
            self.assertEqual(model.calls,2)
            self.assertEqual([sum(b["type"]=="image_url" for b in c) for c in model.contents],[1,0])
            self.assertIn("validation_error",json.loads(model.contents[1][0]["text"]))
            self.assertEqual(len(MockSession.instances[-1].calls),1)

    def test_component_repair_rolls_back_description_and_geometry(self):
        class ComponentModel(Model):
            def plan_components(self,content,*args):
                self.calls+=1
                patch={"room":{"size":[8,12,3.5]}} if self.calls==1 else {"room":{"size":[-1,12,3.5]}}
                return {"patch":patch,"summary":"room","assumptions":"original"}
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            pid=store.create_project("studio rollback")
            model=ComponentModel()
            execute_scene(store,pid,None,"build",[],model,SimpleNamespace(executable="",timeout=5),max_repairs=1,
                          session_factory=MockSession,object_type="studio")
            row=store.versions(pid)[0]
            self.assertEqual(model.calls,3)
            self.assertTrue(row["review"]["repair_failed"])
            self.assertEqual(row["spec"]["scene_description"]["room"]["size"],[8,12,3.5])
            self.assertEqual(row["spec"]["object_count"],1)
            self.assertEqual(row["review"]["repairs_completed"],0)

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
