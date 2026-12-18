import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import v4_mindmap as v

b = v.Builder()
for key, fam in sorted(b.families.items()):
    color = fam["color"]
    tracks: dict[str, dict] = {}
    for entry in fam["moodle"]:
        mc = entry["course"]
        tr = entry["track"].replace(" ", "")
        if tr == "VL/UE":
            for t in ("VL", "UE"):
                tracks.setdefault(t, {"sessions": []})
        else:
            tracks.setdefault(tr, {"sessions": []})
    for entry in fam["moodle"]:
        mc = entry["course"]
        tr = entry["track"].replace(" ", "")
        if tr == "VL/UE":
            for t in ("VL", "UE"):
                tracks[t]["sessions"].extend(b.track_children(mc, t, color, f"{key}/{t}"))
        else:
            tracks[tr]["sessions"].extend(b.track_children(mc, tr, color, f"{key}/{tr}"))
    counts = {k: len(v["sessions"]) for k, v in tracks.items()}
    print(fam["title"], counts)