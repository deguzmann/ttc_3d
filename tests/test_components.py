import copy
import json
import tempfile
from pathlib import Path
import unittest

from ttc3d.components import apply_patch, build_source, mesh_budget
from ttc3d.llm import VisionModel


STUDIO_PATCH = {
    "room": {"size": [8, 12, 3.5]},
    "upsert": [
        {"id": "desk", "kind": "desk", "position": [0, 2, .4], "size": [1.8, .8, .8]},
        {"id": "panels", "kind": "panel_array", "position": [-3.9, -4, 1.8],
         "size": [.12, .6, 1.2], "count": 8, "axis": "y", "spacing": 1.1},
    ],
}


class ComponentTests(unittest.TestCase):
    def test_partial_patch_preserves_room_components_and_input(self):
        base = apply_patch(None, STUDIO_PATCH, "studio")
        original = copy.deepcopy(base)
        edited = apply_patch(base, {"room": {"floor_color": "#aabbcc"},
                                    "upsert": [{"id": "desk", "position": [1, 2, .4]}]}, "studio")
        self.assertEqual(base, original)
        self.assertEqual(edited["room"]["size"], [8, 12, 3.5])
        self.assertEqual(edited["room"]["floor_color"], "#AABBCC")
        self.assertEqual(edited["components"][0]["size"], [1.8, .8, .8])
        self.assertEqual(edited["components"][1], base["components"][1])
        deleted = apply_patch(edited, {"remove": ["panels"]}, "studio")
        self.assertEqual([x["id"] for x in deleted["components"]], ["desk"])
        source = build_source(edited)
        compile(source, "model.py", "exec")
        self.assertNotIn("sys.path", source)  # Exported source embeds the builder.

    def test_rack_parameters_merge_and_derive_dimensions(self):
        base = apply_patch(None, {"upsert": [{"id": "rack", "kind": "rack",
                            "position": [0, 0, 1.5], "rack": {"bays": 3, "levels": 4}}]}, "rack")
        edited = apply_patch(base, {"upsert": [{"id": "rack", "rack": {"levels": 5}}]}, "rack")
        item = edited["components"][0]
        self.assertEqual(item["rack"]["bays"], 3)
        self.assertEqual(item["rack"]["levels"], 5)
        self.assertEqual(item["size"], [6.08, .9, 3])
        self.assertEqual(mesh_budget(item), 4*7 + 3*5*3)

    def test_bad_patches_are_rejected_without_mutation(self):
        base = apply_patch(None, STUDIO_PATCH, "studio")
        original = copy.deepcopy(base)
        patches = [
            {"source": "import os"}, {"remove": ["missing"]},
            {"upsert": [{"id": "desk"}, {"id": "desk"}]},
            {"remove": ["desk"], "upsert": [{"id": "desk"}]},
            {"upsert": [{"id": "desk", "kind": []}]},
            {"upsert": [{"id": "desk", "size": [1, 1, float("nan")]}]},
            {"upsert": [{"id": "desk", "position": [0, 0, 0]}]},
            {"upsert": [{"id": "desk", "color": "__import__('os')"}]},
            {"upsert": [{"id": "panels", "count": True}]},
            {"upsert": [{"id": "panels", "spacing": .1}]},
            {"upsert": [{"id": "panels", "count": 101}]},
            {"room": {"open_front": "yes"}}, {"room": None},
        ]
        for patch in patches:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                apply_patch(base, patch, "studio")
            self.assertEqual(base, original)

    def test_budget_and_category_constraints(self):
        with self.assertRaises(ValueError):
            apply_patch(None, {"room": {}}, "studio")
        with self.assertRaises(ValueError):
            apply_patch(None, STUDIO_PATCH, "rack")
        with self.assertRaises(ValueError):
            apply_patch(None, STUDIO_PATCH, "studio", component_limit=1)
        huge = {"upsert": [{"id": f"rack{i}", "kind": "rack", "position": [0, 0, 6],
                  "rack": {"bays": 20, "levels": 12, "height_m": 12}} for i in range(2)]}
        with self.assertRaisesRegex(ValueError, "1600"):
            apply_patch(None, huge, "rack")

    def test_model_receives_category_schema_and_compact_budget(self):
        model = VisionModel.__new__(VisionModel)
        calls = []
        def ask(system, content, **kwargs):
            calls.append((system, content, kwargs))
            return {"patch": STUDIO_PATCH, "summary": "studio", "assumptions": "estimated"}
        model.ask = ask
        result = model.plan_components([], "studio", "compact")
        self.assertEqual(result["patch"], STUDIO_PATCH)
        self.assertIn("Помещение / студия", calls[0][0])
        self.assertIn("Не пиши Python", calls[0][0])
        self.assertEqual(calls[0][2]["max_tokens"], 6000)
        model.choose_scene_action([], "product", "compact")
        self.assertIn("силуэт", calls[1][0])
        self.assertNotIn("не студию", calls[1][0])
        self.assertEqual(calls[1][2]["max_tokens"], 6000)

    def test_ask_binds_budget_without_mutating_client(self):
        from types import SimpleNamespace
        class Client:
            def bind(self, **kwargs):
                self.bound = kwargs
                return self
            def invoke(self, messages):
                self.messages = messages
                return SimpleNamespace(content='{"patch":{}}')
        model = VisionModel.__new__(VisionModel)
        model.client = Client()
        self.assertEqual(model.ask("system", [], max_tokens=6000), {"patch": {}})
        self.assertEqual(model.client.bound, {"max_tokens": 6000})

    def test_component_review_uses_useful_views_and_bounded_batches(self):
        from PIL import Image
        model = VisionModel.__new__(VisionModel)
        calls = []
        def ask(system, content, **kwargs):
            calls.append((system,content,kwargs))
            return {"status":"pass", "summary":"OK"}
        model.ask = ask
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            for view in ("front", "top"):
                Image.new("RGB",(16,16)).save(out/(view+".png"))
            (out/"scene_inventory.json").write_text(json.dumps({"mesh_count":4,"dimensions_m":[8,12,3.5],"groups":[]}))
            desc = apply_patch(None,STUDIO_PATCH,"studio")
            result = model.review_components("studio",[b"ref"]*4,["a","b","c","d"],out,"photo",desc,"compact")
            self.assertEqual(result["status"],"pass")
            self.assertEqual([sum(b["type"]=="image_url" for b in c[1]) for c in calls],[4,4])
            self.assertIn("не поддерживаются",calls[0][0])
            self.assertEqual(calls[0][2],{"max_tokens":1600})
            calls.clear()
            model.review_components("studio",[],[],out,"",desc,"compact")
            self.assertEqual(sum(b["type"]=="image_url" for b in calls[0][1]),2)


if __name__ == "__main__":
    unittest.main()
