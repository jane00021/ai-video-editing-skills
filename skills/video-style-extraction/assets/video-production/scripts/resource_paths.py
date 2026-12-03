from pathlib import Path
import json


def read_bindings(config):
    path = Path(config).resolve()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    sections = {
        "motion": ("catalog", "server", "extensions"),
        "fonts": ("manifest", "root"),
        "sfx": ("root", "manifest", "mixer", "userSourceRoot", "upstreamRoot"),
        "bgm": ("root",),
    }
    for name, keys in sections.items():
        for key in keys:
            if key in data[name]:
                data[name][key] = str((path.parent / data[name][key]).resolve())
    for key in ("workspace", "productionRoot", "soundKnowledge"):
        if key in data:
            data[key] = str((path.parent / data[key]).resolve())
    if "supplementaryRoots" in data["fonts"]:
        data["fonts"]["supplementaryRoots"] = [
            str((path.parent / root).resolve()) for root in data["fonts"]["supplementaryRoots"]
        ]
    return data
