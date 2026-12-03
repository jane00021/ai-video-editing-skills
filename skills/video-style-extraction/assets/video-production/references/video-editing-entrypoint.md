---
name: video-editing
description: 使用指定的已登记风格剪辑或修订新视频，共用内容判断、动效与音效库、渲染混音和验收；允许本期风格微调。需要从新参考建立风格时先使用 video-style-extraction。
---

# 统一剪辑：指定风格，按内容编排

负责新视频与修片。风格包是可覆盖的表现偏好；内容目标、关系与材料身份仍需本期判断。不得将某风格的认可视为当前成片认可。用户当次范围、素材与交付要求优先。

## 入口和依赖

使用 `scripts/production.py styles` 查看准确风格ID，`check --style <id>`核查资源。准确登记以styles命令为准。加载所选profile的designIdentity及设计参考，实际查看其原HTML面板、真实背景、角色字体、人物/资料实景和动态阶段；只有色板与字体路径不构成风格恢复。只加载所选风格，其余包不是默认候选皮肤。用户指定其一就加载该包，不重做风格发现；名称未知或要求新参考时交给同级 `video-style-extraction`。未指定风格时先按当前会话明确选择，不擅自默认XIXI。

唯一共享底座：技能根同级 `.shared/video-production/`。选组前完整读其 [选型执行方法](assets/video-production/references/native-selection.md)、[编排与修订](assets/video-production/references/editorial-decisions.md)、[风格隔离](assets/video-production/references/style-isolation.md)，再读 [统一工作流](assets/video-production/references/editing-workflow.md)、[风格包合同](assets/video-production/references/style-pack.md)、[原生调用合同](assets/video-production/references/native-library-contract.md)。共同方法在 `.shared/editorial-methods/`，按工程冻结副本读CONTINUATION、workflow/invariants和当前所需M1–M8。源库只读。分别安装的两个入口按同一套运行规则工作。

## 创建、继续与局部覆盖

创建独立实例：

    python scripts/production.py init --style <id> --source <新原片> --run <独立目录> --scope full

用户只要样段时改 `--scope pilot --seconds <实际范围>`；修片用revision并在计划标明范围。明确整片授权不因风格默认30秒而停下。初始化仅保存原输入、风格／方法／底座版本、资源绑定和声音简报，不自动完成剪辑。

继续现有工程用 `resume --run <目录>`，读取该工程的style、方法与production-runtime快照，不把最新版风格覆盖旧片。旧格式工程先检查其已有记录，迁移方案及版本写入独立目录，原片不动。

`--overrides <JSON>`只改变本期roles、visualTokens和editingPreferences；不得借覆盖伪造认可或变更工具路径。不写回共享风格。要永久修改风格时由明确风格维护任务更新版本。

## 方法必须进入执行

**所有剪辑要求按[执行条件总表](assets/video-production/references/execution-conditions.md)进入制作关卡，而不是仅阅读建议。** 每条必须映射到当前阶段的真实计划/输入/样片/编码证据或有理由的不适用；制作前缺失不得开做，实际调用不符不得渲染/混音，失败回到责任阶段。优先寻找本地素材或者用户提供的素材，并且再用MG／SVG辅助原生基础动效；不是找不到素材才准使用MG/SVG。新工程使用执行合同v2和冻结的逐条规则书；执行合同只允许规定的当前文件/JSON节点，不接收任意证据。每条方法规则绑定负责状态和实际阶段观察；缺项不得推进。具体接口与字段见[强约束执行协议](assets/video-production/references/enforced-execution.md)。

开工先读[语义分段与禁止循环](assets/video-production/references/semantic-segments.md)。先理解全片，但按约一分钟、语义自然闭合的段落逐段精剪、内部验收、编码，最后拼接；跨段共用已用动效账。禁止轮换前段动效序列，禁止独立任务重复画面/字幕组、同机制或同轮廓；仅真实章节切换等导航动效可例外，旧文档的泛化“有必要性即可重复”不再放行。优先寻找本地素材或者用户提供的素材，并且再用有表达职责的MG／SVG辅助原生基础动效，进入其支持槽；不以素材不足作为使用MG/SVG的前提。画面/字幕/音效/音乐必须随当前口播意义、情绪、作用与真实词点编排。preflight在制作前核当前语义段、跨段复用及素材决策，不能先循环制作再补理由。

