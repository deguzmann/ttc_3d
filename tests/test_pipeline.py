import importlib.util
import tempfile
import unittest
from pathlib import Path

from ttc3d.storage import Store
from ttc3d.pipeline import execute


class FakeRunner:
    def __init__(self):
        self.calls=[]
    def build(self,spec,output):
        self.calls.append(spec)
        if output.exists():
            raise AssertionError("Attempt directory already exists")
        output.mkdir(parents=True)
        for name in ("rack.glb","rack.blend","front.png","angle.png","spec.json"):
            (output/name).write_bytes(b"test artifact")


class FakeModel:
    def __init__(self,status="needs_changes",patch=None):
        self.calls=0
        self.status=status
        self.patch={"beam_color":"#FF0000"} if patch is None else patch
        self.contexts=[]
    def plan(self,context):
        self.contexts.append(context)
        return {"patch":{"bays":3},"summary":"3 секции","assumptions":"Размеры оценочные"}
    def review(self,*args):
        self.calls+=1
        if self.status=="error":
            raise RuntimeError("unavailable")
        return {"status":self.status,"summary":"test","patch":self.patch}


@unittest.skipUnless(importlib.util.find_spec("langgraph"),"LangGraph unavailable")
class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name)
        self.pid=self.store.create_project("Test")

    def test_bounded_repair_and_branch(self):
        model,runner=FakeModel(),FakeRunner()
        vid,seq=execute(self.store,self.pid,None,"create",[],model,runner,max_repairs=1)
        self.assertEqual(seq,1)
        self.assertEqual(len(runner.calls),2)
        row=self.store.versions(self.pid)[0]
        self.assertEqual(row["spec"]["beam_color"],"#FF0000")
        self.assertEqual(len(row["review"]["audit"]),2)
        self.assertFalse(list(Path(self.temp.name).rglob("*.work")))
        child,seq=execute(self.store,self.pid,row,"edit",[],FakeModel("pass",{}),FakeRunner())
        self.assertEqual(seq,2)
        self.assertEqual(self.store.versions(self.pid)[0]["parent_id"],vid)
        self.assertNotEqual(child,vid)
        self.assertTrue((self.store.root/row["path"]/"rack.glb").is_file())

    def test_invalid_auto_patch_is_not_applied(self):
        model,runner=FakeModel(patch={"bays":999}),FakeRunner()
        execute(self.store,self.pid,None,"create",[],model,runner,max_repairs=2)
        self.assertEqual(len(runner.calls),1)
        self.assertEqual(self.store.versions(self.pid)[0]["review"]["status"],"needs_changes")

    def test_review_failure_saves_unverified(self):
        execute(self.store,self.pid,None,"create",[],FakeModel("error"),FakeRunner())
        self.assertEqual(self.store.versions(self.pid)[0]["review"]["status"],"unavailable")
