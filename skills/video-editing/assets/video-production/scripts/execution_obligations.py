"""Check requested visual obligations, measured render chain and voice priority.
Evidence checks cannot judge aesthetic quality or prevent an agent bypassing tools.
"""
from pathlib import Path
import json, hashlib, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from execution_policy import scoped

def audit(run, digest, plan, mix):
    run=Path(run); issues=[];plan=scoped(plan)
    def fail(message):issues.append({'area':'execution-obligations','message':message})
    def evidence(rec):
        if not isinstance(rec,dict) or not rec.get('path') or not rec.get('sha256'):return False
        p=Path(rec['path']);p=p if p.is_absolute() else run/p
        return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
    def load(name):
        p=run/name
        if not p.is_file():fail('Missing '+name);return {}
        d=json.loads(p.read_text('utf-8-sig'))
        if d.get('outputSha256')!=digest:fail('Current encoding identity mismatch: '+name)
        return d
    decisions=load('qa/obligation-review.json')
    obligations=plan.get('expressionObligations')
    if not isinstance(obligations,list) or not obligations:fail('Record current semantic opportunities and every explicit user picture request')
    observed={x.get('id'):x for x in decisions.get('items',[])}
    for req in obligations or []:
        ident=req.get('id');row=observed.get(ident,{})
        if not req.get('sourceText') or not req.get('viewerChange') or not req.get('decisionReason'):fail('Unresolved expression decision: '+str(ident))
        if req.get('explicitUserRequest') and req.get('decision')=='hold' and not req.get('currentUserOverride'):fail('Explicit requested picture silently replaced by hold: '+str(ident))
        if req.get('decision') not in ['native','material-in-native-slot','hold']:fail('Unknown expression decision: '+str(ident))
        if row.get('result')!='met' or not row.get('observedStateChange') or not row.get('frameNumbers'):fail('No current encoded observation: '+str(ident))
        if not evidence(row.get('encodedEvidence')):fail('Missing encoded evidence identity: '+str(ident))
        if req.get('decision')!='hold' and not evidence(row.get('nativeReceipt')):fail('Missing native call evidence: '+str(ident))
        if row.get('realization')=='summary-text-only' and req.get('requiredVisibleProcess'):fail('Requested process replaced by summary text: '+str(ident))
    quality=load('qa/render-chain.json')
    if not quality.get('layers'):fail('No measured render-chain inventory')
    for layer in quality.get('layers',[]):
        if not layer.get('sourceIdentity') or not evidence(layer.get('measurementEvidence')):fail('Unmeasured source/raster chain: '+str(layer.get('id')))
        native=layer.get('rasterPixels');display=layer.get('maximumDisplayedPixels')
        if not isinstance(native,list) or not isinstance(display,list) or len(native)!=2 or len(display)!=2 or any(not isinstance(x,(int,float)) or x<=0 for x in native+display):fail('Invalid measured pixel dimensions');continue
        if any(a<b for a,b in zip(native,display)) and not layer.get('sourceLimitedDisclosure'):fail('Raster enlarged without resolution disclosure: '+str(layer.get('id')))
        if layer.get('kind') in ['generated-text','vector','mask'] and any(a<b for a,b in zip(native,display)):fail('Generated drawing must be rerasterized at display resolution: '+str(layer.get('id')))
    priority=load('qa/voice-priority.json')
    if not priority.get('speechWindows') or not evidence(priority.get('measurementEvidence')):fail('Missing speech-active voice/music/FX measurements')
    for window in priority.get('speechWindows',[]):
        limits=window.get('limits',{})
        if not limits.get('reason'):fail('Voice priority requires scene-specific limits')
        for metric,bound in [('fxMinusVoiceDb','maxFxMinusVoiceDb'),('musicMinusVoiceDb','maxMusicMinusVoiceDb')]:
            value=window.get(metric);limit=limits.get(bound)
            if not isinstance(value,(int,float)) or not isinstance(limit,(int,float)):fail('Missing voice-priority comparison: '+metric)
            elif value>limit:fail('Other bus masks speech under current project limits: '+metric)
    if not mix.get('technicalPass'):fail('Stem reconstruction failed')
    import importlib.util
    spec=importlib.util.spec_from_file_location('scoped_feedback_transfer',Path(__file__).with_name('feedback_transfer.py'))
    transfer_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(transfer_module)
    issues.extend(transfer_module.audit(run,digest,plan))
    return {'pass':not issues,'issues':issues,'scope':'Current execution evidence and measured limits; not aesthetic, direct-hearing or continuous-viewing approval'}
