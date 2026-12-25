import base64
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import uuid

from ttc3d.spec import RackSpec
from ttc3d.storage import Store
from ttc3d.context import make_context, normalize_image
from ttc3d.llm import parse_json
from ttc3d.blender import validate_glb
from ttc3d.viewer import viewer_html


class SpecTests(unittest.TestCase):
    def test_patch_preserves_other_fields(self):
        base=RackSpec()
        changed=base.patch({"bays":3,"levels":5})
        self.assertEqual(changed.bay_width_m,base.bay_width_m)
        self.assertEqual(changed.width_m,6.08)
        self.assertEqual(len(changed.level_heights()),5)
        self.assertEqual(base.bays,2)

    def test_invalid_values(self):
        for patch in ({"bays":True},{"height_m":float("nan")},{"bays":100},
                      {"frame_color":"red"},{"bad":123},{"bracing":"yes"},
                      {"height_m":.5,"levels":12},{"depth_m":.3,"post_m":.2}):
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                RackSpec().patch(patch)

    def test_json_contract(self):
        self.assertEqual(parse_json('```json\n{"patch":{"bays":3}}\n```')["patch"]["bays"],3)
        for text in ("[]","not JSON",'{"x":NaN}'):
            with self.assertRaises(ValueError):
                parse_json(text)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name)
        self.pid=self.store.create_project("Склад")

    def version(self, parent=None, request="build"):
        vid=uuid.uuid4().hex
        folder=self.store.artifact_dir(self.pid,vid)
        folder.mkdir(parents=True)
        for name in ("rack.glb","rack.blend","front.png","angle.png","spec.json"):
            (folder/name).write_bytes(b"fake")
        seq=self.store.save_version(self.pid,vid,parent,RackSpec().to_dict(),{"status":"pass"},request,[],"answer")
        return vid,seq

    def test_deduplication_and_branch_context(self):
        a=self.store.add_photo(self.pid,"a.jpg",b"same")
        b=self.store.add_photo(self.pid,"b.jpg",b"same")
        self.assertEqual(a["id"],b["id"])
        root,_=self.version(request="root")
        left,_=self.version(root,"left")
        right,seq=self.version(root,"right")
        self.assertEqual(seq,3)
        messages=self.store.branch_messages(self.pid,left,3)
        self.assertEqual([x["content"] for x in messages if x["role"]=="user"],["root","left"])
        self.assertEqual(len(self.store.branch_messages(self.pid,right,1)),2)
        self.assertEqual(self.store.branch_messages(self.pid,None),[])
        self.assertEqual(self.store.versions(self.pid)[0]["id"],right)

    def test_missing_artifacts_rejected(self):
        with self.assertRaises(ValueError):
            self.store.save_version(self.pid,uuid.uuid4().hex,None,{},{},"x",[],"x")


class ContextTests(unittest.TestCase):
    def test_bounds_and_only_selected_images(self):
        rows=[{"role":"user","content":"a"*1000} for _ in range(30)]
        blocks=make_context("new",{"spec":RackSpec().to_dict(),"review":{"summary":"s"*1000}},rows,[b"chosen"])
        parsed=json.loads(blocks[0]["text"])
        self.assertLessEqual(sum(len(x["content"]) for x in parsed["recent_branch_messages"]),2200)
        self.assertEqual(len(parsed["previous_review"]["summary"]),800)
        self.assertEqual(len(blocks),2)
        self.assertEqual(base64.b64decode(blocks[1]["image_url"]["url"].split(",")[1]),b"chosen")
        with self.assertRaises(ValueError):
            make_context("x",None,[],[b"photo"]*5)

    @unittest.skipUnless(importlib.util.find_spec("PIL"),"Pillow unavailable")
    def test_image_resize_and_metadata(self):
        from io import BytesIO
        from PIL import Image
        source=BytesIO()
        Image.new("RGB",(1600,800),"red").save(source,format="PNG")
        with Image.open(BytesIO(normalize_image(source.getvalue()))) as image:
            self.assertEqual(image.size,(1280,640))
            self.assertEqual(image.format,"JPEG")
        with self.assertRaises(Exception):
            normalize_image(b"invalid")


class ViewerTests(unittest.TestCase):
    def test_glb_header_and_embedded_viewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.glb"
            raw=struct.pack("<4sII",b"glTF",2,12)
            p.write_bytes(raw)
            validate_glb(p)
            html=viewer_html(p)
            self.assertIn(base64.b64encode(raw).decode(),html)
            self.assertIn('id="viewport"',html)
            self.assertNotIn("https://cdn.jsdelivr.net",html)
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                validate_glb(p)
