"""Recompute canonical delivery checks; arbitrary all-pass sidecars cannot release a run."""
from pathlib import Path
import importlib.util,json

def require(run,output_sha=None,limits=None):
 run=Path(run).resolve()
 if not (run/'analysis/editing-state.json').is_file():raise ValueError('Missing editing state; initialize an independent scoped revision')
 spec=importlib.util.spec_from_file_location('live_delivery_review',Path(__file__).with_name('review_render.py'))
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 try:q=m.review(run)
 except Exception as exc:raise ValueError('Live canonical delivery review failed: '+str(exc)) from exc
 (run/'qa').mkdir(exist_ok=True)
 (run/'qa/delivery-review.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),'utf8')
 if output_sha and q.get('outputSha256')!=output_sha:raise ValueError('Live delivery output identity differs from state output')
 if not q.get('completeExecutionEvidence'):raise ValueError('Live canonical delivery review incomplete; cannot release: '+str(q.get('issues',[])))
 if limits is not None and any(x not in limits for x in q.get('limits',[])):raise ValueError('Preserve current live review limitations')
 return q
