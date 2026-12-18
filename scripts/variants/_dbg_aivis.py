import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import v4_mindmap as v

ROOT = Path(__file__).resolve().parents[2]
courses = json.loads((ROOT / "data/moodle/courses.json").read_text(encoding="utf-8"))["courses"]
mc = [c for c in courses if c["id"] == 43753][0]
b = v.Builder()
for t in ("VL", "UE"):
    ch = b.track_children(mc, t, "#000", f"ai-vis/{t}")
    print(t, len(ch), [c["name"] for c in ch[:8]])