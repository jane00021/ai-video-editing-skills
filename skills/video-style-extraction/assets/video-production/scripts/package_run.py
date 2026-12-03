#!/usr/bin/env python3
"""Package a complete editing run after manifest and QA checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--pending-review", action="store_true", help="Await user judgment with honest perceptual limits; never waive missing method execution")
    args = parser.parse_args()
    root = args.run_dir.resolve()
    import importlib.util
    if not (root/'analysis/editing-state.json').is_file():
        raise SystemExit('Missing editing state; initialize a scoped run before packaging')
    if (root/'analysis/editing-state.json').is_file():
        state_spec=importlib.util.spec_from_file_location('package_editing_state',Path(__file__).with_name('editing_state.py'))
        state_module=importlib.util.module_from_spec(state_spec);state_spec.loader.exec_module(state_module)
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from execution_policy import active_ids
        current_plan=json.loads((root/'analysis/selection-plan.json').read_text('utf-8-sig'))
        state_module.guard(root,'ready',active_ids(current_plan))
    spec=importlib.util.spec_from_file_location('package_render_review',Path(__file__).with_name('review_render.py'))
    review_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(review_module)
    current_review=review_module.review(root)
    (root/'qa').mkdir(exist_ok=True)
    (root/'qa/delivery-review.json').write_text(json.dumps(current_review,ensure_ascii=False,indent=2),'utf8')
    if any(x.get('area') in ('derivative-exports','source-reading') for x in current_review.get('issues',[])):
        raise SystemExit('Derived output has missing, stale or failing same-clock evidence.')
    if current_review.get('blockingTextSafetyIssues'):
        raise SystemExit('Known text safety violations remain. Repair stable reading ink or verify actual transition exceptions; --pending-review does not waive known unsafe text.')
    if any(x.get('area')=='execution-obligations' for x in current_review.get('issues',[])):
        raise SystemExit('Current expression obligations, measured render chain or voice priority unresolved; pending-review cannot waive execution.')
    if current_review.get('blockingMotionIssues'):
        raise SystemExit('Whole-film motion inventory, visual silhouette or repeated use is unresolved; --pending-review cannot waive this requirement.')
    if not current_review['completeExecutionEvidence']:
        raise SystemExit('Current render evidence incomplete; --pending-review only means awaiting user judgment and cannot waive missing skill execution.')
    manifest_path = root / "run-manifest.json"
    if not manifest_path.exists():
        raise SystemExit("run-manifest.json is missing. Run manifest_run.py first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    missing = []
    for item in manifest.get("files", []):
        if not Path(item["absolutePath"]).exists():
            missing.append(item["absolutePath"])
    if missing:
        raise SystemExit("manifest references missing files:\n" + "\n".join(missing))

    state_path = root / "run-state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if not args.pending_review and state.get("state") not in {"qa-passed", "packaged", "delivered"}:
            raise SystemExit("run state must be qa-passed before packaging")

    output = args.output or (root / "archive" / f"{root.name}.zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file() and path != output:
                archive.write(path, path.relative_to(root).as_posix())

    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    receipt = {
        "schemaVersion": 1,
        "createdUtc": datetime.now(timezone.utc).isoformat(),
        "runRoot": str(root),
        "archive": str(output),
        "sha256": digest,
        "bytes": output.stat().st_size,
    }
    (output.parent / "package-receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(receipt, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
