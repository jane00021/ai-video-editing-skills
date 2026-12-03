# 首轮完整面板与本轮方法复盘

## 必须同时看见的内容

1. 参考原片/图片、截帧时点、直接观察与适配决策并列；查看范围真实。
2. 完整主题色、每色职责及实际配对；在口播示例里看到至少主/辅/强调角色如何协同，不能七块色卡加一张全深蓝字图。
3. 纯背景/材质样片，说明光感、颗粒、柔光、边缘/圆角、透明与投影。屏幕里的卡片透明材质不等于人物窗要加同样模糊，保留真人可读性。
4. 字体角色表及真实中英样张：mainCaption/auxiliaryTitle/cardTitle/bodyLabel/smallNote。主字幕还要常规/强调两个色角色；文字样式独立于字体名。中文/英文对应实际文件、内部名、真实字重、TTC faceIndex、自然比例、字号基准、墨迹上限和位置。
5. 真人口播剪辑实景（不是网站工作台截图）：主字幕、辅助字/资料标签、人物与背景同时可见；标明各部分字体/颜色/职责和是否示例文案。优先用当前真实输入；没有新口播时只用用户当前明确允许的演示素材；缺输入就标缺项，不读取旧测试人物，不假称词点／语义已验证。
6. 基础库一个完整画面组＋一个字幕组：名称、来源限定UID、原始库演示、本次换肤可播放编码、真实入口/参数/收据、支持与不支持项。原版按目录预览hash，不能把自己重绘的before叫库内原样。静帧不能代替动态示例。
7. 声音库/BGM/native mixer绑定与角色方案；是否已实际配声、试听。panel默认视觉可无声，声音不凭口头“绑定过”作证明。
8. 下一步与审核范围：默认当前完整面板待审；用户明确给出的更广范围授权优先，不新增审批门槛。内部勾选/浏览器标记不是用户认可。

## 为什么此前多轮返工，怎样避免

背景和字体的新参考判断及首交复核见 [背景与字幕证据复核](background-and-type-review.md)。在实际面板中同时看纯底和原生构图，不把低对比硬圆环当成所有磨砂背景；主字幕的底框也必须独立核验。参考宣传标题与口播字幕应区分，中文迁移要写清提案依据。

- 固定旧风格：把旧IP黑描边带进无描边参考。方法：每项字段都有证据/用户要求/提案来源；参考不支持的旧习惯不能默认继承。
- 形容词代替像素：把柔光磨砂理解成降饱和，改成灰蓝。方法：先重建可见色场与材质独立样本，再接入原生槽检查；颜色身份与表面处理分开。已认可图直接使用，转换仅限必要画布适配。
- 看不到搭配：色板完整而样图所有文字同色。方法：在同一口播阅读任务上展示标题/说明/强调/背景的色彩分工，控制字幕色数；检验真实大小下主次与对比，不能靠多颜色堆砌。
- 字体只有名字：Arial汉字回退、Regular过细、用描边伪造粗重。方法：检字体内部名/face/字重和覆盖，真实样本同内容同字号比较；角色各取合适分量，不把“高级”直接等同细或粗。
- 演示跑成网站：工作台UI不足以看口播字体。方法：审核载体可以是网页，但被审核对象必须是真人口播画面。示例不能替代内容合适性，明确原生布局和素材内部排版各自归属。
- 原生调用名不够：整体缩放UI虽用了基础primitive，未展示用户要的完整画面组。方法：选择保留人物/资料关系的完整原生组；原版可追溯，换肤参数和动作阶段都可见。
- 修一处丢一块：新页面遗漏主题色，旧样张还显示旧字体。方法：每个风格一个稳定入口，章节与manifest为不变交付合同；修订时查字体/颜色影响的所有资产和文字，保留旧hash快照。
- 静态检查当能力认证：目录字段≠引擎可跑。方法：资源文件hash、符号/CLI、selected两组真实渲染、声音mixer小调用分别验证。静态全库审核不夸大为全库新输入成功。

## panel-manifest 1.0 数据合同

顶层：schemaVersion=1.0、styleId、title、profile（path/sha256）、references（[{asset:path/sha256, observation, kind:image|video}]）、palette（[{role,color,use}]）、background（asset/说明）、roleSamples、talkingExample、motionSamples、sound、resourceCheck、review。

roleSamples 每项含role、label、sample（path/sha256实际渲染图）、fonts（实际文件记录）、style（字号/颜色/描边/阴影/画布基准的对象）；五个role都要有。无独立cardTitle可与bodyLabel共用字体但仍说明该角色；英文不适用时说明，不伪造回退样张。

talkingExample 包含asset、receipt（均文件记录）、captionRole、colorUse（颜色角色说明）、scope（静帧/演示文案/词点范围）。布局/运动归属写receipt。

motionSamples 至少两项：kind=visual或subtitle、uid、label、original、adapted、receipt（文件记录）、routeFiles（入口/合同等文件记录）、limitations。一个visual＋一个subtitle；uid来自资源检查绑定的目录。原样须匹配目录该UID预览，adapted匹配原生渲染收据及本期参数。

sound.status=bound-visual-only或scored；bgm/sfx/mixer路径已通过resourceCheck，notes说明计划/未试听。无声不强行配一个无语义叮声充数。

resourceCheck 是check_resources.py报告文件记录。review 包含status=awaiting-user-review、scope、continuousViewing、directListening、browser（status=passed|limited，notes），limits。passed必须有实际打开及媒体交互证据，HTTP200单独用limited。

每个图/视频都用hash记录；构建器使用相对URL和hash查询参数避免旧缓存。完整记录写panelManifest和state；机器检查不判断高级感或风格相似度。
