"""Run the public production tools from an installed Skill directory."""

from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys


def resolve_runtime():
    override = os.environ.get("AI_VIDEO_PRODUCTION_RUNTIME")
    if override:
        return Path(override).expanduser().resolve()
    install_root = Path(__file__).resolve().parents[2]
    candidates = [
        install_root / skill / "assets/video-production"
        for skill in ("video-editing", "video-style-extraction")
    ]
    available = [root for root in candidates if (root / "runtime-manifest.json").is_file()]
    if not available:
        raise SystemExit("The installed Skill is missing its assets/video-production directory.")
    # Reuse the one active style registry when the second Skill is installed later.
    active = [
        root for root in available
        if json.loads((root / "registry.json").read_text(encoding="utf-8"))["styles"]
    ]
    if len(active) > 1:
        raise SystemExit("Two production runtimes have registered styles. Set AI_VIDEO_PRODUCTION_RUNTIME to the one you want.")
    return active[0] if active else available[0]


def main():
    root = resolve_runtime()
    manifest = root / "runtime-manifest.json"
    if not manifest.is_file():
        raise SystemExit(f"Production runtime is missing its manifest: {root}")
    for name, digest in json.loads(manifest.read_text(encoding="utf-8"))["files"].items():
        target = (root / name).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            raise SystemExit(f"Production runtime resource is missing: {name}")
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Production runtime content changed: {name}. Seal the new local runtime with publish_runtime.py.")
    if sys.argv[1:] == ["--runtime-path"]:
        print(root)
        return 0
    return subprocess.call([sys.executable, "-X", "utf8", str(root / "scripts/production.py"), *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
