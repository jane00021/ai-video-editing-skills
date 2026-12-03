#!/usr/bin/env python3
"""Refresh a run-manifest.json with hashes and basic media metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    root = args.run_dir.resolve()
    if not root.is_dir():
        raise SystemExit(f"run directory does not exist: {root}")

    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == "run-manifest.json":
            continue
        stat = path.stat()
        entries.append(
            {
                "relativePath": path.relative_to(root).as_posix(),
                "absolutePath": str(path),
                "bytes": stat.st_size,
                "sha256": sha256(path),
                "mime": mimetypes.guess_type(path.name)[0],
                "modifiedUtc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            }
        )

    previous = root / 'run-manifest.json'
    manifest = json.loads(previous.read_text('utf8')) if previous.exists() else {}
    manifest.update({
        "schemaVersion": 1,
        "runRoot": str(root),
        "updatedUtc": datetime.now(timezone.utc).isoformat(),
        "fileCount": len(entries),
        "files": entries,
    })
    (root / "run-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"runRoot": str(root), "fileCount": len(entries)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