**先按方法形成完整方案，再制作，不能先做后补表。** 开工先读共享[前置制作](assets/video-production/references/preproduction.md)：在现有 selection-plan 的每个真实句群中一起落实语义/情绪、原生画面、字幕、声音和音乐；sound-decisions 用 beatIds 接到同一计划。先完成本片人声/代表主声与持续辅声校准，再运行 `production.py preflight --run <工程>`。计划存在缺项时只做材料准备/候选查看/声音校准，不启动整段原生制作和混音。声音请求用 `compile-sound` 从当前计划生成，画面实际 job 必须绑定该句群 renderInput；不临时另写一套声点和布局。质量检查负责发现执行偏差，不代替前置剪辑判断。局部改动只重做受影响计划与证据，已确认且未变的内容按精确复用收据继承。

**必须按[制作状态机](assets/video-production/references/editing-state-machine.md)推进**：全文与风格/当次反馈冻结后，对实际句群依次完成分析→真实候选比较→词点编排→内部样段复查→正式编码→表达复查→可交付。每次推进用共享 `scripts/editing_state.py` 绑定实际证据与ruleObservations；失败退回负责环节，改动使受影响下游证据失效。未经对应状态不开始正式制作或交付，不能先选熟悉动效再倒填理由。内部样段是内部检查，不增加用户审批；已认可且确实未改的片段按精确复用收据继承，不重渲染/重逐帧检查。程序只核顺序、证据身份和明确失败，不认证情绪/审美；观察必须来自真实样片与当前编码。

新剪辑与重剪先读共享 [执行义务](assets/video-production/references/execution-obligations.md)。不能把读过方法、字段通过或实际调用过原生组当作方法已落实。逐项把用户明确画面要求和本期显著表达机会写入 selection-plan.expressionObligations；交付复查必须核当前编码、绘制链及人声优先测量。检查失败就在授权范围内修正，不新增用户审批停顿，不用待审绕过。旧工程保持快照；明确修订时在独立版本记录升级。

## 跨风格复核

开始排案时读[跨风格的句群判断与导出复核](assets/video-production/references/editorial-regression.md)。把本句应记住的原话、并列词点与原件阅读目标接入已有 beat。修片扩展到全片同类事件，保留指定例外。高清派生版逐份运行 compare-export 并在 review-render 核对当前母版与输出；参考文档给出字段和可运行命令。

## 本期剪辑

同片续剪、样片反馈学习或分段测试时，先读 [反馈迁移](assets/video-production/references/feedback-transfer.md)，按工作区 `剪辑任务/接续索引.json` 的原片身份恢复认可版本、当片设置及待改项。下一段必须把适用方法映射到新的句群和当前编码证据，不复制前段组序列/时码；写入skill只算接入，后段实剪后才能报告迁移验证。用户暂不剪片时仅保存接续，不启动渲染。

完整落实 [剪辑判断到编码的执行闭环](assets/video-production/references/editorial-execution.md)。尤其按观看任务选择状态变化，比较真实候选，区分入场过程/稳定阅读，逐项回应本期用户已指出的问题。原生调用或计划字段通过都不证明表达成立。

初始化后先完成本期 `analysis/style-review.json` 和 `selection-plan.json`，允许句群简记。所选风格的整体设计基准、后续角色级修订与本期覆盖分别记录，不以最新主字幕截图覆盖所有字体/构图。不复制旧案例台词或组序列，也不因排除案例而丢失原风格面板的设计证据。

执行资源路径用 `analysis/style-resolved.json`，不要按当前工作目录猜包内相对路径。用户确认的角色字面颜色优先锁定，不能为处理浅背景静默换黑字；先处理允许的阴影、阅读面或原生构图。仅在用户允许背景适配的角色中，按surfaceColors与真实背景成对选择，用共享 `role_surface.py` 检查实际字形区域。主字幕的明确外观约定与其他角色分开处理。


