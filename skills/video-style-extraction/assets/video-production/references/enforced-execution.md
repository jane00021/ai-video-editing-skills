# 强约束执行协议 v2

## 从启动即执行

新工程冻结底座1.4.0、所选风格和共同方法。旧成片、旧运行快照、源引擎不改。当前只修skill不启动剪片。用户整片授权不新增逐段审批。

1. init按原片SHA查工作区剪辑任务/接续索引.json并核continuation真实原片身份，自动写feedback-discovery/feedback-memory。索引声明hash过期时读取当前真实文件并绑定其hash，原片身份不符或文件丢失阻断。续剪不得靠不写feedbackTransferRequired跳过。反馈改变后refresh-feedback并重新判断受影响句群；不将自动导入等同已落实。
2. 先理解全文、转录校正、论证情绪路径、观看任务及语义边界。analysis/source-probe.json有sourceSha256、streams、timeMapping、transcript(path/sha256)。本片倍速/音高来自授权，1.1只属本片，不变成别片默认。当前source-probe和voiceBrief必须同源。
3. 首段selection-plan.segmentExecution声明完整语义段列表（id/beatIds/semanticBoundaryReason/timelineRange/status），范围连续；只有当前active。每段约一分钟但允许自然语义边界，不硬切。当前durationSeconds为本段长度，词点及编码用本段局部时钟，全局位置由timelineRange保存。
4. 仅当前段beats准备完整分析、候选、编舞、声乐方案；未来段可只保留全文提纲。guard和validate-edit-plan只核当前段，声音机会/编译/混音不得跨段。新段必须独立实例；前段ready后complete-segment生成不可覆写收据，下一实例的segments前项引用completionReceipt。前段不能只写complete；真实output/review/usage/state/plan及递归前驱都核身份，动效账直接从这些收据的实际usage生成。最后assembly-preflight核所有收据有序完整后拼接，仅复查新接缝。
5. analysis/execution-contract.json由execution-contract命令生成，12类职责只能引用SPECS规定的规范路径和JSON节点，failureReturn由程序决定。不是人工任意application+文件。材料/声乐/原生输入变更后重建受影响合同；状态机改变本身不会使合同假过期。
6. preflight成功后才正式原生制作/混音。实际job的UID、路径、SHA必须是当前段的选择，音效请求由compile-sound从当前sound-decisions派生。encode核当前段状态、方案和输入时长；其他来源后端执行前同样调用guard和preproduction.require，真实调用收据绑定当前输入及注册源码，不用自绘全屏替代。独立素材、候选预览、slotProbe和代表声校准可提前，它们不能宣称正式制作已完成。

## 每条剪辑规则的阶段条件

policies/editing-rules.json覆盖全部共享剪辑方法段落，逐条保留原文、出处、行号、phase与failureReturn；它随底座冻结，引用的方法变化即失效。原方法全文仍为选型/编舞/声音判断依据，不以大类替代细则。

advance在analyzed/compared/choreographed/pilot_checked/reviewed阶段需ruleObservations:[{ruleIds:[...],result:pass|not-applicable,observed,evidence:{path,sha256},notApplicableReason?}]。同一观察可覆盖同一来源中确实一起检验的相关规则；不得跨不同方法文件一笔带过。观察应具体到本句与当前样片，不得复制通用“已遵守”。不适用须有本句不适用理由；用户明确要求不得用不适用撤销，除非有当前用户变更依据。

证据来源由阶段限定：分析使用当前转录/源探测/授权；比较使用真实候选预览和原生合同；编排使用当前词点、实际job、声乐和字幕位置方案；内部检查使用真实样片截图和校准测量；编码复查使用当前编码登记的帧、混音、绘制链、播放器及反馈证据。任意无关文件、未来样片、旧输出不放行。程序能核来源和完整性，不能识别不诚实观察；必须实际查看，不能声称自动保证审美。

## 素材必须是有效输入

