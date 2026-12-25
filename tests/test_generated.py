import json
import tempfile
import unittest
from pathlib import Path
from ttc3d.generated import compile_scene
from ttc3d.generated_pipeline import execute_generated
from ttc3d.storage import Store

SOURCE = """gray = "#808080"
for x in [-1,1]:
    for y in [-0.4,0.4]:
        box("post",(x,y,1.5),(0.06,0.06,3),gray)
for z in [1.5,2.65]:
    for y in [-0.4,0.4]:
        box("beam",(0,y,z),(1.94,0.06,0.1),"#C84A20")
"""
EDITED = SOURCE.replace("1.5,2.65","1.4,2.65")


class CompilerTests(unittest.TestCase):
    def test_independent_heights(self):
        objects=compile_scene(SOURCE)
        self.assertEqual(len(objects),8)
        self.assertEqual([o["data"][0][2] for o in objects if o["name"]=="beam"],[1.5,1.5,2.65,2.65])

    def test_different_geometry(self):
        code='cylinder("pipe",(0,0,0),(0,0,1),0.1,"#333333")\nmesh("triangle",[(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],"#ABCDEF")'
        self.assertEqual([x["kind"] for x in compile_scene(code)],["cylinder","mesh"])

    def test_untrusted_code_blocked(self):
        for invalid in ['import os','open(".env")','x=().__class__','while True: pass',
                        'x=[1]*10000000','for i in range(10000000): pass',
                        'box("bad",(0,0,0),(-1,1,1),"#FFFFFF")',
                        'box("bad",(0,0,0),(1,1,1),"red")']:
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                compile_scene(invalid)

    def test_conditional_expression(self):
        source='for i in range(5):\n    y = -1 if i % 2 == 0 else 1\n    box("x",(0,y,1),(1,1,1),"#ABCDEF")'
        self.assertEqual([o["data"][0][1] for o in compile_scene(source)],[-1,1,-1,1,-1])

    def test_resource_limit(self):
        with self.assertRaises(ValueError):
            compile_scene('for x in range(1600):\n    for y in range(2):\n        box("a",(0,0,0),(1,1,1),"#FFFFFF")')


class FakeRunner:
    def build_generated(self,source,output):
        output.mkdir(parents=True)
        (output/"model.py").write_text(source,encoding="utf-8")
        for name in ("rack.glb","rack.blend","front.png","angle.png","spec.json"):
            (output/name).write_bytes(b"test")


class FakeModel:
    def __init__(self, first=SOURCE):
        self.first=first
        self.contexts=[]
        self.reviews=0
        self.analyzes=0

    def analyze_reference(self,photos,names):
        self.analyzes+=1
        return "observed rack"

    def plan_generated(self,context):
        self.contexts.append(json.loads(context[0]["text"]))
        source=EDITED if "review_feedback" in self.contexts[-1] else (self.first if len(self.contexts)==1 else SOURCE)
        return {"source":source,"summary":"built","assumptions":"approx"}

    def review_generated(self,request,photos,output,observations):
        self.reviews+=1
        return {"status":"needs_changes" if self.reviews==1 else "pass","summary":"reviewed"}