1. 探测并完整理解原声／文案，校正否定数字单位，建立源时间到剪后映射。划句群，写观看任务、真实关系、上下文和情绪，不按每行字幕起镜。
2. 给每个句群写前状态→变化→读稳／恢复与观看任务，比较素材、人物、文字和声音的职责与不新增候选。用当前风格的材质、字级、运动和声音偏好筛选，不能反过来用固定布局改内容。简单句群可简记。
3. 按表达任务在单独画面动效、单独辅助字幕动效、两者搭配、原景/停留之间选择；不强制每句联合选型或配齐两类，不设数量/比例，也不按固定句型触发。不要默认只查画面组；是否深入比较另一类，取决于当前表达收益、可行替代和段落惯性。组合要有各自贡献与阅读主次；单用/留白可简记并复用已有理由，详见共享native-selection的取舍方法。

   查询共享正式及补充目录，按完整选型方法比较真实样片与合同，积极设计画面组和辅助字效的职责配合。显著任务、阅读接管和重复机制不能只写“轻盈克制/统一风格”就定案；比较实际替代与留白，并说明关系、容量、时钟、人物/媒体和风格的优劣。

   按来源UID解析真实入口、合同和输入；核媒体类型、数量、人物几何、时钟／出口、高清与边缘能力。所有风格可选同一全库，不固化组序列或ID白名单。原生组拥有全局布局／人物／容器与运动；作者素材只进入真实支持槽。
4. 先保留竖版口播已约定的独立读区，读 [主字幕位置与安全](assets/video-production/references/caption-safe-zone.md) 及本期caption-placement.json。当前9:16参考目标字顶约71.46%画高，1080×1920约1372，读区约1356–1460；只迁移位置，不继承其他风格字体。资料/人物围绕读区安排，空间不足用原生参数、材料留白或换机制，不能把主字幕下推到平台UI区。

   按本期真实词钟安排入、落、读、退和相邻交接。允许人物主导、资料主导、短时无人像或稳定原景。主字幕固定且自然字形，位置／隐藏接管按style与当前任务；重要语言不丢，所有字按真实墨迹及UI检查。

   **字幕动效不得擅自上置**：只有原生完整动效组本身设计在顶部的字幕动效可以保留顶部位置；其他字幕动效不准放到顶部，不能为给人物或资料腾空间而把中部／下部字效移到头顶，也不能通过整体平移、裁切或缩放观察画布伪装成原生顶部设计。先核原生样片／合同和实际字层位置，再在其原有位置关系内编排；空间不足换组或调整人物／资料。此规则约束动效字幕，不把固定主口播字幕连带改位。详见共享caption-safe-zone。

   安全区覆盖辅助标题、章节和槽内图字；原生局部坐标须核最终合成后的墨迹。已知稳定阅读越界先修复；有意入退场仅凭实际编码、原生时钟及界内读稳证据逐项解释，见caption-safe-zone。不能把“待审”或未完成全字清单当作放过已知问题的理由。
5. 配声前完整读 [声音判断](assets/video-production/references/sound-judgment.md)、[情绪与音画联动](assets/video-production/references/emotion-and-sound.md)、[声音执行与交付](assets/video-production/references/sound-and-delivery.md)。显著情绪要记录当前状态/变化/恢复及采用或克制理由；不能所有情绪只靠静态主字幕或用“风格轻盈”一概留白。使用共享sound工具比较主语义／情绪与辅动作、持续／尾音、留白理由；不继承旧曲目、增益、数量或时点。显著机会需主动判断，不能等用户逐词提醒。混音执行 [声体与遮蔽检查](assets/video-production/references/sound-mix-execution.md)，逐源校准后用 `tool sound-mix` 核真实分轨；不套全片统一低增益，风格轻盈不等于主声消失。动作删除就检查并移除对应旧声音。
6. **强制禁止循环和独立重复**：画面与辅助字幕分别按真实独立出场检查同UID、同机制和同轮廓。仅真实章节导航可凭边界证据重复；“同对象比较、不同任务、换素材、统一风格、写必要性”都不豁免。未中断的同实例同任务连续状态是一次出场；精确保留认可片按继承收据核验。排案、实际调用后和交付共用同一判定。

   在现有beat-sheet、sound-decisions、motion-usage、text-safe-zone记录理由和实际收据。先运行 `validate-edit-plan --run <工程>`，处理风格/读区/缺决策记录问题，再做本期原生样段。该工具检查当前证据和字段，不代替真实选型判断。用共享渲染／混音／检查工具落实，不用“套了风格”冒称实际原生调用。真实编码阶段、邻镜、解码、音画同步与直接视听范围分别记录。

