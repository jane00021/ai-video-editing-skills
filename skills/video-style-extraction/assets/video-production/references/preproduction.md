# 先形成一套制作方案，再按方案执行

先读[语义分段与禁止循环](semantic-segments.md)。全片理解、分段制作：每次只制作当前约一分钟的语义段，完成后再推进下一段，最后拼接；跨段已用组账不能清零。preflight先检查segmentExecution、priorNativeUsage、当前句群素材搜索与复用，泛化重复理由不再放行。

目的：从开工就落实已有方法，减少漏做后返修。不是增加第二份逐项打勾表，不要求每句都加特效或声音。

1. 理解完整录音和当前用户反馈，恢复选定风格的真实面板。先判断句群的观看任务、关系、情绪与前后状态，再看真实原生候选。
2. 在现有 `selection-plan.json` 写齐当前语义段的每个句群的画面、辅助字幕、情绪和声音职责（`expressionRoles`）、人物/资料/阅读交接、真实词点、候选取舍和少重复判断。每句群的 `musicDecision:{decision,reason}` 与全局音乐方案对应。未新增的画面/辅助字幕层可复用已有holdReason、观看任务或留白说明，不强制每句联合选型、另填两类比较表或配齐两类；声音/音乐的使用或留白仍须有本句依据，不能漏掉整个专业环节。
3. `sound-decisions.json` 保持原 opportunities schema，以 `beatIds` 关联句群。先比较主语义/情绪、运动辅声、持续段/尾音和留白，再决定源/切片/时点。`music-decisions.json` 同时决定 use/silence/preserve、任务/情绪/节奏/人声空间、真实候选、选择和结束方式；不用到成片后才补BGM。
4. `selection-plan.voiceBrief` 冻结本片原声文件身份、speed、pitch和levelApproach；`renderBrief` 冻结width/height/fps/nativeRasterStrategy。先用本片有声句群准备少量代表主声与持续辅声，测声体、人声参考、音乐遮蔽；`audio-calibration.json` 绑定 voiceSource、measurementEvidence 和 examples（id/role/preparedEvent/bodyDbfs/speechReferenceDbfs/bodyVsMusicDb）。没有直接听过要如实记录，校准不能冒称听感通过。
5. `production.py preflight --run <工程>` 直接运行既有视觉/选声判断检查、当前段逐句群声音覆盖、音乐计划和校准检查；缺项在开工前处理。素材准备、库候选预览和代表声点校准允许提前；不得借“样片”绕过整段制作前判断。
6. 画面job由当前句群决定，`nativeChoices[].renderInput` 绑定真实输入path/SHA；实际入口拒绝计划外UID或不同job。选声完成后每个事件保存 `nativeEvent`（原生混音器实际asset_id/anchor_seconds/source_start_seconds/trim_duration_seconds/gain_db/pan），`compile-sound` 从这些事件生成请求；`mix --run ...` 验计划身份、事件清单、时点/时长与请求一致，再调用原生混音器。处理后文件另留源与预处理收据，不能换文件冒充原源。
7. 渲染/混音从同一份当前方案执行，不另起临时默认配置或声点表。发生新判断先改受影响句群，再刷新派生输入；纯增益微调只重校准/混音，纯音频修订复用原画面payload，不重新画画面。

末端只核当前输出与方案有没有偏离、声音是否完成职责及实际编码问题。`ready` 重新调用正式验收，任意侧文件写 complete=true 不能代替。`pending-review` 只表示等待用户判断，不豁免未做的方法。无法直接试听/连续观看等限制保留，不虚构已做。

这些程序能拦缺项、未校准、计划外调用和过期证据，不能代替选型判断，也不能从系统权限上阻止模型自行运行shell或伪造观察。禁止绕过入口，不能声称已实现无法绕过的审美自动机。新任务冻结新版本；旧任务不静默升级。

当前强约束字段、逐条规则覆盖、素材槽probe和自动失败失效见[强约束协议](enforced-execution.md)，不使用旧任意evidence合同。
