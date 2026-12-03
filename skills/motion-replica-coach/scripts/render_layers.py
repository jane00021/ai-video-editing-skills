"""Small deterministic raster compositor. Extend/replace for mechanisms it cannot express."""
from __future__ import annotations
import argparse
import bisect
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def color(value):
    return tuple(value) if isinstance(value, list) else ImageColor.getcolor(value, "RGBA")


def asset(root, value):
    path = Path(value)
    path = path if path.is_absolute() else root / path
    path = path.resolve()
    need(path.is_file(), f"素材不存在：{path}")
    return path


def state(layer, frame):
    initial = {k: layer.get(k, default) for k, default in
               [("x", 0), ("y", 0), ("width", None), ("height", None), ("opacity", 1), ("rotation", 0)]}
    keys = layer.get("keyframes", [])
    need(all(type(k.get("frame")) is int for k in keys), "关键帧 frame 必须为整数片内帧号。")
    fs = [k["frame"] for k in keys]
    need(fs == sorted(set(fs)), "关键帧必须按片内帧号严格递增。")
    # Each property has its own knots; unspecified properties do not reset at unrelated knots.
    for prop in initial:
        knots = [(k["frame"], k[prop], k.get("ease_to_next", "linear")) for k in keys if prop in k]
        if not knots:
            continue
        at = bisect.bisect_right([k[0] for k in knots], frame) - 1
        if at < 0:
            initial[prop] = knots[0][1]
        elif at == len(knots) - 1:
            initial[prop] = knots[-1][1]
        else:
            a, b = knots[at], knots[at+1]
            t = (frame - a[0]) / (b[0] - a[0])
            ease = a[2]
            need(ease in ("linear", "hold", "ease-out-cubic", "ease-in-out-cubic"), f"未知插值：{ease}")
            if ease == "hold":
                t = 0
            elif ease == "ease-out-cubic":
                t = 1 - (1-t)**3
            elif ease == "ease-in-out-cubic":
                t = 4*t**3 if t < .5 else 1 - (-2*t+2)**3 / 2
            initial[prop] = a[1] + (b[1] - a[1]) * t
    return initial


def font(root, layer):
    path = asset(root, layer.get("font", ""))
    index = layer.get("font_index", 0)
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        raise ValueError("文字层需 fontTools 核对字体是否含实际字符；请先检查本机该依赖。")
    ft = TTFont(str(path), fontNumber=index)
    try:
        cmap = ft.getBestCmap() or {}
        missing = sorted({c for c in layer["text"] if not c.isspace() and ord(c) not in cmap})
        need(not missing, f"字体缺字 {''.join(missing)}，不能静默回退字体：{path}")
    finally:
        ft.close()
    return ImageFont.truetype(str(path), layer["font_size"], index=index)


def base_image(root, layer, frame, cache):
    kind = layer["kind"]
    if kind in ("image", "sequence"):
        need(layer.get("source_note"), "图片/序列须写 source_note，注明来源与保留的内置内容/动作。")
        if kind == "sequence":
            paths = layer.get("files", [])
            need(paths, "sequence.files 不能为空。")
            i = frame - layer.get("start_frame", 0) + layer.get("source_start_frame", 0)
            if layer.get("hold_last", False):
                i = min(i, len(paths)-1)
            need(0 <= i < len(paths), f"图片序列在片内 f{frame} 不足，不能静默重复末帧。")
            path = asset(root, paths[i])
        else:
            path = asset(root, layer["file"])
        # Avoid caching an entire long sequence into memory.
        if kind == "sequence":
            im = Image.open(path).convert("RGBA")
        else:
            if str(path) not in cache:
                cache[str(path)] = Image.open(path).convert("RGBA")
            im = cache[str(path)].copy()
    elif kind == "rect":
        w, h = layer["width"], layer["height"]
        need(type(w) is int and type(h) is int and w > 0 and h > 0, "rect.width/height 必须为正整数。")
        im = Image.new("RGBA", (w, h))
        d = ImageDraw.Draw(im)
        outline = color(layer["outline"]) if layer.get("outline") else None
        d.rounded_rectangle((0, 0, w-1, h-1), radius=layer.get("radius", 0), fill=color(layer["fill"]),
                            outline=outline, width=layer.get("outline_width", 1))
    elif kind == "text":
        key = "text:" + json.dumps(layer, ensure_ascii=False, sort_keys=True)
        if key not in cache:
            need(layer.get("font") and type(layer.get("font_size")) is int, "文字层必须指定真实 font 文件及整数 font_size。")
            f = font(root, layer)
            stroke = layer.get("stroke_width", 0)
            spacing = layer.get("line_spacing", 4)
            dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
            box = dummy.multiline_textbbox((0, 0), layer["text"], font=f, stroke_width=stroke, spacing=spacing)
            im = Image.new("RGBA", (max(1, box[2]-box[0]), max(1, box[3]-box[1])))
            ImageDraw.Draw(im).multiline_text((-box[0], -box[1]), layer["text"], font=f,
                 fill=color(layer.get("fill", "white")), stroke_width=stroke,
                 stroke_fill=color(layer.get("stroke_fill", "black")), spacing=spacing)
            cache[key] = im
        im = cache[key].copy()
    else:
        raise ValueError(f"基础渲染器不支持 {kind}。按真实机制扩展源码，不把机制改成卡片。")
    if layer.get("mask_file"):
        mask = Image.open(asset(root, layer["mask_file"])).convert("L")
        need(mask.size == im.size, "mask_file 尺寸必须和原素材一致。")
        im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    return im


