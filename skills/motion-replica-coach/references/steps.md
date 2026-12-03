# 手把手执行

按眼前任务卡执行对应一节。以下的 P 是本次工程绝对路径，G01 是本批当前组，K 是本 skill 目录；实际命令由 TASK.md 写好，无需让用户填写测量。

## 1. 取得源片与整片观察

运行 init 后，读 project.json 与 overview/frames.json，实际打开 overview/*.jpg。每格标有源帧号与时间；索引记录真实解码时间戳。浏览图只帮助找位置，不能代表看完全部动作。

看完整视频；客户端不能连续观察时，先按镜头切点加密抽帧并明确观察局限，不能声称完整播放/试听过。`frames` 命令可补任何源帧：

```powershell
python "K/scripts/coach.py" frames --project "P" --frames "0,6,12,18" --tag "opening"
```

编辑工程 catalog.json 的 groups 数组，每项如下（这里是结构示例，不是新视频事实）：

```json
{"id":"G01","name":"自行根据画面命名","start_frame":0,"end_frame_exclusive":60,"purpose":"这一镜在表达什么","risks":["字体身份未知","人物与载体交叉"]}
```

帧号从 0 开始，end_frame_exclusive 不包含末端帧。0 到 60 表示 0..59，不是 61 帧。完整组可连续占多个动作阶段；不能把“进入/收定/退出”拆成三组凑数。重叠观察窗口可以保留，但说明原因。

运行 `select --groups G01,G02,G03` 选择本批；如果全片只有两组就选两组。不要补造第三组。

## 2. 切当前组并观察

运行任务卡中的 prepare。它生成 reference.mp4、source-map.json 和参考过程帧。切片保留原片音轨（存在时），本工具不会自动设计新音效。

实际打开参考帧和片段，填写 observations.json：

- facts：只写看见的事实，引用“片内帧 + 对应源帧”。例如“f6人物还很大，f15才缩至左下；f10标题尚在右侧”。
- hypotheses：实现推断。例如“可能是遮罩揭示”，不要写成原作者技术事实。
- unknowns：未知字体、被遮挡照片、听不清的音效。
- phases：进入、推进、可读停留、退出和交接分别发生在哪里，没有某阶段就明确不存在。
- sound：原声音与动作是否关联，未听就写未听。

填写后运行 next，不要只写“已观察”。

最小结构示例（内容是格式说明，必须换成本组实际观察）：

```json
{"facts":[{"local_frame":6,"source_frame":106,"statement":"具体哪个对象在什么位置；引用实际看到的图"}],"hypotheses":["尚待中段帧区分的实现解释"],"unknowns":["字体身份尚未确认"],"phases":[{"name":"enter","start_frame":0,"end_frame_exclusive":15,"description":"实际先后关系"}],"sound":"not-observed"}
```

保留 prepare 已生成的 reference_sha256。示例源帧106、结束15并非新视频事实；先读 source-map 再写。

## 3. 分层、素材、字体

先写 plan.json 的 layers（按从后到前顺序）：每层 id、角色、native/protected/hybrid 实现、输入来源、受限能力。一个对象从后面穿到前面，通常要拆层或按阶段合成。

例如手机：背景、设备外框、独立屏幕、上词、前景人物、下词、字幕；屏幕要被屏幕开口裁切。不能把外框和窗外文字一起裁进屏幕造成双框。

素材操作：

1. 先找原作者提供的原图，或同片更干净、更大的时点。
2. 没有原图时，从参考选清晰时点裁局部。用 crop 命令，原片不改：

```powershell
python "K/scripts/coach.py" crop --project "P" --group G01 --frame 20 --box 40 200 300 180 --name "title-source" --purpose "受保护原字形；还未去背景"
```

3. 打开裁图检查；去背景/做 alpha 后另存新文件，不能把原裁图假称透明素材。
4. source/provenance JSON 记录来源帧、区域和用途。动态媒体保留源区间及内部动作说明。
5. 人物抠像每阶段看头发、手、衣服、物体交叉，不用旧人物蒙版套新人。

字体操作：先检查 Windows Fonts、用户 Fonts、当前项目已有字体。不要无差别重扫所有硬盘。取同一词按候选真实字体渲染，和参考字形并排看，核对字骨/笔画/重心/粗细/斜度/字距，再定字号位置。持续拉伸错误字体不能恢复原字骨。

准确字体找不到：当前基准采用分离字形与 alpha，plan 写 protected、具体源帧和现有词限定。后续换词使用可取得的字体做独立适配，明确差异。

当前阶段先输出清晰收定构图，自行检查素材、文字与层级；占位图只能做内部定位，不算最终复现。

plan.json 的一层格式：

```json
{"layers":[{"id":"phone","role":"设备载体","implementation":"native","source":"实际参考帧的白边测量，写证据路径","limits":"目前只验证参考画幅与现有屏幕；其他尺寸未测"}],"protected_asset_limits":[],"replacement_tests":[]}
```

native 表示自己画的几何/文字；protected 表示沿用的原字形/照片/局部媒体；hybrid 表示组合，需要说清各部分。不要为了填表把所有层都写 native。

## 4. 测量动作，统一时钟

打开 source-map.json；唯一对应关系是 local_frame → source_frame → source_pts。所有媒体、图形、文字和声音共用片内时钟。

在 measurements.json 写 tracks，每个重要动作对象至少写：layer_id、samples、interpolation_reason。samples 用片内帧号，含 x/y/w/h/rotation/opacity（测不到的项可省略并说明）。说明测的是完整物体还是可见范围。

先找开始动、改变方向、收定、退出等转折，再补中段相邻帧。看不清就加密：

```powershell
python "K/scripts/coach.py" frames --project "P" --group G01 --frames "4:19:2" --tag "entry-dense"
```

4:19:2 表示片内 f4/f6/.../f18，终点不包含。不同对象不同事件，不将总时长平均切块。

例：四个相邻时点宽度分别 534/484/434/384，支持近似匀速缩小；不能仍默认 easeOut。标题比设备晚收定，就用独立进度。

measurements.json 的结构示例（来自历史方法说明，不是新视频应抄的数值）：

```json
{"coordinate_system":"当前参考原画幅，左上角原点；片内帧从0开始","tracks":[{"layer_id":"phone","samples":[{"frame":3,"w":534},{"frame":6,"w":484},{"frame":9,"w":434},{"frame":12,"w":384}],"interpolation_reason":"样本宽度差接近恒定，因此这段先采用线性，再用其他中间帧验证"}]}
```

sample 还可写 x/y/h/rotation/opacity；坐标与被遮挡的可见框区别写在轨迹说明里。别为了字段完整编造无法测到的项。

模板匹配/颜色连通域可帮助测量，但遮挡、相似纹理和字幕会误匹配。看实际匹配框，异常点先查原因，不能把低置信度轨迹照单全收。

## 5. 渲染

优先复用已有正确的媒体读取、alpha 合成、真实编码与测量函数。先读 references/local-examples.md 再按实际机制取用。

基础层可用 render_layers.py，先读 scene-format.md。复杂机制编写本工程专用渲染函数 `draw(frame_index)`，与真实片内时间对应。取随机纹理时固定种子。

源码和参数在本工程 src/ 与组目录；输出分版放本组 renders/。不覆盖旧版/认可版。基础渲染器只支持恒定帧率；遇到可变帧率时按 source-map 时间戳写专用渲染器，或先明确做另一份规范化工作源并重建帧映射，保留原片。

默认以参考画幅复刻，先不拓展横屏。不能把填上空白/拉伸整张图称为另一画幅适配。

## 6. 编码后对照、修正

运行任务卡 check，明确当前输出和影响输出的源码/参数。脚本绑定输出、参考、源码及素材摘要，完整解码，生成同一时间点的帧图与同钟对照页。

```powershell
python "K/scripts/coach.py" check --project "P" --group G01 --output "P/groups/G01/renders/r01.mp4" --inputs "P/src/render.py" "P/groups/G01/scene.json"
```

打开新生成的 qa/版本/comparison.html（启动 serve 后用 HTTP URL，不能用 file:// 来判断浏览器兼容）。点击播放时确认真的出现视频画面和进度。

页上的时间不做归一化拉伸；输出时长错了就显示/修正。恒帧率可按帧步进；可变帧率按钮会用真实参考 PTS。双视频同步是浏览器尽力同步，精确逐帧判断以解码配对图为准。

逐项填写新 qa 目录的 review.json：实际看了哪些图/视频，字体图片、层级、运动、交接各怎样，具体差异是什么。声音单独记录。看不到/听不到就 uncertain 或 not-observed，不把静帧当连续播放。

某项 revise：写 issues，包含帧号、layer_id、症状、原因假设、修改文件和下一步。修改 → 真实重新编码 → 再 check。旧 review 不会自动继承到新输出。

当观察能力不足以验证核心运动/音效时，交付当前可见成果并清楚写待核验；不要无休止填写报告，也不自称高保真通过。

## 7. 替换和交付

当前原素材基准稳定后，对声称支持的接口逐一实际替换。文字要实际变字形，图片要真正变像素；不能只改参数文字而仍用旧 PNG。新人物必须重做当前视频蒙版。不要把换内容版本的差异混回原素材基准。

三组一批的结果包括：可播放基准/参考对照、可运行源码/参数、素材/字形来源和可编辑边界、实际检查范围、剩余差异。没有用户明确认可的当前版本不写 user-approved。

本工具只辅助复刻小循环。最终可复用模板、真实新口播/新素材/声音试剪、封装和独立冷启动依照 motion-template-factory，不能因本地三组通过就跳过。