class GeneratedWorkflowTests(unittest.TestCase):
    def test_review_and_branch_context(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            model=FakeModel()
            vid,seq=execute_generated(store,pid,None,"build",[],model,FakeRunner(),max_repairs=1)
            self.assertEqual(seq,1)
            row=store.versions(pid)[0]
            self.assertEqual(row["spec"],{"mode":"generated","object_count":8})
            self.assertEqual((store.root/row["path"]/"model.py").read_text(),EDITED)
            self.assertEqual(len(row["review"]["audit"]),2)
            self.assertEqual(model.contexts[1]["review_feedback"],"reviewed")
            self.assertEqual(model.contexts[1]["base_source"],SOURCE)
            self.assertTrue((store.root/row["path"]/"attempt-0.py").is_file())
            child=FakeModel()
            execute_generated(store,pid,row,"edit",[],child,FakeRunner(),history_turns=0)
            self.assertEqual(child.contexts[0]["base_source"],EDITED)
            self.assertEqual(child.contexts[0]["recent_branch_messages"],[])
            self.assertEqual(store.versions(pid)[0]["parent_id"],vid)
            self.assertFalse(list(Path(directory).rglob("*.work")))

    def test_invalid_code_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            model=FakeModel("import os")
            execute_generated(store,pid,None,"build",[],model,FakeRunner())
            self.assertEqual(len(model.contexts),2)
            self.assertIn("validation_error",model.contexts[1])

    def test_analysis_reused_for_same_photo(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            photo=store.add_photo(pid,"reference.jpg",b"test")
            first=FakeModel()
            execute_generated(store,pid,None,"build",[photo],first,FakeRunner())
            self.assertEqual(first.analyzes,1)
            row=store.versions(pid)[0]
            second=FakeModel()
            execute_generated(store,pid,row,"edit",[photo],second,FakeRunner())
            self.assertEqual(second.analyzes,0)
            self.assertEqual(second.contexts[0]["observations"],"observed rack")

    def test_failed_repair_saves_last_working_model(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            class FailingRunner(FakeRunner):
                def build_generated(self,source,output):
                    if source==EDITED:
                        raise RuntimeError("render failed")
                    super().build_generated(source,output)
            execute_generated(store,pid,None,"build",[],FakeModel(),FailingRunner(),max_repairs=1)
            row=store.versions(pid)[0]
            self.assertTrue(row["review"]["repair_failed"])
            self.assertEqual((store.root/row["path"]/"model.py").read_text(),SOURCE)

    def test_reviewer_gets_factual_inventory_and_labeled_views(self):
        from PIL import Image
        from ttc3d.llm import VisionModel
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)
            for name in ("front.png","angle.png","side.png","top.png"):
                Image.new("RGB",(16,16),"white").save(out/name)
            (out/"scene_inventory.json").write_text(json.dumps({
                "mesh_count":10,"dimensions_m":[2.7,1.1,5.5],
                "groups":[{"name":"diag","kind":"beam","count":10,"z_min":.2,"z_max":5.2}]
            }))
            model=VisionModel.__new__(VisionModel)
            captured=[]
            def ask(system,content):
                captured.extend(content)
                return {"status":"needs_changes","summary":"Add ties"}
            model.ask=ask
            self.assertEqual(model.review_generated("rack",[],out,"5 braces per side")["summary"],"Add ties")
            payload=json.loads(captured[0]["text"])
            self.assertEqual(payload["actual_blender_inventory"]["mesh_count"],10)
            self.assertNotIn("source",payload)
            self.assertEqual(sum(block["type"]=="image_url" for block in captured),4)
            self.assertTrue(any("боковой" in block.get("text","") for block in captured))

    def test_two_repairs_and_retry_invalid_correction(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            class Twice(FakeModel):
                def plan_generated(self,context):
                    data=json.loads(context[0]["text"])
                    self.contexts.append(data)
                    if len(self.contexts)==1:
                        source=SOURCE
                    elif len(self.contexts)==2:
                        source="import os"
                    elif len(self.contexts)==3:
                        source=EDITED
                    else:
                        source=EDITED.replace("1.4,2.65","1.3,2.65")
                    return {"source":source,"summary":"built","assumptions":"approx"}
                def review_generated(self,*args):
                    self.reviews+=1
                    return {"status":"needs_changes","summary":"reviewed"}
            model=Twice()
            execute_generated(store,pid,None,"build",[],model,FakeRunner(),max_repairs=2)
            review=store.versions(pid)[0]["review"]
            self.assertEqual(model.reviews,3)
            self.assertEqual(review["repairs_completed"],2)
            self.assertEqual(review["stop_reason"],"limit_reached")
            self.assertIn("validation_error",model.contexts[2])

    def test_invalid_correction_records_precise_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(directory)
            pid=store.create_project("Test")
            class Invalid(FakeModel):
                def plan_generated(self,context):
                    self.contexts.append(json.loads(context[0]["text"]))
                    return {"source":SOURCE if len(self.contexts)==1 else "import os","summary":"built","assumptions":"approx"}
            execute_generated(store,pid,None,"build",[],Invalid(),FakeRunner(),max_repairs=2)
            review=store.versions(pid)[0]["review"]
            self.assertEqual(review["stop_reason"],"repair_failed")
            self.assertIn("Import",review["audit"][-1]["detail"])
            self.assertEqual(review["repairs_completed"],0)
