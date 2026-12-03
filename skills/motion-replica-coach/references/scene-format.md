# 基础分层渲染器怎么用

这是简单图片/矩形/文字和载体动作的起点，**没有自动分析或自动生成高保真动效的能力**。不支持的特殊机制按参考编写本项目源码，不降低机制。

prepare 会生成当前组 scene.json：width/height/frames/fps 来自真实参考，layers 留空，不能空片导出。先填 plan 和 measurements，再把实际素材、层级、测量放进 scene；两者有变化一起更新。

```powershell
python "P/src/render_layers.py" --scene "P/groups/G01/scene.json" --output "P/groups/G01/renders/r01.mp4" --audio "P/groups/G01/reference.mp4"
```

参考没有音轨时去掉 --audio。新输出换 r02、r03，不覆盖旧版。编码后继续运行任务卡的 check，包含实际使用的脚本、scene、额外字体/外部依赖。

## 层格式

scene.layers 按后到前合成。以下是格式例子，坐标/帧号不是新参考事实，不要照搬：

```json
{
  "id":"photo-1", "kind":"image",
  "file":"assets/实际图片.png",
  "source_note":"源片G01片内f20裁图；保留图中固有文字；只支持本图",
  "start_frame":3, "end_frame_exclusive":30,
  "x":40, "y":200, "width":300, "height":180,
  "clip":{"shape":"rounded","radius":18},
  "keyframes":[
    {"frame":3,"x":720,"opacity":0,"ease_to_next":"linear"},
    {"frame":9,"x":40,"opacity":1},
    {"frame":25,"x":40},
    {"frame":29,"x":-320}
  ]
}
```

- 文件相对于 scene.json；也可写真实绝对路径。alpha 沿用图片自身透明度。
- x/y 是未旋转矩形左上角；旋转绕其中心，单位度。裁切位置不会自动从参考推断。
- keyframes 的 frame 是片内整数帧，按序排列。每属性独立插值，省略属性不会被其它关键帧重置。
- ease_to_next 可为 linear、hold、ease-out-cubic、ease-in-out-cubic；按实测选择，默认 linear。
- width/height 是实际绘制尺寸；保比例需要自己计算。缩放整张图片不会自动模拟视差、透视、内部裁切或景深。
- clip 支持 ellipse 或 rounded；mask_file 是与原素材同尺寸的灰度蒙版，白色保留。

## 原生图形

```json
{"id":"strip","kind":"rect","x":20,"y":200,"width":620,"height":90,"radius":20,"fill":"#c82f45","outline":"#ffffff","outline_width":2}
```

## 真实字体文字

```json
{"id":"title","kind":"text","text":"本次真实文字","font":"C:/Windows/Fonts/实际存在字体.ttf","font_size":72,"fill":"#ffffff","stroke_width":2,"stroke_fill":"#222222","x":30,"y":120}
```

必须实际存在的字体文件；脚本检查缺字，不静默回退。TTC 可用 font_index（默认0）。本渲染器未实现精确字距、复杂金属纹理、真实3D/特殊书法材质；需要时扩展绘字函数或使用有来源的受保护字形，声明范围。

## 局部图片序列

```json
{"id":"screen","kind":"sequence","files":["assets/screen-000.png","assets/screen-001.png"],"source_note":"参考手机内部逐帧矫正素材，保留屏内自身运动；排除了外框和窗外字","start_frame":3,"end_frame_exclusive":5,"x":80,"y":240,"width":300,"height":500}
```

从 start_frame 起依次读取，source_start_frame 可设序列偏移。数量不足报错；只有确实需要静止末帧时显式 hold_last=true。不能把带整组动作的全屏参考序列称为独立重建。

## 编码和声音

所有帧由 frame_index 直接计算，重播不依赖运行时长。默认 H.264/yuv420p/faststart MP4。--audio 仅保留真实输入音轨，不会自动识别/设计音效，也不证明音画对齐；需实际听和对照。

VFR 参考会明确拒绝使用此恒帧率渲染器。coach 本身保留真实源帧 PTS；专用渲染器按该映射输出，不得把平均 fps 当真实每帧时间。