用户要求改词、替字、隐藏某个词或调整其发音时，先按[逐词修订与导出核对](references/word-revision.md)定位画面字幕、口播主字幕、素材原字与声音，逐处登记允许改动的字符和轨道。运行 scripts/check_word_edit.py 对照完整句及受保护层，再对每个正式导出逐项核实画面和音轨。

## 样片集中反馈

样片交付默认用[可编辑样片审核流程](assets/video-production/references/pilot-feedback.md)：同时间线无字底片＋真实字体轨道供角色字号、加粗/斜体、阴影、描边和字距预览，支持全局与本段样式覆盖；指定时间段的真实画面/字幕组搭配及库原样预览，本段/整体意见整批保存。不能放大烘焙视频冒充改字体，不能把选组/保存说成已重渲染。用户明确不要此页时遵从。

继续修片先读工程 `feedback/latest.json`，用共享 `feedback-plan` 建逐项落实账，在独立修订统一执行与核验，不要求用户重述全部意见。当前片覆盖、长期风格候选和通用判断分别维护；认可范围明确后发布适用的风格新版本，旧片时间表与组顺序不成为配方。审核工具扩展不替换当前工程的冻结渲染快照。

## 工具入口

每段完成后运行complete-segment封存真实编码、ready状态、最终检查和实际动效账；后段使用新独立实例及前段完成收据，不能回写前段计划造成证据失效。全片最后运行assembly-preflight核完整有序收据链，之后按原生/编码合同拼接并检查接缝。

每次最终编码之后运行 `scripts/production.py review-render --run <工程>`。编码、语义观察、全部字层、实际动效区间和实际混音须关联当前输出；未知/缺项留在报告。统一encode在可识别工程内自动写这份复查，package-run默认重查，显式待审包用--pending-review并保留缺项。它不新增用户审批或强制逐镜确认，也不认证审美通过。

运行 `scripts/production.py --help`。`validate-edit-plan`核本期风格查看记录、候选依据、表意职责、角色保护和主字幕位置；caption-audit仍负责实际全帧墨迹检查。`native-inspect --uid <source:id>`读取真实目录路由；`render-native`对已读合同且准备好的商业库job调用真实adapter。其他来源须按合同的实际脚本／函数执行，不能猜统一命令。`mix`调用同一原生SFX混音器；完整人声／音乐／FX混合按本期PCM分轨及实际源合同完成。

`tool`转发audit-native、check-resources、build-panel、validate-panel、caption-audit（显式传当前边界）、motion-audit、sound、sfx、manifest、package-run，以及feedback-panel／feedback-server／feedback-plan。先查看对应帮助；初始化／静态核验不认证任意输入自动剪辑成功。

具体读 [共用品质](assets/video-production/references/quality.md)、[高清](assets/video-production/references/native-render-quality.md)、[句群记录](assets/video-production/references/beat-sheet.md)、[声音记录](assets/video-production/references/sound-decisions.md)。不同风格共享精度、alpha、混音、编码与QA；profile只描述表现差异。

交付按用户本期范围；已授权整片在内部必要样段检查后继续。要求先审样段则等待该范围反馈。不额外加素材／字体逐项审批。只改skill的请求不启动剪片。报告HTML，用户明确不要HTML成片页则遵循。未连续看或直接听要说明。此入口不授权发布或发消息。

后续更新按[分层维护](assets/video-production/references/maintenance.md)处理：通用方法、风格、制作工具各维护一处，旧入口不再积累重复实现。

## 公开版安装

解压后保留本 Skill 目录及 assets 内的制作底座，先按 [安装说明](references/public-install.md) 配置你自己的风格、动效与声音。
