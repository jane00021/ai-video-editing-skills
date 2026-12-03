# Editing state machine

本状态机用于新剪辑及独立修订。状态按**实际句群/受影响片段**维护；不是每条字幕一个效果，不增加用户逐步审批。先理解全文，再为句群分析情绪、信息关系、叙事作用和观看任务。没有明显情绪也要说明中性/留白原因。

| 状态 | 放行所需实际产物 | 失败后回到 |
|---|---|---|
| intake | 冻结全文理解、原片、当次要求、风格与修改范围；绑定真实文件身份 | 原片/风格变更开独立实例 |
| analyzed | 原话/区间、primaryTask、关系、情绪强度及理由、观众前后理解、材料职责 | analyzed |
| compared | 与本句任务相关的真实原生候选；实际看过的样片及观察/取舍；选中项与另一相关机制比较，并解释留白取舍 | compared；任务理解错误则analyzed |
| choreographed | 前态→变化→读稳→下句接力，真实词点；画面/字幕/声音分工、原生/最终位置 | choreographed；机制不合适则compared |
| pilot_checked | 内部短段的语义、情绪、选组、风格、构图、时点逐项观察；实际画面证据 | 对应失败层；不以技术成功代替 |
| rendered | 当前输出SHA、实际原生收据与高清绘制链 | choreographed或实现修正后重做内部检查 |
| reviewed | 当前编码的语义、情绪、选组、风格、构图、时点、声音全部有观察和证据；入/落/读/退及邻镜 | 内容/机制/时点/实现各回对应状态 |
| ready | 输出未变，当前delivery-review完整；直接试听/连续观看/UI实测等真实限制保留 | 存在失败就不得ready |

**仅填齐字段无法证明审美正确。** 机器核顺序、任务标签是否相符、真实UID、文件/子节点SHA、失败和失效关系。它不能判断“问号是否真的吊起期待”，也不能识破不诚实填写的观察。助手必须实际看候选、比较并看编码。对设问不能仅以“有推近、有字”判成功；对过程不能以静态摘要代替。相关候选比较至少包含选中机制及另一确实承担本句任务的机制；不硬性追求组数量或把所有句子装满效果。

批量制作前必须先完成[前置制作](preproduction.md)：各句群的画面/字幕/情绪/声音/音乐在同一方案中决定，完成本片代表声点校准，再过preflight。状态推进不能替代这些判断。ready会重新调用正式验收，不接受仅由侧文件手填complete=true；原生成片/混音入口缺状态也拒绝执行。

## 实际入口

共享scripts/editing_state.py；也可production.py state转发。production init自动创建空状态，随后登记真实句群。

    python scripts/editing_state.py --run <工程> register --beats b01 b02
    python scripts/editing_state.py --run <工程> context --evidence <全文与风格范围JSON>
    python scripts/editing_state.py --run <工程> advance --beat b01 --evidence <当前阶段产物JSON> --pointer /beats/0
    python scripts/editing_state.py --run <工程> status
    python scripts/editing_state.py --run <工程> fail --beat b01 --return-to compared --reason <实际失配原因>
    python scripts/editing_state.py --run <工程> guard --stage ready

手动接入独立修订先init --beats；不能在已交付旧工程写一份状态追认为通过。

context需source/style/authority真实文件记录、wholeRecordingSummary、scope、affectedBeatIds。advance自动只进入**下一个状态**；各状态字段以脚本REQUIRED/CHECKS为准，引用既有selection-plan、声音记录、原生收据与QA，不重复写一套理由。evidence可用JSON Pointer引用既有文件的单个句群；SHA绑定对应子节点，其他句群变更不会连带失效。普通文件记录为path/sha256；子节点记录另含pointer，其SHA为排序键、无空格、ensure_ascii=False的UTF-8 JSON摘要。直接给advance传--pointer会自动计算。

所有候选的preview为真实样片或实际观察证据记录；viewedObservation和tradeoff写具体看到的运动与取舍，supportsTasks必须包含分析所得primaryTask。不相关双卡不能充当疑问候选。新字幕位置为top时，必须有nativePosition=top及真实nativePositionEvidence；不能上移普通字效规避规则。

pilot_checked/reviewed的checks每项包含result=pass、observed、evidence文件记录；任一表达失配用fail退回，不填“待审”放行。rendered引用output/nativeReceipts/renderChain；reviewed必须绑定相同output；ready引用output/deliveryReview/limits。声音的实际听感、连续视听和平台UI范围要如实单列；不能把无法试听写成通过。内部检查不必等用户确认，用户要求样段时只交相应范围。

## 返工和复用

revise或fail指定第一个需重做阶段，保留其之前有效证据、删除该句群后续有效门禁并把原记录存入history。文件/子节点或其引用素材SHA变化后，status/guard/advance都会拒绝沿用陈旧证据。语义/情绪判断错回analyzed；选组不合适回compared；词点/构图/位置/声点编排错回choreographed；绘制/字体/边缘/混音执行错修实现并重新内部检查和编码复查。变更了全文/风格/授权范围，开独立修订，不用重绑context绕过旧状态。

已认可且未变的片段可用inherit --beat <id> --evidence <继承收据JSON>，不重渲染/重逐帧检查。收据必须含approvedOutput、approvalEvidence、unchangedReceipt与range；unchangedReceipt绑定原/新实际payload相同SHA、精确range和packet-copy或decoded-hash方法。程序只核证据一致性，不推断用户已认可。新片段、修改段、接缝仍自行检查；已继承片段发生修改后退回analyzed，不能借旧认可跳到编码。不同句群独立推进，不因一个失败重做全部。

## 执行边界

新建工程的production render-native要求choreographed；production encode --purpose pilot要求choreographed，正式encode默认delivery要求pilot_checked；package-run要求ready，pending-review不能绕过状态。独立图片/音效素材准备可提前做；这些不是整片已编排的证明。其他渲染后端/直接ffmpeg同样必须先调用guard并附到实际调用收据；不得绕开路由执行后再倒填状态。

旧工程使用冻结快照，不自动升级。此次只更新共享方法/路由，不修改原生引擎、风格包或现有成片，不把现有被否定片段标ready。状态文件不是防篡改权限系统：终端能绕开工具；其作用是提供明确、可检查的必经步骤与失败记录，不能承诺绝对不会再出现错误。

## 强约束v2接入

全部方法具体规则由冻结的policies/editing-rules.json绑定负责阶段。advance必须含当前阶段ruleObservations，status/guard重新验证来源与完整性；不能手写状态标签跳步。生产入口只guard当前语义段，未来段保留提纲不阻塞。require/advance/最终review失败记录责任环节并失效受影响下游。阶段规则、精确媒体槽和完成收据见[强约束执行协议](enforced-execution.md)。
