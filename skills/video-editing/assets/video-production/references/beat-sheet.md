# Beat sheet schema



Create `analysis/beat-sheet.json` as an array of objects. Read [common methods](editorial-methods.md) first and use the run-pinned version. Keep this existing production record rather than duplicating every field in another template; simple beats may use concise reasons. `decision` adds context/alternatives/failure conditions without prescribing an effect. Native fields may explicitly record a justified hold/no added mechanism; never fabricate a native receipt for it.



```json

{

  "id": "beat-001",

  "sourceTime": {"start": 0.0, "end": 3.2},

  "wordTimestamps": [{"text": "...", "start": 0.0, "end": 0.4}],

  "spokenText": "...",

  "relation": "content-specific relation; suggested labels are not a closed enum",

  "viewerTask": "what the viewer should understand or experience",
  "decision": {"neededContext": [], "materialRole": "evidence|demonstration|context|emotion|transition|decoration|none", "alternativesAndTradeoff": "current choice vs a reasonable alternative / no-added-picture", "holdReason": null, "failureCondition": "what would make this choice fail"},

  "visibleStateChange": "what enters, moves, focuses, changes, or settles",

  "emotionCues": [{"text": "salient spoken phrase", "wordStart": 0.0, "wordEnd": 0.4, "contextAndIntensity": "speaker experience, quote, irony, negation; degree", "decision": "use or intentional hold with reason", "visibleChangeAndNativeOwner": "state, native entrypoint and receipt", "phases": {"start": 0.0, "peakOrSettle": 0.2, "recover": 0.4}, "soundRole": "onset, sustained motion, accent, recovery, or justified silence"}],

  "material": {"path": "...", "identity": "real|authored", "slotType": "image|video|alpha|sequence"},

  "native": {

    "groupId": "...",

    "entrypoint": "...",

    "selectionReason": "...",

    "variant": "...",

    "receipt": "native-calls/..."

  },

  "presenter": {"role": "explain|point|judge|demonstrate|absent", "geometry": "..."},

  "readingLayers": {

    "mainCaption": "stable region",

    "auxiliary": "one current reading layer",

    "embeddedLabels": "..."

  },

  "motionPhases": {"enter": "...", "settle": "...", "read": "...", "exit": "..."},

  "sound": [{"event": "...", "start": 0.0, "end": 0.5, "source": "...", "reason": "...", "semanticRole": "emotion|warning|confirmation|motion|contact|intentional-silence", "primaryOrSupport": "primary|support", "assetId": "actual full-runtime asset ID", "tutorialOrUserTrimBasis": "source recipe/preferred trim or reason for transfer", "selectionComparedAgainst": "other relevant full-library candidates", "auditionStatus": "heard|not-directly-auditioned"}],

  "neighborHandoff": "...",

  "reuseReason": null,

  "motionUsageIds": ["对应analysis/motion-usage.json中的实际独立出场ID；画面与辅助字效分开"],

  "verification": {"planned": false, "encoded": false, "browser": false, "salientEmotionReviewed": false, "directListening": false, "soundReviewNotes": "what was actually heard or remains unverified"}

}

```



Use actual source time and word timestamps. Do not create a beat whose only visible change is a summary title unrelated to the spoken object.



选组前与最终调用后均按 [motion-variety.md](motion-variety.md) 审查全片使用账。`reuseReason` 只说明当前组适合还不够；重复出场必须另有必要性及真实替代组比较。承接同一未完成任务的连续段落与新的独立出场分开计数。



Sound inherits `analysis/sound-brief.json` and current knowledge profiles. Keep the full decision/comparison, source SHA, primary/support role and alignment in `analysis/sound-decisions.json` using [sound-decisions.md](sound-decisions.md); reference its opportunity ID from the beat. Historical episode event tables are not loaded by default; choose source slices and gains for this recording. Review semantic and emotional tasks even where the main captions remain static.



Text layout also records `captionSafety`: `profileId`, `canvas`, `speechRegion`, `auxiliaryRegions`, `embeddedLabelOwners`, `actualInkEvidence`, `animationExtremeFrames`, `safeZoneAudit`. Fill actual measured evidence, not nominal coordinates. Follow [caption-safe-zone.md](caption-safe-zone.md); missing layers or retained-head coverage is partial QA.
