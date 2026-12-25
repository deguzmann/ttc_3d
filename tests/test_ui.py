"""Streamlit smoke test, no network, no Blender."""
import importlib.util
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import uuid
from ttc3d.storage import Store
from ttc3d.spec import RackSpec


@unittest.skipUnless(importlib.util.find_spec("streamlit") and importlib.util.find_spec("dotenv"),"Streamlit/dotenv unavailable")
class UITests(unittest.TestCase):
    def test_object_dropdown_dispatch_and_saved_category(self):
        from streamlit.testing.v1 import AppTest
        from PIL import Image
        from ttc3d.components import apply_patch
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"TTC_DATA_DIR":tmp}):
            store=Store(tmp)
            pid=store.create_project("Студия")
            app=Path(__file__).resolve().parents[1]/"app.py"
            at=AppTest.from_file(str(app),default_timeout=15).run()
            at.selectbox(key=f"object-type-{pid}-new").set_value("studio").run()
            self.assertFalse(at.exception)
            self.assertEqual(at.selectbox(key=f"generation-profile-{pid}-new").value,"compact")
            self.assertFalse(any(x.label=="Разрешаю выполнение доверенного Python-кода" for x in at.checkbox))
            self.assertTrue(any("студию" in x.value for x in at.markdown))
            def build(store,pid,base,request,photos,model,runner,**kwargs):
                vid=uuid.uuid4().hex
                folder=store.artifact_dir(pid,vid)
                folder.mkdir(parents=True)
                description=apply_patch(None,{"room":{"size":[8,12,3.5]}},"studio")
                spec={"mode":"bpy","object_count":4,"object_type":kwargs["object_type"],
                      "generation_profile":kwargs["generation_profile"],"scene_description":description}
                for name in ("rack.glb","rack.blend","spec.json","model.py","scene.blend","session_info.json","scene_description.json"):
                    (folder/name).write_text("test")
                for name in ("front.png","angle.png"):
                    Image.new("RGB",(16,16)).save(folder/name)
                seq=store.save_version(pid,vid,None,spec,{"status":"pass","summary":"OK"},request,[],"ready")
                return vid,seq
            with patch("ttc3d.llm.VisionModel",return_value=object()), patch("ttc3d.scene_pipeline.execute_scene",side_effect=build) as workflow:
                at.text_area[0].set_value("Студия 8 на 12 метров")
                next(x for x in at.button if x.label=="Построить модель").click().run()
            self.assertFalse(at.exception)
            self.assertEqual(workflow.call_args.kwargs["object_type"],"studio")
            self.assertEqual(workflow.call_args.kwargs["generation_profile"],"compact")
            vid=store.versions(pid)[0]["id"]
            self.assertEqual(at.selectbox(key=f"object-type-{pid}-{vid}").value,"studio")
            self.assertTrue(at.selectbox(key=f"object-type-{pid}-{vid}").disabled)
            self.assertTrue(any(x.label=="Описание сцены" for x in at.tabs))
            at.selectbox(key=f"version-{pid}").set_value("new").run()
            at.selectbox(key=f"object-type-{pid}-new").set_value("product").run()
            self.assertTrue(any(x.label=="Разрешаю выполнение доверенного Python-кода" for x in at.checkbox))

    def test_create_project_and_navigate_version(self):
        from streamlit.testing.v1 import AppTest
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"TTC_DATA_DIR":tmp}):
            app=Path(__file__).resolve().parents[1]/"app.py"
            at=AppTest.from_file(str(app),default_timeout=15).run()
            self.assertFalse(at.exception)
            at.text_input[0].set_value("Демо")
            next(x for x in at.button if x.label=="Создать проект").click().run()
            self.assertFalse(at.exception)
            store=Store(tmp)
            pid=store.projects()[0]["id"]
            vid=uuid.uuid4().hex
            folder=store.artifact_dir(pid,vid)
            folder.mkdir(parents=True)
            for name in ("rack.glb","rack.blend","spec.json"):
                (folder/name).write_bytes(b"fake")
            for name in ("front.png","angle.png"):
                Image.new("RGB",(64,64)).save(folder/name)
            store.save_version(pid,vid,None,RackSpec().to_dict(),{"status":"pass","summary":"OK"},"setup",[],"answer")
            at.run()
            at.selectbox(key=f"version-{pid}").set_value(vid).run()
            self.assertFalse(at.exception)
            self.assertEqual(at.selectbox(key=f"version-{pid}").value,vid)
            self.assertEqual(len(at.metric),4)
            self.assertTrue(any(x.label=="Создать новую версию" for x in at.button))

    def test_generated_version_displays_source(self):
        from streamlit.testing.v1 import AppTest
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"TTC_DATA_DIR":tmp}):
            store=Store(tmp)
            pid=store.create_project("Генеративный")
            vid=uuid.uuid4().hex
            folder=store.artifact_dir(pid,vid)
            folder.mkdir(parents=True)
            for name in ("rack.glb","rack.blend","spec.json"):
                (folder/name).write_bytes(b"fake")
            code='box("post",(0,0,1),(1,1,2),"#FFFFFF")'
            (folder/"model.py").write_text(code,encoding="utf-8")
            for name in ("front.png","angle.png"):
                Image.new("RGB",(64,64)).save(folder/name)
            store.save_version(pid,vid,None,{"mode":"generated","object_count":1},{"status":"pass","summary":"OK"},"setup",[],"answer")
            app=Path(__file__).resolve().parents[1]/"app.py"
            at=AppTest.from_file(str(app),default_timeout=15).run()
            self.assertFalse(at.exception)
            self.assertEqual(at.selectbox(key=f"version-{pid}").value,vid)
            self.assertEqual(len(at.metric),1)
            self.assertTrue(any(x.value==code for x in at.code))
            self.assertEqual(at.radio[0].value,"Генеративное (Python)")
