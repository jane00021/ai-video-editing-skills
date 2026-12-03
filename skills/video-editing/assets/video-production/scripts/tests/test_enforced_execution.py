"""Regression tests for demonstrated production-gate bypasses. No video or source engine mutation."""
import sys,unittest,tempfile,json,copy,hashlib,shutil
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import execution_policy as ep,segment_policy as seg,execution_contract as contract,feedback_transfer as feedback
import editing_state as state,rule_conditions as rules,production,mandatory_motion_review as final_motion,motion_variety
ROOT=Path(__file__).resolve().parents[2]
class Gates(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.run=Path(self.temp.name)/'workspace/run';self.run.mkdir(parents=True)
  self.put('run-state.json',{'source':{'sha256':'recording'},'workspaceRoot':str(self.run.parent)})
  self.source=self.file('source.mov','recording');self.transcript=self.put('analysis/transcript.json',{'words':[{'word':'hello','time':.4}]})
  self.asset=self.file('assets/proof.png','image source');self.consumer=self.file('engine/renderer.py',"def render(config): return config['media']['document']['path']")
  self.native_contract=self.put('engine/contract.json',{'target':{'media_slots':['document']}})
  self.catalog=self.put('catalog.json',{'entries':[{'uid':'commercial:TEST','source':'commercial','root':str(self.run/'engine'),'contractPath':self.native_contract['path']}]})
  self.put('analysis/resource-bindings.json',{'motion':{'catalog':self.catalog['path']}})
  self.job=self.put('job.json',{'config':{'media':{'document':{'path':self.asset['path']}}}})
  self.output=self.file('probe.png','output image');self.receipt=self.put('probe-receipt.json',{'uid':'commercial:TEST','input':self.job,'output':self.output,'source':self.consumer})
  self.probe=self.put('slot-probe.json',{'uid':'commercial:TEST','nativeSlot':'document','inputPointer':'/config/media/document/path','mediaType':'image','input':self.job,'output':self.output,'nativeReceipt':self.receipt,'consumerSource':self.consumer,'observed':'real document in native window','frameNumbers':[0],'consumedPointers':['/config/media/document/path']})
  self.binding={'source':self.asset,'inputPointer':'/config/media/document/path','nativeSlot':'document','mediaType':'image','contract':self.native_contract,'slotProbe':self.probe}
  self.search=self.put('search.json',{'roots':[str(self.run/'assets')],'queries':['proof'],'results':[self.asset]})
  self.choice={'kind':'picture','uid':'commercial:TEST','mechanism':'slide','silhouette':'single-document-window','occurrenceId':'o1','renderInput':self.job,'mediaBindings':[self.binding]}
  self.beat={'id':'b1','materialDecision':{'strategy':'existing-local','reason':'proof of claim','searchRoots':[str(self.run/'assets')],'searchEvidence':self.search,'sources':[self.asset],'auxiliaryPlan':{'decision':'hold','reason':'actual evidence already explains object'}},'nativeChoices':[self.choice]}
  self.plan={'sourceSha256':'recording','wholeRecordingSummary':'whole recording understood','voiceBrief':{'source':{'sha256':'recording'},'speed':1.1},'renderBrief':{'width':1080,'height':1920},'reviewPlan':{'phases':['enter','settle','read','exit']},'beats':[self.beat], 'segmentExecution':{'mode':'semantic-sequential','activeSegmentId':'s1','segments':[{'id':'s1','beatIds':['b1'],'status':'active','timelineRange':[0,60],'semanticBoundaryReason':'complete argument'}]}}
  self.put('analysis/selection-plan.json',self.plan)
  self.put('analysis/source-probe.json',{'sourceSha256':'recording','streams':[{'width':1080}],'timeMapping':{'speed':1.1},'transcript':self.transcript})
  self.put('analysis/style-review.json',{'dimensions':{'typography':{'observed':'reference glyphs'}}})
  self.put('analysis/style-resolved.json',{'roles':{'mainCaption':{'fill':'white'}}})
  self.put('analysis/caption-placement.json',{'speechBand':[0,.7,1,.8]})
  self.put('analysis/sound-decisions.json',{'opportunities':[{'id':'sound','decision':'silence'}]})
  self.put('analysis/audio-calibration.json',{'measurementEvidence':self.transcript})
  self.put('analysis/music-decisions.json',{'decision':'silence','reason':'current voice'})
  self.put('analysis/production-version.json',{'version':'1.4.0'})
  feedback.bootstrap(self.run);contract.build(self.run)
 def file(self,name,text):
  p=self.run/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,'utf8');return ep.record(p)
 def put(self,name,value):return self.file(name,json.dumps(value,ensure_ascii=False))
 def saveplan(self):self.put('analysis/selection-plan.json',self.plan);contract.build(self.run)
 def test_valid_typed_contract_and_live_slot(self):self.assertEqual(contract.audit(self.run,self.plan),[])
 def test_arbitrary_same_evidence_for_all_duties(self):
  p=self.run/'analysis/execution-contract.json';d=ep.read(p)
  for row in d['rules']:row['evidence']=[self.job]
  self.put('analysis/execution-contract.json',d);self.assertGreaterEqual(len(contract.audit(self.run,self.plan)),12)
 def test_wrong_responsible_stage(self):
  d=ep.read(self.run/'analysis/execution-contract.json');d['rules'][0]['failureReturn']='reviewed';self.put('analysis/execution-contract.json',d);self.assertTrue(contract.audit(self.run,self.plan))
 def test_stale_canonical_input(self):
  self.put('analysis/music-decisions.json',{'decision':'use'});self.assertTrue(contract.audit(self.run,self.plan))
 def test_metadata_is_not_consumed_media(self):
  self.choice['renderInput']=self.put('other-job.json',{'unusedMetadata':self.asset['path']});self.binding['inputPointer']='/unusedMetadata';self.assertTrue(contract.audit(self.run,self.plan))
 def test_nonexistent_native_slot(self):
  self.binding['nativeSlot']='invented';self.assertTrue(contract.audit(self.run,self.plan))
 def test_unregistered_slot_contract(self):
  self.binding['contract']=self.put('fake-contract.json',{'target':{'media_slots':['document']}});self.assertTrue(contract.audit(self.run,self.plan))
 def test_wrong_media_type(self):
  self.binding['mediaType']='video';self.assertTrue(contract.audit(self.run,self.plan))
 def test_stale_material(self):
  Path(self.asset['path']).write_text('changed');self.assertTrue(contract.audit(self.run,self.plan))
 def test_probe_for_another_input(self):
  d=ep.read(self.probe['path']);d['input']=self.put('wrong-input.json',{});self.binding['slotProbe']=self.put('slot-probe.json',d);self.assertTrue(contract.audit(self.run,self.plan))
 def test_fabricated_native_probe_receipt(self):
  d=ep.read(self.receipt['path']);d['output']=self.source;self.put('probe-receipt.json',d);self.assertTrue(contract.audit(self.run,self.plan))
 def test_no_actual_search(self):
  self.beat['materialDecision'].pop('searchEvidence');self.assertTrue(contract.audit(self.run,self.plan))
 def test_first_segment_valid(self):self.assertEqual(seg.audit(self.plan,self.run),[])
 def test_prior_complete_without_receipt(self):
  self.plan['segmentExecution']['segments'].insert(0,{'id':'prior','beatIds':['b0'],'status':'complete','timelineRange':[0,60],'semanticBoundaryReason':'prior meaning'});self.plan['segmentExecution']['segments'][1]['timelineRange']=[60,120];self.assertTrue(seg.audit(self.plan,self.run))
 def test_boolean_reuse_rejected(self):
  self.choice['exactApprovedReuse']=True;self.assertTrue(seg.audit(self.plan,self.run))
 def test_same_beat_second_independent_occurrence(self):
  self.beat['nativeChoices'].append(dict(self.choice,occurrenceId='o2'));self.assertTrue(seg.audit(self.plan,self.run))
 def test_caller_cannot_clear_cross_segment_inventory(self):
  self.plan['priorNativeUsage']=[dict(self.choice,beatId='past')];self.assertTrue(seg.audit(self.plan,self.run))
 def chapter(self):
  e=self.put('boundary.json',{'id':'ch2','role':'chapter-navigation','fromChapter':'intro','toChapter':'method'})
  return dict(self.choice,occurrenceId='o2',semanticRole='chapter-navigation',repeatException={'type':'chapter-transition','chapterBoundary':'ch2','navigationReason':'new section','boundaryEvidence':e})
 def test_chapter_navigation_with_boundary_allowed(self):self.assertEqual(ep.repetition([self.choice,self.chapter()],base=self.run),[])
 def test_chapter_claim_without_boundary_rejected(self):
  c=self.chapter();c['repeatException'].pop('boundaryEvidence');self.assertTrue(ep.repetition([self.choice,c],base=self.run))
 def test_changed_content_necessity_does_not_allow_repetition(self):self.assertTrue(ep.repetition([self.choice,dict(self.choice,occurrenceId='o2',necessity='different content')],base=self.run))
 def test_true_continuous_native_instance(self):
  a=dict(self.choice,start=0,end=1,instance='i',continuityTaskId='t');b=dict(a,start=1,end=2,occurrenceId='next');self.assertEqual(ep.repetition([a,b],base=self.run),[])
 def test_instance_reused_for_new_task_rejected(self):
  a=dict(self.choice,start=0,end=1,instance='i',continuityTaskId='t');b=dict(a,start=1,end=2,continuityTaskId='other');self.assertTrue(ep.repetition([a,b],base=self.run))
 def test_final_motion_does_not_accept_old_necessity_exception(self):
  rows=[]
  for i in range(2):rows.append({'id':str(i),'kind':'picture','groupId':'commercial:TEST','mechanism':'slide','silhouette':'single-document-window','beatIds':['b1'],'start':i*2,'end':i*2+1,'activeSpans':[[i*2,i*2+1]],'semanticTask':'independent','timingBasis':'words','nativeReceipt':self.receipt,'encodedFrames':[i], 'repeatJustification':{'necessity':'new independent task with different content','alternatives':[{'groupId':'other','evidence':self.native_contract,'reasonNotChosen':'another semantic task uses different material'}]}})
  q=final_motion.audit(self.plan,{'scope':'whole-film','outputSha256':'out','occurrences':rows},{'outputSha256':'out','frames':[dict(self.output,frame=0),dict(self.output,frame=1)]},self.run);self.assertTrue(any(x['type']=='forbidden-repeat' for x in q['issues']))
 def test_motion_audit_uses_same_strict_policy(self):
  rows=[{'id':str(i),'kind':'picture','groupId':'g','mechanism':'slide','silhouette':'same-shape','start':i*2,'end':i*2+1,'receipt':'claimed','necessity':'different task','alternatives':[{'groupId':'other','evidence':'claimed','reasonNotChosen':'different'}]} for i in range(2)]
  self.assertFalse(motion_variety.audit({'scope':'whole-film','duration':6,'occurrences':rows})['recordCheckPass'])
 def add_feedback(self):
  ref=self.put('memory-original.json',{'source':{'sha256':'recording'},'items':[{'id':'emphasis','principle':'actual meaning'}]})
  p=self.run.parent/'剪辑任务/接续索引.json';p.parent.mkdir();p.write_text(json.dumps({'projects':[{'sourceSha256':'recording','continuation':ref}]}),'utf8')
 def test_missing_flag_cannot_skip_existing_feedback(self):
  self.add_feedback();self.assertTrue(feedback.planning(self.run,self.plan))
 def test_auto_import_and_actual_targets(self):
  self.add_feedback();feedback.bootstrap(self.run);mem=ep.record(self.run/'analysis/feedback-memory.json');self.put('analysis/feedback-transfer.json',{'memorySha256':mem['sha256'],'items':[{'id':'emphasis','decision':'adapt','reason':'new argument','targetBeatIds':['b1']}]});self.plan['expressionObligations']=[{'feedbackId':'emphasis','beatIds':['b1']}];self.assertEqual(feedback.planning(self.run,self.plan),[])
 def test_imported_feedback_cannot_be_deleted(self):
  self.add_feedback();feedback.bootstrap(self.run);self.put('analysis/feedback-memory.json',{'sourceSha256':'recording','memories':feedback.discover(self.run)['memories'],'items':[]});self.assertTrue(feedback.planning(self.run,self.plan))
 def test_feedback_without_current_obligation_rejected(self):
  self.add_feedback();feedback.bootstrap(self.run);self.put('analysis/feedback-transfer.json',{'memorySha256':ep.sha(self.run/'analysis/feedback-memory.json'),'items':[{'id':'emphasis','decision':'apply','reason':'related','targetBeatIds':['b1']}]});self.assertTrue(feedback.planning(self.run,self.plan))
 def make_book(self):
  rel='analysis/production-runtime';p=self.run/rel;p.mkdir(exist_ok=True);self.put(rel+'/source.md',{'example':'frozen'})
  d={'schemaVersion':2,'sources':[{'path':'source.md','sha256':ep.sha(p/'source.md')}],'rules':[{'id':'analysis-rule','phase':'analyzed','source':'method-a.md'},{'id':'other-rule','phase':'analyzed','source':'method-b.md'}]};self.put(rel+'/policies/editing-rules.json',d)
 def observations(self):return [{'ruleIds':[i],'result':'pass','observed':'current word and clause meaning inspected','evidence':self.transcript} for i in ['analysis-rule','other-rule']]
 def test_rule_coverage_requires_each_specific_rule(self):
  self.make_book();self.assertRaises(ValueError,rules.validate,self.run,'analyzed',{'ruleObservations':[]})
 def test_unrelated_rule_evidence_rejected(self):
  self.make_book();o=self.observations();o[0]['evidence']=self.job;self.assertRaises(ValueError,rules.validate,self.run,'analyzed',{'ruleObservations':o})
 def test_real_stage_observation_accepted(self):
  self.make_book();rules.validate(self.run,'analyzed',{'ruleObservations':self.observations()})
 def test_unrelated_rules_cannot_share_generic_observation(self):
  self.make_book();o=self.observations()[0];o['ruleIds']=['analysis-rule','other-rule'];self.assertRaises(ValueError,rules.validate,self.run,'analyzed',{'ruleObservations':[o]})
 def test_changed_frozen_method_rejected(self):
  self.make_book();self.file('analysis/production-runtime/source.md','changed');self.assertRaises(ValueError,rules.book,self.run)
 def test_state_label_cannot_fake_stage_completion(self):
  state.init(self.run,['b1']);d=state.load(self.run);d['beats']['b1']['state']='choreographed';self.assertTrue(state.audit(self.run,d))
 def test_failure_invalidates_only_affected_active_beat(self):
  state.init(self.run,['b1','future']);d=state.load(self.run);d['beats']['b1'].update(state='rendered',gates={k:self.job for k in state.STATES[1:6]});state.save(self.run,d)
  ep.invalidate(self.run,[{'beatId':'b1','failureReturn':'compared','message':'wrong mechanism'}]);d=state.load(self.run);self.assertEqual(d['beats']['b1']['state'],'analyzed');self.assertEqual(set(d['beats']['b1']['gates']),{'analyzed'});self.assertTrue(d['beats']['b1']['issues']);self.assertEqual(d['beats']['future']['state'],'intake')
 def test_current_segment_guard_ignores_future_intake(self):
  # Isolate the route's scope argument, not evidence validation (covered separately).
  state.init(self.run,['b1','future'])
  with patch.object(production,'editing_machine') as machine:
   production.state_guard(self.run,'choreographed');self.assertEqual(machine.return_value.guard.call_args.args[2],['b1'])
 def test_assembly_requires_every_completed_segment(self):self.assertRaises(ValueError,seg.assembly_inputs,self.run,[])
 def test_completion_must_bind_ready_state(self):
  bad=self.put('completion.json',{'schemaVersion':2,'sourceSha256':'recording'});self.assertRaises((ValueError,KeyError),seg.completed,self.run,bad,'recording')
 def full_preflight_fixture(self):
  self.make_book();self.plan.update(wholeRecordingUnderstood=True,styleId='test',durationSeconds=60,voiceBrief={'source':self.source,'speed':1.1,'pitch':'preserve','levelApproach':'calibrated voice'},renderBrief={'width':1080,'height':1920,'fps':30,'nativeRasterStrategy':'native output pixels'})
  self.plan['sourceSha256']=self.source['sha256'];self.put('run-state.json',{'styleId':'test','source':self.source,'workspaceRoot':str(self.run.parent)})
  self.put('analysis/source-probe.json',{'sourceSha256':self.source['sha256'],'streams':[{'width':1080}],'timeMapping':{'speed':1.1},'transcript':self.transcript})
  design=self.put('analysis/style/design.json',{'panel':self.output,'reference':self.consumer})
  profile=self.put('analysis/style/profile.json',{'styleId':'test','designIdentity':{'path':'design.json'},'roles':{}})
  self.put('analysis/style-review.json',{'styleId':'test','profileSha256':profile['sha256'],'designContractSha256':design['sha256'],'viewedEvidence':[dict(self.output,actualViewingScope='encoded frame'),dict(self.consumer,actualViewingScope='source reference')],'dimensions':{k:{'baseline':'reference evidence','currentImplementation':'measured native frame'} for k in ['backgrounds','presenterMediaRelation','typography','motionGrammar','soundTone']}})
  for k in ['viewerTask','relation','materialRole','presenterRole','beforeState','stateChange','readingHandoff','wordTimingBasis']:self.beat[k]='current argument and source word timing'
  self.beat.update(sourceText='hello',emotion={'intensity':1,'reason':'neutral'},wordAnchors=[{'word':'hello','time':.4,'evidence':self.transcript}],musicDecision={'decision':'silence','reason':'current voice'},intentionallyNoSpeechTextReason='fixture without captions',expressionRoles={k:{'decision':'hold','reason':'current scene'} for k in ['picture','auxiliarySubtitle','emotion','sound']})
  self.choice.update(responsibility='show evidence',styleFit='native material',entrypoint='renderer.py',phases='enter settle read exit',evidence=self.native_contract,nativePosition='middle',finalPosition='middle')
  self.put('analysis/sound-decisions.json',{'opportunities':[{'id':'silence','beatIds':['b1'],'decision':'silence','reason':'neutral explanation'}]})
  self.put('analysis/audio-calibration.json',{'voiceSource':self.source,'measurementEvidence':self.transcript,'examples':[]})
  self.put('analysis/music-decisions.json',{'decision':'silence','reason':'current explanation','context':{k:'voice-led explanation' for k in ['task','emotion','pace','voicePriorityReason']}})
  feedback.bootstrap(self.run);self.saveplan()
 def test_complete_current_preflight_accepts_planned_future(self):
  import preproduction
  self.full_preflight_fixture();self.plan['segmentExecution']['segments'].append({'id':'s2','beatIds':['future'],'status':'planned','timelineRange':[60,120],'semanticBoundaryReason':'next complete argument'});self.plan['beats'].append({'id':'future'});self.saveplan()
  q=preproduction.audit(self.run);self.assertEqual(q['issues'],[])
 def test_full_preflight_rejects_future_sound(self):
  import preproduction
  self.full_preflight_fixture();d=ep.read(self.run/'analysis/sound-decisions.json');d['opportunities'][0]['beatIds']=['future'];self.put('analysis/sound-decisions.json',d);self.saveplan();self.assertFalse(preproduction.audit(self.run)['pass'])
 def test_real_state_progression_and_current_guard(self):
  self.full_preflight_fixture();state.init(self.run,['b1','future'])
  cx=self.put('context.json',{'source':self.source,'style':self.native_contract,'authority':self.job,'wholeRecordingSummary':'whole argument','scope':'current semantic segment','affectedBeatIds':['b1','future']});state.context(self.run,cx)
  a=self.put('analysis-stage.json',{'sourceText':'hello','sourceRange':[0,1],'primaryTask':'explain','relation':'evidence','emotion':{'intensity':1,'reason':'neutral'},'viewerBefore':'unaware','viewerAfter':'understood','materialRole':'actual proof','ruleObservations':self.observations()});state.advance(self.run,'b1',a)
  cat=ep.read(self.catalog['path']);cat['entries'].append(dict(cat['entries'][0],uid='commercial:OTHER'));self.put('catalog.json',cat)
  c=self.put('compared-stage.json',{'primaryTask':'explain','candidates':[{'uid':u,'supportsTasks':['explain'],'viewedObservation':'source evidence enters readable area','tradeoff':'different movement weight','preview':self.output} for u in ['commercial:TEST','commercial:OTHER']],'selectedUid':'commercial:TEST','selectionReason':'evidence reading','holdReason':'process needed'});state.advance(self.run,'b1',c)
  d=self.put('choreographed-stage.json',{**{k:'actual native transition' for k in ['before','change','settled','handoff','pictureRole','subtitleRole','soundRole']},'wordAnchors':[self.transcript],'nativePosition':'middle','finalPosition':'middle'});state.advance(self.run,'b1',d)
  self.assertTrue(production.state_guard(self.run,'choreographed')['pass']);self.assertEqual(state.load(self.run)['beats']['future']['state'],'intake')
 def test_failed_advance_records_blocker(self):
  self.make_book();state.init(self.run,['b1']);cx=self.put('context.json',{'source':self.source,'style':self.native_contract,'authority':self.job,'wholeRecordingSummary':'whole','scope':'current','affectedBeatIds':['b1']});state.context(self.run,cx)
  bad=self.put('bad-analysis.json',{'sourceText':'missing rule observations'});self.assertRaises(ValueError,state.advance,self.run,'b1',bad);self.assertTrue(state.load(self.run)['beats']['b1']['issues'])
 def test_shared_segment_observations_bind_exact_scope(self):
  self.make_book();shared=self.put('shared.json',{'phase':{'segmentId':'s1','beatIds':['b1'],'ruleObservations':self.observations()}});shared.update(pointer='/phase',sha256=ep.canonical(ep.read(shared['path'])['phase']));rules.validate(self.run,'analyzed',{'ruleObservationSet':shared})
  q=ep.read(shared['path']);q['phase']['beatIds']=['other'];shared=self.put('shared.json',q);shared.update(pointer='/phase',sha256=ep.canonical(q['phase']));self.assertRaises(ValueError,rules.validate,self.run,'analyzed',{'ruleObservationSet':shared})
 def test_media_subslot_metadata_does_not_count(self):
  self.binding['inputPointer']='/config/media/document/notes';self.choice['renderInput']=self.put('nested.json',{'config':{'media':{'document':{'notes':self.asset['path']}}}});self.assertTrue(contract.audit(self.run,self.plan))
 def test_sound_compile_only_current_semantic_segment(self):
  import preproduction
  self.full_preflight_fixture();state.init(self.run,['b1'])
  result=preproduction.compile_sound(self.run);q=ep.read(result['request']);self.assertEqual(q['events'],[]);self.assertEqual(q['duration_seconds'],60)
 def test_failed_preflight_blocks_actual_production_state(self):
  import preproduction
  self.full_preflight_fixture();state.init(self.run,['b1']);d=state.load(self.run);d['beats']['b1'].update(state='rendered',gates={k:self.job for k in state.STATES[1:6]});state.save(self.run,d)
  self.choice['nativeSlot']='wrong';self.choice['mediaBindings'][0]['nativeSlot']='invented';self.saveplan();self.assertRaises(ValueError,preproduction.require,self.run)
  d=state.load(self.run);self.assertEqual(d['beats']['b1']['state'],'analyzed');self.assertTrue(d['beats']['b1']['issues'])
 def completion_fixture(self):
  # An immutable envelope around a verified inherited range; no perceptual approval is inferred.
  state.init(self.run,['b1']);cx=self.put('context.json',{'source':self.source,'style':self.native_contract,'authority':self.job,'wholeRecordingSummary':'whole','scope':'current','affectedBeatIds':['b1']});state.context(self.run,cx)
  proof=self.put('exact.json',{'comparisonMethod':'packet-copy','oldPayloadSha256':self.output['sha256'],'newPayloadSha256':self.output['sha256'],'range':[0,1]})
  approval=self.put('approval.json',{'scope':'synthetic test range'})
  inherit=self.put('inherit.json',{'approvedOutput':self.output,'approvalEvidence':approval,'unchangedReceipt':proof,'range':[0,1]});state.inherit(self.run,'b1',inherit)
  usage=self.put('analysis/motion-usage.json',{'outputSha256':self.output['sha256'],'scope':'whole-film','occurrences':[]})
  review=self.put('qa/delivery-review.json',{'outputSha256':self.output['sha256'],'completeExecutionEvidence':True,'checkedEvidence':[self.output]})
  return self.put('segment-complete.json',{'schemaVersion':2,'runRoot':str(self.run),'sourceSha256':'recording','segmentId':'s1','beatIds':['b1'],'timelineRange':[0,60],'previous':None,'output':self.output,'review':review,'usage':usage,'state':ep.record(self.run/'analysis/editing-state.json'),'plan':ep.record(self.run/'analysis/selection-plan.json')})
 def test_completed_segment_receipt_valid_then_output_changes_block(self):
  ref=self.completion_fixture();self.assertEqual(seg.completed(self.run,ref,'recording')['segmentId'],'s1');Path(self.output['path']).write_text('changed');self.assertRaises(ValueError,seg.completed,self.run,ref,'recording')
 def test_later_segment_derives_prior_ledger_from_receipt(self):
  ref=self.completion_fixture();plan=copy.deepcopy(self.plan);plan['segmentExecution']['segments'][0].update(status='complete',completionReceipt=ref);plan['segmentExecution']['segments'].append({'id':'s2','beatIds':['b2'],'status':'active','timelineRange':[60,120],'semanticBoundaryReason':'next argument'});plan['segmentExecution']['activeSegmentId']='s2';plan['beats']=[dict(self.beat,id='b2')]
  self.assertEqual(seg.audit(plan,self.run),[])
 def test_assembly_accepts_ordered_verified_receipts(self):
  ref=self.completion_fixture();self.assertEqual(seg.assembly_inputs(self.run,[ref]),[self.output])
 def test_motion_merge_cannot_hide_adjacent_new_tasks(self):
  rows=[{'id':str(i),'kind':'picture','groupId':'g','mechanism':'slide','silhouette':'same-shape','start':i,'end':i+1,'receipt':'declared','instance':'same-instance','continuityTaskId':'task-'+str(i)} for i in range(2)]
  self.assertFalse(motion_variety.audit({'scope':'whole-film','duration':2,'occurrences':rows})['recordCheckPass'])
 def test_picture_only_does_not_require_subtitle_or_count_warning(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.beat['expressionRoles'].pop('auxiliarySubtitle');self.beat['expressionRoles']['picture']={'decision':'native','reason':'real material carries the process'};self.saveplan()
  q=validate_edit_plan.audit(self.run);self.assertEqual(q['issues'],[]);self.assertEqual(q['warnings'],[])
 def test_subtitle_only_does_not_require_picture_group(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.choice['kind']='subtitle';self.beat['expressionRoles'].pop('picture');self.beat['expressionRoles']['auxiliarySubtitle']={'decision':'native','reason':'reading sequence carries the meaning'};self.saveplan();self.assertEqual(validate_edit_plan.audit(self.run)['issues'],[])
 def test_picture_subtitle_combination_is_allowed(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.beat['nativeChoices'].append(dict(self.choice,kind='subtitle',occurrenceId='aux-text',mechanism='word-relay'));self.beat['expressionRoles']['picture']={'decision':'native','reason':'show actual evidence'};self.beat['expressionRoles']['auxiliarySubtitle']={'decision':'native','reason':'guide attention to matching object'};self.saveplan();self.assertEqual(validate_edit_plan.audit(self.run)['issues'],[])
 def test_original_scene_hold_does_not_require_both_groups(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.beat['nativeChoices']=[];self.beat['holdReason']='presenter expression and previous evidence already communicate this transition';self.beat['expressionRoles'].pop('picture');self.beat['expressionRoles'].pop('auxiliarySubtitle');self.saveplan();self.assertEqual(validate_edit_plan.audit(self.run)['issues'],[])
 def test_unused_role_can_reuse_current_hold_reason(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.beat['holdReason']='the existing material already conveys the requested process';self.beat['expressionRoles']['auxiliarySubtitle']={'decision':'hold'};self.saveplan();self.assertEqual(validate_edit_plan.audit(self.run)['issues'],[])
 def test_selected_role_still_requires_expression_responsibility(self):
  import validate_edit_plan
  self.full_preflight_fixture();self.beat['expressionRoles'].pop('picture');self.saveplan();self.assertTrue(any(x['type']=='unresolved-expression-role' for x in validate_edit_plan.audit(self.run)['issues']))
if __name__=='__main__':unittest.main(verbosity=2)
