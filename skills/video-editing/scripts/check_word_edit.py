"""Compare complete observed text by layer and cue against authorized word edits."""
import argparse
import json
from pathlib import Path


def check(before, after, edits):
    expected = dict(before)
    positions = {}
    pieces = {}
    for edit in edits:
        key, offset, old, new = (edit[field] for field in ("key", "offset", "old", "new"))
        previous = positions.get(key, 0)
        if not old or offset < previous or not before[key].startswith(old, offset):
            raise ValueError(f"{key}: original span mismatch at {offset}")
        pieces.setdefault(key, []).extend([before[key][previous:offset], new])
        positions[key] = offset + len(old)
    for key, parts in pieces.items():
        expected[key] = "".join(parts) + before[key][positions[key]:]
    if expected != after:
        changed = sorted(key for key in expected.keys() | after.keys()
                         if expected.get(key) != after.get(key) or key not in expected or key not in after)
        raise ValueError("Unexpected text or missing cue: " + ", ".join(changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    record = json.loads(parser.parse_args().record.read_text(encoding="utf-8-sig"))
    check(record["before"], record["after"], record["edits"])
    print("OK")