每句materialDecision含strategy、reason、searchRoots、searchEvidence(path/sha256)、sources及auxiliaryPlan。搜索证据含roots/queries/results（允许真实空结果）。优先寻找本地素材或者用户提供的素材，并且再用MG/SVG辅助原生基础动效；auxiliaryPlan必须决定use或hold并说明表达职责，不要求每句堆装饰。

nativeChoices.mediaBindings逐项含source(path/sha256)、inputPointer、nativeSlot、mediaType、contract(path/sha256)、slotProbe(path/sha256)。contract必须是目录为该UID登记的原生合同；槽名必须存在target.media_slots/current.media_slots/parameterProfiles.slotOwnership，或contractSlotPointer精确指向合同中的同名槽声明；输入路径必须在这个真实槽下，不能metadata/notes。商业组用/config/media/<slot>/path等真实格式，其他组按原生slotPath（例如visual.document）保留。

slotProbe核同UID/同槽/同媒体类型/同inputPointer，引用input/output/nativeReceipt/consumerSource（真实源引擎内文件）、frameNumbers/consumedPointers/observed。输入须与当前job一致；图片不冒充视频，SVG不冒充原组未支持的格式。原生槽能力不明时先做独立试调用并查源，不填不存在槽名通过。最终实际收据仍须对应当前job；slotProbe不能代替正式片段的编码检查。

## 失败即回到责任环节

新增检查统一返回failureReturn。生产require失败自动删除当前受影响句群从责任阶段往后的门禁，保留历史并登记issues；缺分析/反馈回analyzed、选组/材料/重复回compared、词点/声音/job回choreographed、内部质量回pilot_checked。后续guard拒绝继续，修复后通过真实复核才能清理blocker，已失效阶段仍须重做。advance自身失败也记录责任阶段，不能凭手写状态跳步。最终review失败退回并保留问题，不以pending-review放行。

原始认可且未变片段只用inherit核认可证据和packet-copy/decoded-hash精确范围。exactApprovedReuse布尔字段禁用。静态主字幕不做动效；非原生顶部设计的字效不得上移，逐层nativePosition/finalPosition及原生顶部证据都必填。

声音保留语义、情绪、运动三轴与主辅/持续/尾音/留白理由；当前人声校准、声体/音乐遮蔽、原生事件时点时长、音乐候选与实际PCM必须过既有专用检查。高清看峰值显示像素、源采样、字体/蒙版/alpha及当前编码；不以1080容器或高码率替代。交付仍核真实播放跳转和新接缝；未直接听/未连续看如实单列，不伪造。


同一语义段的程序性规则可集中写一次阶段观察集；各句群用ruleObservationSet:{path,pointer,sha256}引用该阶段JSON子节点，节点必须带当前segmentId、完整active beatIds和ruleObservations。后续阶段用不同JSON节点，避免新增后段观察使已核验阶段失效。分析/候选/词点/构图/声乐仍逐句群实际决定；集中观察不能撤销这些既有字段和真实样片条件，不重复抄写整套规则文本。

init还会把入口规则、当前风格designIdentity和冻结共同方法中的判断要求合成analysis/project-rule-book.json；运行过程中不能通过删项目规则书只用公共大类。以本工程规则书的实际数量和来源为准，不把某次统计数冻结为目标。

下一段使用init --previous-segment <前段segment-complete.json> --run <新独立实例>及同一原片/风格。入口自动核前段收据并推进下一active、继承已封存前驱，不能手动清空前段动效账。未来beatIds只是范围声明，完整分析和实际配置只编写当前段。


## 画面与字幕的创作自由（1.4.1）

按native-selection的取舍方法允许单画面、单字幕、搭配、原景停留，不强制逐句联合选型或四案比较，不设字幕数量/比例。未新增层可复用已有理由；实际采用层仍核职责、真实入口/素材、词点、阅读和编码证据。整段没有独立字幕组本身不是警告或失败；也不能以此为由默认忽略字幕库，需在有表达收益或惯性问题时比较真正适合的载体。程序不以动效类型数量替代审美判断。
