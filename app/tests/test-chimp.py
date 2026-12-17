#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the public command, including the PNG and XCF paths in GIMP."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "chimp"
CARD = ROOT / "examples/card.json"


class Command(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="chimp test ")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def call(self, *args, plan=None, status=0):
        data = json.dumps(plan) if isinstance(plan, dict) else plan
        proc = subprocess.run([sys.executable, str(CLI), *args],
                              input=data or "", cwd=self.work, text=True,
                              capture_output=True, check=False)
        self.assertEqual(proc.returncode, status, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)


class Contract(Command):
    def test_discovery_without_editor(self):
        old = os.environ.get("CHIMP_GIMP")
        os.environ["CHIMP_GIMP"] = "missing-editor"
        try:
            schema = self.call("schema")
            self.assertEqual(schema["properties"]["version"]["const"], 1)
            self.assertTrue(self.call("validate", CARD)["ok"])
            failure = self.call("run", CARD, status=1)
            self.assertEqual(failure["error"]["code"], "no_editor")
            self.assertEqual(list(self.work.iterdir()), [])
        finally:
            if old is None:
                del os.environ["CHIMP_GIMP"]
            else:
                os.environ["CHIMP_GIMP"] = old

    def test_bad_input(self):
        card = json.loads(CARD.read_text())
        for value in [
            "{", '{"version": 1, "version": 2}', [], None,
            {**card, "version": True}, {**card, "source": False},
            {**card, "outputs": []}, {**card, "outputs": ["wrong.txt"]},
            {**card, "outputs": ["x.png", "x.png"]},
            {**card, "unknown": 1},
            {**card, "steps": [{"op": "unknown"}]},
            {**card, "steps": [{"op": "layer", "target": 1}]},
            {**card, "steps": [{"op": "layer", "target": 1, "opacity": 101}]},
            {**card, "steps": [{"op": "scale", "width": 0, "height": 1}]},
            {**card, "steps": [{"op": "scale", "width": True, "height": 1}]},
        ]:
            with self.subTest(value=value):
                result = self.call("run", plan=value if isinstance(value, str) else json.dumps(value),
                                   status=2)
                self.assertFalse(result["ok"])
                self.assertEqual(result["error"]["code"], "invalid_plan")
        self.assertEqual(list(self.work.iterdir()), [])

    def test_no_overwrite(self):
        existing = self.work / "card.png"
        existing.write_bytes(b"keep")
        result = self.call("run", CARD, status=1)
        self.assertEqual(result["error"]["code"], "output_exists")
        self.assertEqual(existing.read_bytes(), b"keep")
        self.assertEqual(list(self.work.iterdir()), [existing])

    def test_missing_input(self):
        result = self.call("inspect", "missing.xcf", status=1)
        self.assertEqual(result["error"]["code"], "missing_input")


def title_pixels(path):
    # PyGObject ships with the editor build. A standalone checkout on
    # macOS can also use Pillow from the host Python installation.
    try:
        from PIL import Image
    except ImportError:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        image = GdkPixbuf.Pixbuf.new_from_file(str(path))
        data = image.get_pixels()
        for y in range(133, 275):
            for x in range(48, 460):
                i = y * image.get_rowstride() + x * image.get_n_channels()
                yield tuple(data[i:i + 3])
    else:
        with Image.open(path) as image:
            yield from image.convert("RGB").crop((48, 133, 460, 275)).getdata()


class Editor(Command):
    def test_editable_handoff(self):
        created = self.call("run", CARD)
        self.assertEqual(created["outputs"], ["card.xcf", "card.png"])
        self.assertIn((255, 244, 220), title_pixels(self.work / "card.png"))
        saved = self.call("inspect", "card.xcf")["image"]
        self.assertEqual(saved, created["image"])
        title = next(item for item in saved["layers"] if item["name"] == "Title")
        self.assertEqual(title["text"], "Chimp")
        literal = "A person's \"draft\" — λ"
        revision = {
            "version": 1, "source": "card.xcf",
            "steps": [
                {"op": "layer", "target": title["id"], "text": literal, "x": 8},
                {"op": "duplicate", "target": "Paper", "name": "Copy"},
                {"op": "layer", "target": "Copy", "visible": False, "opacity": 35},
                {"op": "place", "name": "Proof", "file": "card.png"},
            ],
            "outputs": ["next 'draft'.xcf"],
        }
        before = (self.work / "card.xcf").read_bytes()
        self.call("run", "-", plan=revision)
        layers = self.call("inspect", revision["outputs"][0])["image"]["layers"]
        self.assertEqual(layers[0]["name"], "Proof")
        changed = next(layer for layer in layers if layer["id"] == title["id"])
        self.assertEqual((changed["text"], changed["x"]), (literal, 8))
        copy = next(layer for layer in layers if layer["name"] == "Copy")
        self.assertFalse(copy["visible"])
        self.assertEqual(copy["opacity"], 35)
        self.assertEqual((self.work / "card.xcf").read_bytes(), before)

    def test_transform(self):
        plan = {"version": 1, "source": {"width": 80, "height": 60, "color": "#ffffff"},
                "steps": [
                    {"op": "crop", "x": 4, "y": 7, "width": 56, "height": 43},
                    {"op": "scale", "width": 32, "height": 21},
                    {"op": "flip", "axis": "vertical"},
                    {"op": "rotate", "degrees": 90},
                ], "outputs": ["resized.png"]}
        self.call("run", plan=plan)
        image = self.call("inspect", "resized.png")["image"]
        self.assertEqual((image["width"], image["height"]), (21, 32))

    def test_failed_step_leaves_no_outputs(self):
        plan = json.loads(CARD.read_text())
        plan["steps"] = [{"op": "scale", "width": 72, "height": 48},
                         {"op": "layer", "target": "Missing", "visible": False}]
        error = self.call("run", plan=plan, status=1)["error"]
        self.assertEqual((error["code"], error["step"], error["op"]),
                         ("layer_lookup", 1, "layer"))
        self.assertEqual(list(self.work.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
