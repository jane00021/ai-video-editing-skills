# 跨风格的句群判断与导出复核

新工程沿用当前 profile 的人物、字体、构图、素材面和声音偏好。以下检查附在既有 selection-plan、sound-decisions 和 encoded-review 上；专属字体、纸签、素材框放大倍数、独白预设、速度与音源只取本期约定。

## 排案与实际样片

1. 先确定开头追问、哪一句出示证据、哪个词改变判断、最后回应什么。并列项分别编号到源词和画面；比较固定对象次序，写清量纲、统计口径和出处，揭晓顺序服从原话。把读稳时间留在换镜前。
2. 用本期真人、材料和实际文案查看风格。相邻镜头对看脸、白衣、肩线、窗边、手势和底色。混排看最终字形墨迹中线、字面宽度、长词及窄屏，按角色试材质和对比度。纯装饰角色可按本期选择留白。有审核面板时分别测试选中A、播放B、记意见、切开、刷新返回，按素材ID检查持久记录；记录本机临时入口与持久文件边界。
3. 对照原文填写现有 beat.sourceText、wordAnchors 和 editorialProof。每一条主字幕都要回答观众须记住什么；过渡句可白字。成组判断并列、数字单位、改变结论的否定/条件；同词重复用字符位置区分。在可编辑字幕源层重排颜色，能撤回旧强调。编码后看逐项着色、稳定态以及下一句第一帧。没有字幕强调设计的风格填 plainReason。段内时钟遵循当前工程时基。
4. 讲到真实证据时，记录原件、实际页和源片区间、陈述能证明的事实。报价与收入、结果与操作过程、示意与实录分别标明。本机有多份同名文件时比较原生尺寸和哈希。先交代出处，再按需要从原件向目标区域推近或引用，读稳后交还人物或整页。优先用录屏中同一内容的原生近景，须核正文、坐标对齐及隐私。直接从原件向交付分辨率采样。已有完整可读证据可以整页留屏。最终在实际手机阅读尺寸检查可辨的词、单位、遮挡及字幕读区。
5. 声音按情绪落词、视觉起势、信息就位和装饰分别登记到既有 opportunity。实测源切片主瞬态、声体、尾音与同处人声及音乐；声场变换以本片认可参照为准。修同类问题先枚举全片同类项与保留例外，复核分轨和最终混音。报告须区分文件检查、听感、用户认可。
6. 修片使用当前 baseline 和同类事件索引。重点意见扩展到全片同类，避免单个时码补丁漏改；保留审核通过的动作和指定音源切片。循环检查留用范围与改动范围。所有高清派生版使用本次干净母版查代表局部及每帧时钟；已编码成片在真实播放器经过问题点再交付。

## 字段与入口

selection-plan.exportMode 取 direct（当前主交付直接合成）或 derived（从同剪辑母版缩放、转码、超分等得到）。每份派生输出都在 derivedExports 中列 {"reference":"renders/clean.mp4","output":"deliverables/hd.mp4","report":"qa/hd-compare.json"}。直接母版没有派生文件可用空数组。各条导出先执行下方命令再 review-render；主输出和附加分辨率分别按文件身份核对。故意调色、重编排、插入新图层应先生成包含这些设计的同剪辑参考母版。原封复制或仅换声音使用既有画面码流身份校验。

单个有配色需要的 beat 示例：sourceText 为“检查温度和压力”。wordAnchors 对应“温度”“压力”，已有真实词点时间与证据。editorialProof 如下，offset 从 0 开始按 Unicode 字符计，anchor 为本 beat 的 wordAnchors 下标。
```json
{"takeaway":"检查两个仪表","marks":[{"text":"温度","offset":2,"anchor":0},{"text":"压力","offset":5,"anchor":1}],"parallelGroups":[[{"text":"温度","offset":2},{"text":"压力","offset":5}]],"reading":"none"}
```
涉及观众要读的原件，reading 填 source，evidence 每项填写 source（工程可解析路径）、sha256、pixels（实测宽高）、target（原件左上右下像素）、fact、anchor、readUntil（当前段秒）、treatment（whole/push/excerpt）。阅读复核写入 qa/semantic-review.json 对应 beats[].sourceReadings[]，填 sourceSha256、target、frame、visibleContent（实读出的内容）、readable；frame 来自本次 qa/encoded-review.json 的抽帧。基础探测不证明字体清晰，须实际看。

同类声音修订可在 selection-plan.soundRevisionFamilies 写 reason 和 members；各项 id 对应当前段 opportunity，decision 取 use/silence；指定保留切片用 keep={path,sha256}，与相应 event.preparedEvent 对齐。多段逐段核对，以整个项目索引检查覆盖。由现有 compile-sound 和 mix 绑定真实决定；叠在别的轨上的旧音效还须对照独立分轨与混音复听。

```text
python scripts/production.py preflight --run 工程
python scripts/production.py tool compare-export --reference 工程/renders/clean.mp4 --output 工程/deliverables/hd.mp4 --report 工程/qa/hd-compare.json
python scripts/production.py review-render --run 工程
```
compare-export 逐帧解码，比较显示比例、PTS、帧数与分区亮度/运动；合法静止与相同时间的静止原件比较。返回 2 时，按报出的时间看切口前后、口型及原定动画，修复后重跑。可另用 --roi x y width height 检查归一化局部（例如很小的输入光标）。局部结果单独保存，主交付使用全幅结果。检测对细小字形、色度或轻微拖尾灵敏度有限；字形和阅读仍看实帧。如正常设计导致差异，核对参照和比较范围，保留观察，不删去失败帧。
