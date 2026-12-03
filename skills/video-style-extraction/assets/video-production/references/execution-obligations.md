# 将沉淀方法落实到每次剪辑

先恢复全文论证、句群关系、情绪变化、真实材料身份和观看任务，再查真实原生候选。选型不是先拿几个容易调用的组，再把口播归入这些布局。检查字段不能替代这一步判断。

## 制作前的明确义务

在 selection-plan.json 的 expressionObligations 中逐项记录显著语义机会，以及用户明确指定的画面行为：id、sourceText、viewerChange、decisionReason、decision（native / material-in-native-slot / hold）、explicitUserRequest、requiredVisibleProcess。记录来源词点、真实候选和素材身份可引用已有 beat-sheet，不重复造配方。允许普通解释留白；明确要求的展示不能擅自变成原景或总结标题。

例如介绍一种能力时，要判断观众应该看见该能力产生什么变化；介绍素材库时优先查真实库和演示，不能用无关旧成片替代全部类别；说到当前视频时，保持当前视频的身份。找标识先查用户本地素材。上述是判断方法，不固定开场、手机、logo、组序列或每句必加MG；具体画面来自当次语义和用户要求。

## 编码后的落实证据

qa/obligation-review.json 绑定 outputSha256，items 逐个对应义务 id，记录 observedStateChange、frameNumbers、encodedEvidence:{path,sha256}、nativeReceipt:{path,sha256}、result 和 realization。需要过程但 realization=summary-text-only 时失败。观察必须来自当前编码，不许复制计划中的“应当看到”作为“实际看到”。这类记录仍依赖诚实视觉判断，程序不能理解画面或自动认证好看。

qa/render-chain.json 绑定当前输出，layers 逐项列 id、kind、sourceIdentity、rasterPixels、maximumDisplayedPixels、measurementEvidence:{path,sha256}。sourceIdentity 是源文件与hash；像素尺寸必须来自实际图层/字体/蒙版绘制或探测，不填容器大小。generated-text/vector/mask 低于最大显示尺寸时重新绘制；实拍源有限则记录 sourceLimitedDisclosure，并实际检查同显示尺寸的细节。无损中间层、源原件采样及一次发布编码要求继续适用。

qa/voice-priority.json 绑定当前输出及实际分轨测量，含 measurementEvidence:{path,sha256} 和 speechWindows。每窗记录 fxMinusVoiceDb、musicMinusVoiceDb，以及 limits.maxFxMinusVoiceDb、maxMusicMinusVoiceDb、reason。窗口取真实说话活动区间，不能拿静音或气口计算人声优先。逐事件声体检查既核过弱也核遮蔽；绝对旁白响度按本期源与实际听感确定，不能仅让音效比更小的人声通过。没有耳听不得写听感通过。

## 执行边界

review-render 自动检查以上证据；package-run 的 pending-review 不豁免未落实项。修复在已授权范围内内部完成，不引入用户逐项审批。旧工程保持冻结版本；新版本适用于新任务或明确升级的独立修订。脚本只能拦缺项、身份错误和已测出的失败，无法阻止模型绕开工具或伪造判断，不能承诺绝对不会再出错。
