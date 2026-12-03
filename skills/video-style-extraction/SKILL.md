---
name: video-style-extraction
description: 从参考视频、图片或风格描述提炼可复用风格包，记录视觉、运动、节奏和声音偏好，使用共享制作底座交付完整风格HTML并按反馈修订。已登记风格剪新内容转 video-editing。
---

# 风格提炼：形成可被统一剪辑调用的风格包

职责是观察、提炼、验证和维护风格；不复制内容剪辑或渲染器。新风格首份交付仍是完整HTML面板，包含角色字体／颜色应用、独立背景、真人口播构图和画面／辅助字两个原生动态微样。用户当前阶段及已给授权优先。

## 共享依赖与参考

工具使用 `scripts/production.py`，与同级video-editing读取同一 `.shared/video-production/`。先读共享 [面板合同](assets/video-production/references/panel-first-method.md)、[背景与字体](assets/video-production/references/background-and-type-review.md)、[落实细节](assets/video-production/references/style-implementation.md)、[库合同](assets/video-production/references/native-library-contract.md)和[风格包合同](assets/video-production/references/style-pack.md)。这些文件用于新风格，不默认带入XIXI／Zip／Thanex任一皮肤。

## 提炼与验证

先读共享[风格隔离](assets/video-production/references/style-isolation.md)。发布包必须含styleId一致的designIdentity/设计合同：色场比例与职责、实拍承载、人物资料关系、角色文字、运动语法及不适用条件，链接所选原面板/参考及hash。不要只保存色板和文件路径。主字幕的后续截图只覆盖该角色，未改字段保留已确认设计基准。


1. 核验参考身份，读完整结构及代表运动阶段，标实际查看时段。区分直接观察、推断、中文适配建议和用户指定，字体未确认就写未知；图片不证明运动。
2. 分开底色／渐变、柔光、几何纹样、表面纹理；区分主字幕、辅助标题、卡片题、正文、标签／注释。每角色记录真实字体文件／face／字重、颜色、描边、阴影、底框、自然比例和位置逻辑。参考没有的深色底框、粗边或阴影不为了保险自动增加。

   同时记录浅底、深底/品牌色场与实拍上的可读配色。允许背景适配的角色用surfaceColors列出本风格允许的normalCandidates/emphasisCandidates；不要让默认白字直接落到浅背景。使用共享role_surface.py核实际底图/原生字形alpha，仍须查看真实编码；不把颜色表、字体文件存在当作已经应用可读。
3. 提炼可覆盖的editingPreferences：哪些语境偏向何种构图、动作气质、密度、停留、声音与阅读交接，并说明理由和不适用条件；不写每句一个效果、固定组序列、旧样片时码或固定增益。
4. 对照整个真实动效库能力，选合适的完整画面组与辅助字幕组，在独立实例实际换肤并保留原生编舞／时钟／蒙版及收据。纯背景与实际口播构图、原版和换肤动态都进入同一完整HTML。素材设计不得接管全局原生机制。
5. 用本期用户材料或明确允许的演示素材，不自动读取旧测试人物、字幕或产品图；缺关键演示输入时先完成其余提炼并明确缺项，不能用历史个人试剪补齐。演示只证明风格样式，未验证新台词的语义与词点就如实标记。
6. 当前声音库／BGM／mixer共用，面板可以bound-visual-only，写声音职责和未试听范围。渲染、高清、alpha合成、混音与编码同video-editing；不为每个风格另建工具分支。
7. 检查所有受修订影响的字体、配色、背景、原生图／动态、文字说明和hash同步；同一风格稳定HTML入口，保留版本及具体认可范围。用共享build-panel／validate-panel，不把JSON或HTTP通过当审美成功。

## 注册与交给剪辑

用 `scripts/draft_style.py --id <风格ID> --name <名称> --run <独立设计目录>` 建空白风格合同。未知项保持未知，不能拿别的风格自动补值。填真实资源和判断后，使用共享 `register-style --profile <profile.json>` 发布带版本的风格包；同ID增加版本，保留旧包。只发布明确引用的纯背景／字体等可复用文件，不把整个设计或试片目录打包。

风格包不放个人测试视频、旧台词、句群表、人物、测试截图、nativeMapping输入、曲目／声点表。原风格HTML面板和对标是设计证据，可由设计合同保留外部路径/hash按需查看；不复制其中示例人物/台词为执行默认。审批及测试证据放设计工程，不加载为日后默认。status逐项写已认可／指定／提案／待审，不把面板和边缘规则认可扩大成整片认可。

新参考默认流程：内部完成完整面板→用户审核／修订→面板确认且有实际口播后，由video-editing接手约30秒完整句群样段→样段审核。用户已明确授权整片或不同范围时按授权，不重复确认；面板认可本身不等于全片授权。只请求维护skill时不剪新片。

样段审核使用共享[集中反馈闭环](assets/video-production/references/pilot-feedback.md)：让用户在真实无字底片上预览字号、按段指定库内画面/字幕组搭配并整批提交意见。保存是修订要求，不是成片认可；后续把已确认的长期选择发布为本风格新版本，保留适用条件与反例，不复制试片时间表或组序列。已确认面板的角色字色默认锁定，不能为浅背景自行换成黑字。

以后用户“用某风格剪这条”直接交统一剪辑加载styleId，不再走风格发现。局部某期调整留在工程overrides；只有明确长期更新才改风格包。

后续更新按[分层维护](assets/video-production/references/maintenance.md)处理：通用方法、风格、制作工具各维护一处，旧入口不再积累重复实现。

竖版主字幕位置采用共享摆位政策并由工程冻结；风格只定角色外观，不因面板构图临时把主字幕推到屏幕下端。交接统一剪辑时同时给profile、设计基准、分项变更状态和原面板，不能只交一个颜色配置。

## 公开版安装

解压后保留本 Skill 目录及 assets 内的制作底座，先按 [安装说明](references/public-install.md) 配置你自己的风格、动效与声音。
