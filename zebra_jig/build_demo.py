"""Inline models/zebra_jig/scene.json into the demo page.

Run from the repo root after render.py:  python zebra_jig/build_demo.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
scene = (ROOT.parent / "models" / "zebra_jig" / "scene.json").read_text()
json.loads(scene)
page = (ROOT / "demo" / "template.html").read_text().replace("__SCENE__", scene)
(ROOT / "demo" / "index.html").write_text(page)
print("wrote", ROOT / "demo" / "index.html")