def draw(root, scene, frame, cache):
    output = Image.new("RGBA", (scene["width"], scene["height"]), color(scene.get("background", "black")))
    for layer in scene["layers"]:
        start, end = layer.get("start_frame", 0), layer.get("end_frame_exclusive", scene["frames"])
        if not start <= frame < end:
            continue
        s = state(layer, frame)
        opacity = s["opacity"]
        need(0 <= opacity <= 1, "opacity 应为 0..1。")
        if opacity == 0:
            continue
        im = base_image(root, layer, frame, cache)
        width, height = round(s["width"] or im.width), round(s["height"] or im.height)
        need(width > 0 and height > 0, "层尺寸必须大于 0；隐藏请用 opacity=0。")
        im = im.resize((width, height), Image.Resampling.LANCZOS)
        clip = layer.get("clip")
        if clip:
            mask = Image.new("L", im.size)
            d = ImageDraw.Draw(mask)
            box = (0, 0, width-1, height-1)
            if clip["shape"] == "ellipse":
                d.ellipse(box, fill=255)
            elif clip["shape"] == "rounded":
                d.rounded_rectangle(box, radius=clip["radius"], fill=255)
            else:
                raise ValueError("clip.shape 仅支持 ellipse/rounded。")
            im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
        if opacity != 1:
            im.putalpha(im.getchannel("A").point(lambda v: round(v * opacity)))
        if s["rotation"]:
            im = im.rotate(s["rotation"], resample=Image.Resampling.BICUBIC, expand=True)
        x = round(s["x"] + (width - im.width) / 2)
        y = round(s["y"] + (height - im.height) / 2)
        output.alpha_composite(im, (x, y))
    return output.convert("RGB")


def render(scene_path, output, audio=None):
    scene_path, output = Path(scene_path).resolve(), Path(output).resolve()
    scene = json.loads(scene_path.read_text(encoding="utf-8-sig"))
    need(not output.exists(), "保留已有输出；为这次渲染使用新版本文件名。")
    need(output.suffix.lower() == ".mp4", "输出使用 .mp4。")
    need(not scene.get("reference_vfr", False), "参考为 VFR。请按 source-map 写时间戳渲染，不能用本基础恒帧率渲染器假装一致。")
    for key in ("width", "height", "frames"):
        need(type(scene.get(key)) is int and scene[key] > 0, f"{key} 必须是正整数。")
    need(scene["width"] % 2 == 0 and scene["height"] % 2 == 0, "H264/yuv420p 要求偶数宽高。")
    rate = Fraction(str(scene["fps"]))
    need(rate > 0, "fps 必须大于0。")
    need(scene.get("layers"), "scene.layers 为空。先按参考分层、准备素材、填写实测关键帧，不能导出空片充数。")
    ids = [layer.get("id") for layer in scene["layers"]]
    need(all(ids) and len(ids) == len(set(ids)), "每层需要不同的 id。")
    ffmpeg = shutil.which("ffmpeg")
    need(ffmpeg, "当前 PATH 找不到 ffmpeg。")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.stem + ".partial-" + uuid.uuid4().hex[:8] + ".mp4")
    command = [ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
               f"{scene['width']}x{scene['height']}", "-r", str(rate), "-i", "pipe:0"]
    if audio:
        audio = Path(audio).resolve()
        need(audio.is_file(), "--audio 文件不存在。")
        command += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-af", "apad",
                    "-c:a", "aac", "-b:a", "192k", "-t", str(scene["frames"] / float(rate))]
    else:
        command += ["-an"]
    command += ["-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(temporary)]
    cache = {}
    try:
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
            try:
                for frame in range(scene["frames"]):
                    process.stdin.write(draw(scene_path.parent, scene, frame, cache).tobytes())
                process.stdin.close()
                result = process.wait()
            except Exception:
                process.kill()
                process.wait()
                log.seek(0)
                error = log.read().decode("utf-8", errors="replace")
                if error:
                    print(error[-3000:])
                raise
            log.seek(0)
            need(result == 0, "编码失败：" + log.read().decode("utf-8", errors="replace")[-5000:])
        temporary.rename(output)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"已编码：{output}\n还需 coach.py check 完整解码并实际视觉复核。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--audio", help="参考片段（含音轨）或本次真实音频；不提供则输出静音")
    args = parser.parse_args()
    try:
        render(args.scene, args.output, args.audio)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"未完成：{exc}\n")


if __name__ == "__main__":
    main()
