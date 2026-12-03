"""Local reference-rebuild coach. Technical evidence is not a visual verdict."""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import html
import importlib.metadata
import http.server
import json
import math
import os
from pathlib import Path
import re
import shutil
import socketserver
import statistics
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from fractions import Fraction

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

SKILL = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]


def within(root, path):
    root = Path(root).resolve()
    path = Path(path)
    path = (root / path).resolve() if not path.is_absolute() else path.resolve()
    require(path == root or root in path.parents, f"输出必须在本工程内：{path}")
    return path


def run(args):
    proc = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    require(proc.returncode == 0, f"命令失败：{args[0]}\n{proc.stderr[-7000:]}")
    return proc.stdout


def tool(name):
    path = shutil.which(name)
    require(path, f"找不到 {name}。先检查本机已安装路径并配置当前进程 PATH，不要伪造输出。")
    return path


def probe(path):
    data = json.loads(run([tool("ffprobe"), "-v", "error", "-show_streams", "-show_format",
                           "-of", "json", path]))
    stream = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    require(stream, f"没有视频流：{path}")
    raw = json.loads(run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0",
                          "-show_frames", "-show_entries", "frame=best_effort_timestamp_time",
                          "-of", "json", path]))
    pts = [float(f["best_effort_timestamp_time"]) for f in raw["frames"]
           if "best_effort_timestamp_time" in f]
    require(pts and all(b > a for a, b in zip(pts, pts[1:])), "帧时间戳缺失或不递增，需先诊断源片。")
    rate = stream.get("avg_frame_rate", "0/0")
    fps = float(Fraction(rate)) if rate != "0/0" else 0
    diffs = [b - a for a, b in zip(pts, pts[1:])]
    dt = statistics.median(diffs) if diffs else (1 / fps if fps else 1 / 30)
    return {"width": stream["width"], "height": stream["height"], "fps": fps,
            "rate": rate, "codec": stream["codec_name"], "pixel_format": stream.get("pix_fmt"),
            "frames": len(pts), "pts": pts, "frame_step": dt,
            "duration": pts[-1] - pts[0] + dt,
            "vfr": any(abs(d - dt) > max(.00015, dt * .015) for d in diffs),
            "has_audio": any(s["codec_type"] == "audio" for s in data["streams"])}


@contextlib.contextmanager
def locked(root):
    root = Path(root)
    path = root / ".coach-writer.lock"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise ValueError(f"已有写入锁：{path}。读取其中 PID，确认原执行进程已停止后，仅移除此锁。不要并发写。")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "created_utc": stamp()}, f)
        yield
    finally:
        path.unlink(missing_ok=True)


def load_project(root):
    root = Path(root).resolve()
    require((root / "project.json").is_file(), "本工程没有 project.json；先 init，不要猜工程状态。")
    p = read(root / "project.json")
    require(Path(p["source"]).is_file(), "源片路径已失效，请先恢复源片，不要偷换参考。")
    require(digest(p["source"]) == p["source_sha256"], "源片摘要改变。保留旧工程，另建新工程/明确的新版本。")
    return p


def groups(root, p):
    data = read(Path(root) / "catalog.json")
    items = data.get("groups", [])
    ids = set()
    for g in items:
        gid = g.get("id", "")
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,35}", gid), f"非法组 ID：{gid}")
        require(gid not in ids, f"组 ID 重复：{gid}")
        ids.add(gid)
        a, b = g.get("start_frame"), g.get("end_frame_exclusive")
        require(type(a) is int and type(b) is int and 0 <= a < b <= p["media"]["frames"],
                f"{gid} 帧范围无效，应满足 0 <= start < end <= {p['media']['frames']}")
        require(bool(g.get("name")) and bool(g.get("purpose")), f"{gid} 需要名称和表达用途。")
    return items


def get_group(root, p, gid):
    g = next((g for g in groups(root, p) if g["id"] == gid), None)
    require(g, f"目录没有 {gid}，先完成 catalog.json。")
    return g


def parse_frames(spec, count):
    values = []
    for part in spec.split(","):
        if ":" in part:
            bits = [int(v) for v in part.split(":")]
            require(len(bits) in (2, 3), "帧区间写成 start:end 或 start:end:step。")
            require(len(bits) == 2 or bits[2] > 0, "step 必须大于 0。")
            values.extend(range(*bits))
        else:
            values.append(int(part))
    values = sorted(set(values))
    require(values and values[0] >= 0 and values[-1] < count, f"帧号越界，有效范围 0..{count-1}。")
    require(len(values) <= 400, "本次抽帧过多；按动作阶段拆成多次，避免超长命令。")
    return values


def extract(path, indices, target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=False)
    # Select by decoded ordinal, not inaccurate input -ss/keyframe seeking.
    for begin in range(0, len(indices), 100):
        chunk = indices[begin:begin + 100]
        temp = target / f"part-{begin:04}"
        temp.mkdir()
        select = "+".join(f"eq(n\\,{n})" for n in chunk)
        run([tool("ffmpeg"), "-v", "error", "-i", path, "-map", "0:v:0", "-vf", f"select={select}",
             "-fps_mode", "vfr", "-frames:v", str(len(chunk)), str(temp / "%06d.png")])
        files = sorted(temp.glob("*.png"))
        require(len(files) == len(chunk), "实际解码帧数量不符。")
        for n, f in zip(chunk, files):
            f.rename(target / f"frame-{n:06d}.png")
        temp.rmdir()
    return [target / f"frame-{n:06d}.png" for n in indices]


def sheet(files, labels, target, cols=4):
    from PIL import Image, ImageDraw, ImageFont
    thumb_w, thumb_h = 240, 320
    row_h = thumb_h + 42
    font_path = Path("C:/Windows/Fonts/msyh.ttc")
    font = ImageFont.truetype(str(font_path), 14) if font_path.exists() else ImageFont.load_default()
    pages = []
    for page in range(0, len(files), 16):
        subset = files[page:page + 16]
        im = Image.new("RGB", (cols * thumb_w, math.ceil(len(subset) / cols) * row_h), "#16232a")
        d = ImageDraw.Draw(im)
        for i, path in enumerate(subset):
            x, y = (i % cols) * thumb_w, (i // cols) * row_h
            pic = Image.open(path).convert("RGB")
            pic.thumbnail((thumb_w - 8, thumb_h - 4))
            im.paste(pic, (x + (thumb_w - pic.width) // 2, y + (thumb_h - pic.height) // 2))
            d.text((x + 4, y + thumb_h), labels[page + i], font=font, fill="white")
        dest = Path(target) / f"board-{page//16:03d}.jpg"
        im.save(dest, quality=93)
        pages.append(str(dest))
    return pages


def sample_indices(n):
    return sorted(set([0, min(1, n - 1), round((n - 1) * .15), round((n - 1) * .35),
                       round((n - 1) * .55), round((n - 1) * .8), n - 1]))


def cmd_init(args):
    root = Path(args.project).resolve()
    require(not root.exists(), "init 需要不存在的新目录，避免覆盖旧项目。已有项目请运行 next。")
    source = Path(args.source).resolve()
    require(source.is_file(), f"源视频不存在：{source}")
    media = probe(source)
    require(media["width"] % 2 == 0 and media["height"] % 2 == 0,
            "当前 H.264/yuv420p 交付路线需要偶数宽高，需明确另建带映射的工作源。")
    root.mkdir(parents=True)
    with locked(root):
        p = {"version": VERSION, "source": str(source), "source_sha256": digest(source),
             "media": media, "batch": [], "scope": "原素材原画幅基准；换内容另行验证",
             "audio_required": media["has_audio"], "created_utc": stamp()}
        write(root / "project.json", p)
        write(root / "catalog.json", {"groups": []})
        versions = {}
        for package in ("Pillow", "fonttools", "numpy", "playwright"):
            try:
                versions[package] = importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                versions[package] = "not-installed"
        write(root / "environment.json", {"python": sys.executable, "python_version": sys.version,
              "ffmpeg": tool("ffmpeg"), "ffprobe": tool("ffprobe"), "packages": versions,
              "model_image_observation": "not-tested", "continuous_observation": "not-tested",
              "listening": "not-tested", "meaning": "工具存在不代表模型能看图/连续观察/听音。"})
        (root / "src").mkdir()
        shutil.copy2(SKILL / "scripts/render_layers.py", root / "src/render_layers.py")
        n = media["frames"]
        indices = sorted(set(round(i * (n - 1) / max(1, min(n, 32) - 1)) for i in range(min(n, 32))))
        folder = root / "overview"
        files = extract(source, indices, folder / "frames")
        mapping = [{"source_frame": i, "source_pts": media["pts"][i], "image": str(f)}
                   for i, f in zip(indices, files)]
        boards = sheet(files, [f"source f{i}\nPTS {media['pts'][i]:.4f}s" for i in indices], folder)
        write(folder / "frames.json", {"frames": mapping, "boards": boards,
                                       "warning": "概览只定位，不证明完整观察。"})
    print(f"已创建独立工程：{root}\n源帧：{n}；VFR={media['vfr']}；原音={media['has_audio']}")
    print(make_task(root))


def cmd_select(args):
    root = Path(args.project).resolve()
    p = load_project(root)
    items = groups(root, p)
    ids = args.groups.split(",")
    require(len(ids) == len(set(ids)) and 1 <= len(ids) <= 3, "本批选择 1..3 个不同组。")
    require(set(ids) <= {g["id"] for g in items}, "选择的组不在目录中。")
    with locked(root):
        p["batch"] = ids
        write(root / "project.json", p)
    print(make_task(root))


def prepared(root, g):
    path = Path(root) / "groups" / g["id"]
    meta = read(path / "group.json") if (path / "group.json").exists() else None
    if meta:
        require(meta["start_frame"] == g["start_frame"] and meta["end_frame_exclusive"] == g["end_frame_exclusive"],
                "切点已改变。保留旧参考，为重切版本使用新组 ID 或新工程，不覆盖旧证据。")
    return path, meta


def cmd_prepare(args):
    root = Path(args.project).resolve()
    p = load_project(root)
    g = get_group(root, p, args.group)
    gp, old = prepared(root, g)
    if old:
        print("此组已有参考，不覆盖。")
        print(make_task(root, args.group))
        return
    with locked(root):
        gp.mkdir(parents=True, exist_ok=False)
        for name in ("assets", "renders"):
            (gp / name).mkdir()
        a, b = g["start_frame"], g["end_frame_exclusive"]
        pts = p["media"]["pts"]
        start = pts[a]
        end = pts[b] if b < len(pts) else pts[-1] + p["media"]["frame_step"]
        out = gp / "reference.mp4"
        command = [tool("ffmpeg"), "-v", "error", "-copyts", "-i", p["source"], "-map", "0:v:0",
                   "-vf", f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS", "-fps_mode", "vfr",
                   "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p"]
        if p["media"]["has_audio"]:
            command += ["-map", "0:a:0", "-af", f"atrim=start={start}:end={end},asetpts=PTS-STARTPTS",
                        "-c:a", "aac", "-b:a", "192k"]
        else:
            command += ["-an"]
        command += ["-movflags", "+faststart", str(out)]
        run(command)
        actual = probe(out)
        require(actual["frames"] == b - a, "参考切片帧数错误，停止并诊断。")
        source_map = [{"local_frame": i - a, "source_frame": i, "source_pts": pts[i],
                       "local_pts": pts[i] - start, "reference_decoded_pts": actual["pts"][i-a]}
                      for i in range(a, b)]
        write(gp / "source-map.json", source_map)
        meta = {**g, "reference": str(out), "reference_sha256": digest(out), "media": actual}
        write(gp / "group.json", meta)
        write(gp / "observations.json", {"facts": [], "hypotheses": [], "unknowns": [], "phases": [],
                                         "sound": "not-observed", "reference_sha256": meta["reference_sha256"]})
        write(gp / "plan.json", {"layers": [], "protected_asset_limits": [], "replacement_tests": []})
        write(gp / "measurements.json", {"coordinate_system": "参考原画幅，左上角为原点；片内帧从0开始",
                                         "tracks": []})
        write(gp / "scene.json", {"width": actual["width"], "height": actual["height"],
                                  "frames": actual["frames"], "fps": actual["rate"],
                                  "reference_vfr": actual["vfr"], "background": "black", "layers": []})
        indices = sample_indices(b - a)
        files = extract(out, indices, gp / "reference-frames")
        boards = sheet(files, [f"local f{i} / source f{a+i}\nPTS {pts[a+i]:.4f}s" for i in indices], gp)
        write(gp / "reference-frames.json", {"points": indices, "boards": boards,
                                           "warning": "需按实际动作加密；不能只看默认点。"})
    print(make_task(root, args.group))


def cmd_frames(args):
    root = Path(args.project).resolve()
    p = load_project(root)
    meta = None
    if args.group:
        g = get_group(root, p, args.group)
        gp, meta = prepared(root, g)
        require(meta, "先 prepare 当前组。")
    else:
        gp = root
    media = meta["media"] if meta else p["media"]
    indices = parse_frames(args.frames, media["frames"])
    path = meta["reference"] if meta else p["source"]
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,50}", args.tag), "tag 只使用英文字母、数字、下划线或短横线。")
    folder = gp / "inspection" / (args.tag + "-" + stamp())
    with locked(root):
        files = extract(path, indices, folder / "frames")
        offset = meta["start_frame"] if meta else 0
        labels = [f"local f{i} / source f{offset+i}\nPTS {p['media']['pts'][offset+i]:.4f}s" for i in indices]
        boards = sheet(files, labels, folder)
        write(folder / "frames.json", {"frames": [{"frame": i, "decoded_pts": media["pts"][i],
                                                    "source_frame": offset + i, "image": str(f)}
                                                   for i, f in zip(indices, files)], "boards": boards})
    print(json.dumps({"folder": str(folder), "boards": boards}, ensure_ascii=False, indent=2))


def cmd_crop(args):
    from PIL import Image
    root = Path(args.project).resolve()
    p = load_project(root)
    gp, meta = prepared(root, get_group(root, p, args.group))
    require(meta, "先 prepare。")
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,60}", args.name), "name 只使用英文字母、数字、下划线或短横线。")
    require(0 <= args.frame < meta["media"]["frames"], "片内帧号越界。")
    x, y, w, h = args.box
    require(w > 0 and h > 0 and x >= 0 and y >= 0 and x+w <= meta["media"]["width"]
            and y+h <= meta["media"]["height"], "裁图区域必须在参考画幅内。")
    with locked(root):
        folder = gp / "assets" / (args.name + "-" + stamp())
        files = extract(meta["reference"], [args.frame], folder / "decoded")
        target = folder / "crop.png"
        Image.open(files[0]).crop((x, y, x+w, y+h)).save(target)
        write(folder / "provenance.json", {"source": p["source"], "source_sha256": p["source_sha256"],
              "reference": meta["reference"], "reference_sha256": meta["reference_sha256"],
              "local_frame": args.frame, "source_frame": meta["start_frame"] + args.frame,
              "box_xywh": args.box, "purpose": args.purpose, "crop_sha256": digest(target),
              "warning": "普通裁图，尚未自动去字/去背景/生成透明蒙版；需实际检查。"})
    print(str(target))


def ps_command(root, command, *parts):
    def q(v):
        return "'" + str(v).replace("'", "''") + "'"
    args = [sys.executable, SKILL / "scripts/coach.py", command, "--project", root, *parts]
    return "& " + " ".join(q(v) for v in args)


def review_status(root, gp):
    path = gp / "latest-check.json"
    if not path.exists():
        return "render", "尚无当前编码检查。"
    packet = read(path)
    if packet.get("audio_required") != read(Path(root) / "project.json")["audio_required"]:
        return "check", "声音范围已改变，需要重新检查当前编码。"
    for item in packet["bindings"]:
        file = Path(item["path"])
        if not file.is_file() or digest(file) != item["sha256"]:
            return "check", f"文件变化，旧证据已过期：{file}"
    review_file = Path(packet["review"])
    require(review_file.is_file(), "当前 review.json 丢失，请重新 check。")
    rv = read(review_file)
    if rv.get("packet_id") != packet["id"]:
        return "check", "复核未绑定当前包，重新 check。"
    if not packet["technical"]["pass"]:
        return "revise", "技术检查未通过：" + "; ".join(packet["technical"]["issues"])
    required = ["appearance", "media", "layers", "motion", "transitions", "playback"]
    if read(Path(root) / "project.json")["audio_required"]:
        required.append("audio")
    for key in required:
        item = rv.get("checks", {}).get(key, {})
        if item.get("decision") == "revise":
            return "revise", f"{key} 需要返工，读取 review.json 的 issues。"
        if item.get("decision") != "pass" or not item.get("observed") or not item.get("evidence"):
            return "review", f"{key} 尚未有真实观察记录。"
        for ev in item["evidence"]:
            if ev in ("video:reference", "video:candidate"):
                continue
            resolved = within(review_file.parent, ev)
            if not resolved.is_file():
                return "review", f"证据文件不存在：{ev}"
    if any(i.get("severity") == "critical" and not i.get("resolved", False) for i in rv.get("issues", [])):
        return "revise", "仍有未解决关键问题。"
    return "ready", "技术检查有效；模型声明已实际复核，待用户查看（程序不判断审美）。"


def state_of(root, p, g):
    gp, meta = prepared(root, g)
    if not meta:
        return "prepare", "尚未切参考。"
    require(Path(meta["reference"]).is_file() and digest(meta["reference"]) == meta["reference_sha256"],
            "已绑定参考改变或丢失；不要用新参考套旧报告。")
    obs = read(gp / "observations.json")
    if not obs.get("facts") or not obs.get("phases"):
        return "observe", "缺具体观察事实或动作阶段。"
    plan = read(gp / "plan.json")
    if not plan.get("layers"):
        return "plan", "缺分层与素材路线。"
    for layer in plan["layers"]:
        if not all(layer.get(k) for k in ("id", "role", "implementation", "source", "limits")):
            return "plan", "每层需要 id/role/implementation/source/limits。无局限也明确写已验证范围。"
    measure = read(gp / "measurements.json")
    if not measure.get("tracks"):
        return "measure", "缺重要对象的运动样本；静态组也应记录静止区间和依据。"
    n = meta["media"]["frames"]
    for tr in measure["tracks"]:
        if not tr.get("layer_id") or not tr.get("samples") or not tr.get("interpolation_reason"):
            return "measure", "轨迹需要对象、实测 samples 和插值依据。"
        fs = [s.get("frame") for s in tr["samples"]]
        if any(type(f) is not int or f < 0 or f >= n for f in fs) or fs != sorted(set(fs)):
            return "measure", "实测帧号需片内有效且严格递增。"
    return review_status(root, gp)


def make_task(root, focus=None):
    root = Path(root).resolve()
    p = load_project(root)
    items = groups(root, p)
    header = f"# 当前任务\n\n工程：{root}\n源片：{p['source']}\n目标：{p['scope']}\n参考手册目录：{SKILL / 'references'}\n\n"
    footer = "\n\n完成当前步骤后再运行：\n\n```powershell\n" + ps_command(root, "next") + "\n```\n\n不懂具体操作时只读本步骤指向的 references/steps.md 对应节；不要猜测并填入通过。"
    if not items:
        text = header + ("## 现在只做：观察整片并建立目录\n\n"
          f"1. 读取 `{root / 'overview/frames.json'}` 并实际打开其中的 board 图片。\n"
          "2. 查看源视频；对动作不清楚的区间用 frames 补帧。概览不能证明看完视频。\n"
          f"3. 按 references/steps.md 第1节填写 `{root / 'catalog.json'}` 的 groups。\n"
          "4. 每组写 id/name/start_frame/end_frame_exclusive/purpose/risks，保持真实完整机制。\n"
          "5. 选择本批最多三组，用实际 ID 运行 select。\n\n"
          "```powershell\n" + ps_command(root, "select", "--groups", "G01,G02,G03") + "\n```\n"
          "上行 ID 是用法示例；全片少于三组或 ID 不同时按实际修改。")
    elif not p["batch"]:
        ids = ",".join(g["id"] for g in items[:3])
        text = header + "## 现在只做：选本批\n\n核对目录和风险，选最多三组；可调整顺序覆盖不同机制。\n\n```powershell\n" + ps_command(root, "select", "--groups", ids) + "\n```"
    else:
        batch = [get_group(root, p, gid) for gid in p["batch"]]
        if focus:
            require(focus in p["batch"], "--group 需要属于本批；先 select 切换批次。")
        target = next((g for g in batch if (not focus or g["id"] == focus)
                       and state_of(root, p, g)[0] != "ready"), None)
        if target is None:
            text = header + ("## 本批已有自述复核结果，交给用户查看\n\n"
               + "、".join(p["batch"]) + "。列出当前输出、HTTP对照链接、源码和可编辑边界、剩余差异。\n"
               "程序只能确认技术证据有效，不能确认视觉一致或用户认可。用户已经授权继续全部时，选下一批最多三组继续；否则按本次要求等待反馈。")
        else:
            gid = target["id"]
            gp = root / "groups" / gid
            state, why = state_of(root, p, target)
            text = header + f"## 当前只收敛 {gid}：{target['name']}\n\n状态：{state}。{why}\n\n"
            cards = {
              "prepare": "现在切当前组：\n\n```powershell\n" + ps_command(root, "prepare", "--group", gid) + "\n```",
              "observe": f"读 references/steps.md 第2节。打开 `{gp / 'reference-frames.json'}` 中的图片和 reference.mp4，填写 observations.json 的 facts/phases/unknowns/sound。每条事实引用帧号。需要加密时：\n\n```powershell\n" + ps_command(root, "frames", "--group", gid, "--frames", "0", "--tag", "entry") + "\n```\n把 --frames 的0改成实际关键帧列表或 start:end:step。",
              "plan": f"读 references/steps.md 第3节。填写 `{gp / 'plan.json'}`，按后到前列 layers。先做同字/原图/收定构图对照；素材来源和受保护字形局限写具体。裁图命令看 coach.py crop --help，不把普通矩形裁图称为透明素材。",
              "measure": f"读 references/steps.md 第4节。打开 `{gp / 'source-map.json'}`，填写 measurements.json 的 tracks。每个重要动作层记录关键帧/中段样本、可见范围与插值依据。不同对象独立事件。不要平均分配时间或默认 easeOut。",
              "render": f"读 references/steps.md 第5节、scene-format.md。用本次真实素材和测量写 `{root / 'src'}` 下的 draw(frame)。基础层可用 src/render_layers.py；不适合的机制用专用代码。输出分版到 `{gp / 'renders'}`。完成后运行 check（把路径换成实际输出和源码）：\n\n```powershell\n" + ps_command(root, "check", "--group", gid, "--output", gp / "renders/r01.mp4", "--inputs", root / "src/render_layers.py", gp / "scene.json") + "\n```",
              "check": f"旧证据过期。重新渲染当前源码（如有变更），对实际当前编码重新运行 check。读取 `{gp / 'latest-check.json'}` 确认对应输出和绑定输入，不把旧 review 改成新摘要。",
              "review": f"读 references/steps.md 第6节。读取 `{gp / 'latest-check.json'}` 指向的 qa 目录；实际打开 paired 图和 HTTP 同钟页，填写该目录 review.json。默认采样不覆盖全部关键动作，必要时用 check --points 增加帧。未做连续观看/试听就保留未观察，不勾通过。\n\n启动本项目只读媒体服务：\n```powershell\n" + ps_command(root, "serve", "--port", "0") + "\n```\n服务打印实际端口；不沿用旧进程端口。",
              "revise": f"读 references/repair.md 和 `{gp / 'latest-check.json'}` 指向的技术问题、review.json。定位最影响一致性的帧/对象/原因，修改实际素材或代码，输出新版本，再 check。不能靠改 decision、删除问题或放松门槛通过。缺关键观察能力时如实交付待核验范围。"
            }
            text += cards[state]
    text += footer
    with locked(root):
        (root / "TASK.md").write_text(text, encoding="utf-8")
    return text


def comparison_html(packet_dir, reference, output, times, technical):
    def rel(path):
        return html.escape(os.path.relpath(path, packet_dir).replace("\\", "/"), quote=True)
    payload = json.dumps(times)
    return f'''<!doctype html><meta charset="utf-8"><title>参考 / 当前编码</title>
<style>body{{background:#16242b;color:#f6f4ed;font:16px system-ui;margin:24px}} .videos{{display:flex;gap:16px}}
section{{flex:1;min-width:0}} video{{width:100%;max-height:72vh;background:black}}button,input{{margin:8px;padding:8px}} pre{{white-space:pre-wrap}}</style>
<h1>原素材基准对照</h1><p>按真实秒数对齐，未归一化时长。浏览器同步供观察；精确帧判断看本目录 paired 图。</p>
<button id="restart">从头播放</button><button id="play">播放/暂停</button><button id="prev">上一参考帧</button><button id="next">下一参考帧</button>
<button id="half">0.5倍</button><button id="normal">正常速度</button><label><input id="audio" type="checkbox">听参考原音（当前输出保持静音防重叠）</label>
<div class="videos"><section>参考<video id="r" controls muted playsinline preload="metadata" src="{rel(reference)}"></video></section>
<section>当前输出<video id="c" controls muted playsinline preload="metadata" src="{rel(output)}"></video></section></div>
<input id="seek" type="range" min="0" max="{max(times)}" step="0.001" value="0" style="width:90%"><p id="status"></p>
<pre>{html.escape(json.dumps(technical, ensure_ascii=False, indent=2))}</pre>
<script>
const r=document.getElementById('r'),c=document.getElementById('c'),seek=document.getElementById('seek'),pts={payload},status=document.getElementById('status');
function stop(){{r.pause();c.pause()}} function go(t){{stop();r.currentTime=Math.min(t,Number.isFinite(r.duration)?r.duration:t);c.currentTime=Math.min(t,Number.isFinite(c.duration)?c.duration:t);seek.value=t}}
async function play(){{try{{await Promise.all([r.play(),c.play()])}}catch(e){{stop();status.textContent='播放失败：'+e.message}}}}
document.getElementById('restart').onclick=()=>{{go(0);play()}};
document.getElementById('play').onclick=()=>r.paused?play():stop();
document.getElementById('prev').onclick=()=>{{let i=pts.findIndex(t=>t>=r.currentTime-.0001);go(pts[Math.max(0,(i<0?pts.length:i)-1)])}};
document.getElementById('next').onclick=()=>go(pts.find(t=>t>r.currentTime+.0001)??pts.at(-1));
document.getElementById('half').onclick=()=>{{r.playbackRate=c.playbackRate=.5}};
document.getElementById('normal').onclick=()=>{{r.playbackRate=c.playbackRate=1}};
document.getElementById('audio').onchange=e=>{{r.muted=!e.target.checked}};
seek.oninput=()=>go(Number(seek.value));
for(const v of [r,c])v.addEventListener('error',()=>status.textContent='媒体加载失败：'+v.currentSrc);
function update(){{if(!r.paused&&!c.paused&&Math.abs(r.currentTime-c.currentTime)>.045)c.currentTime=Math.min(r.currentTime,c.duration||r.currentTime);seek.value=r.currentTime;status.textContent=`参考 ${{r.currentTime.toFixed(3)}}/${{r.duration.toFixed(3)}}s | 输出 ${{c.currentTime.toFixed(3)}}/${{c.duration.toFixed(3)}}s`;requestAnimationFrame(update)}}update();
</script>'''


def cmd_check(args):
    from PIL import Image
    root = Path(args.project).resolve()
    p = load_project(root)
    g = get_group(root, p, args.group)
    gp, meta = prepared(root, g)
    require(meta, "先 prepare。")
    output = within(root, args.output)
    require(output.is_file(), "当前输出不存在。先实际渲染，不要只创建报告。")
    require(output.resolve() != Path(meta["reference"]).resolve(), "参考不是候选渲染。")
    require(digest(output) != meta["reference_sha256"], "候选与参考文件完全相同；原片复制不是重建。")
    inputs = [Path(v).resolve() for v in args.inputs]
    require(all(v.is_file() for v in inputs), "--inputs 包含不存在的源码/参数文件。")
    code_ext = {".py", ".js", ".mjs", ".html", ".jsx", ".ts", ".tsx", ".blend", ".aep", ".glsl"}
    require(any(v.suffix.lower() in code_ext for v in inputs), "--inputs 要包含实际渲染源码，不只 JSON 报告。")
    with locked(root):
        current = probe(output)
        decoded = subprocess.run([tool("ffmpeg"), "-v", "error", "-xerror", "-i", str(output),
                                  "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        issues = []
        if decoded.returncode:
            issues.append("完整解码失败：" + decoded.stderr[-1500:])
        ref = meta["media"]
        for key in ("width", "height", "frames"):
            if current[key] != ref[key]:
                issues.append(f"{key} 不同：参考 {ref[key]} / 输出 {current[key]}")
        ref_times = [v - ref["pts"][0] for v in ref["pts"]]
        out_times = [v - current["pts"][0] for v in current["pts"]]
        tolerance = max(.0015, ref["frame_step"] * .08)
        if len(ref_times) == len(out_times) and any(abs(a-b) > tolerance for a, b in zip(ref_times, out_times)):
            issues.append("逐帧时间戳不一致；检查帧率/变帧率，不能按比例拉伸掩盖。")
        if abs(current["duration"] - ref["duration"]) > max(.004, ref["frame_step"] * .2):
            issues.append("视频时长不同。")
        if current["codec"] != "h264" or current["pixel_format"] != "yuv420p":
            issues.append("当前网页交付路线要求 H.264 / yuv420p。")
        if p["audio_required"] and not current["has_audio"]:
            issues.append("输出缺参考原音。本次基准保留原音；若用户仅要静音视觉，先如实调整项目范围再重验。")
        points = sample_indices(ref["frames"])
        if args.points:
            points = sorted(set(points + parse_frames(args.points, ref["frames"])))
        ms = read(gp / "measurements.json")
        points = sorted(set(points + [s["frame"] for tr in ms.get("tracks", []) for s in tr.get("samples", [])]))
        require(len(points) <= 400, "单包超过400个采样点，按阶段分包检查。")
        packet = gp / "qa" / stamp()
        refs = extract(meta["reference"], points, packet / "reference")
        matches = [min(range(len(out_times)), key=lambda j: abs(out_times[j] - ref_times[i])) for i in points]
        unique = sorted(set(matches))
        outs = extract(output, unique, packet / "candidate")
        out_by_id = dict(zip(unique, outs))
        paired = packet / "paired"
        paired.mkdir()
        pairfiles, labels, mapping = [], [], []
        for i, rf, j in zip(points, refs, matches):
            one, two = Image.open(rf).convert("RGB"), Image.open(out_by_id[j]).convert("RGB")
            two = two.resize(one.size) if two.size != one.size else two
            im = Image.new("RGB", (one.width * 2, one.height))
            im.paste(one, (0, 0)); im.paste(two, (one.width, 0))
            path = paired / f"local-{i:06d}.jpg"
            im.save(path, quality=95)
            pairfiles.append(path)
            labels.append(f"R f{i}/S{g['start_frame']+i} {ref_times[i]:.4f}s\nC f{j} {out_times[j]:.4f}s")
            mapping.append({"local_frame": i, "source_frame": g["start_frame"]+i,
                            "source_pts": p["media"]["pts"][g["start_frame"]+i],
                            "reference_decoded_pts": ref["pts"][i], "candidate_frame": j,
                            "candidate_decoded_pts": current["pts"][j],
                            "paired_image": str(path.relative_to(packet)).replace("\\", "/")})
        boards = sheet(pairfiles, labels, packet, cols=2)
        technical = {"pass": not issues, "issues": issues, "full_decode_returncode": decoded.returncode,
                     "reference_media": ref, "candidate_media": current,
                     "meaning": "仅技术检查；不判断字体、图片、动作忠实度或声音质量。"}
        # Bind local inputs, every local asset, source and reference. Explicit --inputs adds external dependencies.
        bound_paths = [Path(p["source"]), Path(meta["reference"]), output, root / "catalog.json", gp / "group.json", gp / "source-map.json",
                       gp / "observations.json", gp / "plan.json", gp / "measurements.json", *inputs]
        bound_paths += [v for v in (gp / "assets").rglob("*") if v.is_file()]
        bindings = [{"path": str(v), "sha256": digest(v)} for v in sorted(set(bound_paths))]
        data = {"id": packet.name, "group": args.group, "output": str(output), "technical": technical,
                "audio_required": p["audio_required"],
                "bindings": bindings, "points": mapping, "boards": boards,
                "review": str(packet / "review.json"), "comparison": str(packet / "comparison.html")}
        write(packet / "packet.json", data)
        review = {"packet_id": packet.name, "checks": {k: {"decision": "unreviewed", "observed": "", "evidence": []}
                  for k in ["appearance", "media", "layers", "motion", "transitions", "playback", "audio"]},
                  "issues": [], "replacement_validation": "not-tested", "user_approval": "not-recorded",
                  "warning": "只能记录实际观察；程序不验证你的观看声明，不会因此证明高保真。"}
        if not p["audio_required"]:
            review["checks"]["audio"] = {"decision": "not-applicable", "observed": "本次参考无音轨或用户明确收窄范围。", "evidence": []}
        write(packet / "review.json", review)
        (packet / "comparison.html").write_text(comparison_html(packet, Path(meta["reference"]), output,
                                                                  ref_times, technical), encoding="utf-8")
        write(gp / "latest-check.json", data)
    print(json.dumps({"technical_pass": not issues, "issues": issues, "packet": str(packet),
                      "boards": boards, "review": str(packet / "review.json")}, ensure_ascii=False, indent=2))
    print(make_task(root, args.group))


def cmd_serve(args):
    root = Path(args.project).resolve()
    load_project(root)
    class LocalServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = False

        def server_bind(self):
            import socket
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(root), **kw)

        def translate_path(self, path):
            resolved = Path(super().translate_path(path)).resolve()
            # Do not expose symlink targets outside the explicit project root.
            return str(resolved) if resolved == root or root in resolved.parents else str(root / ".not-found")

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def send_head(self):
            self.remaining = None
            path = Path(self.translate_path(self.path))
            if not path.is_file():
                return super().send_head()
            size = path.stat().st_size
            start, end = 0, size - 1
            range_value = self.headers.get("Range")
            if range_value:
                match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_value)
                if not match or not any(match.groups()):
                    self.send_error(416, "Invalid byte range")
                    return None
                a, b = match.groups()
                if not a:
                    start = max(0, size - int(b))
                else:
                    start = int(a)
                    end = min(end, int(b)) if b else end
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
            stream = path.open("rb")
            stream.seek(start)
            self.remaining = max(0, end - start + 1)
            self.send_response(206 if range_value else 200)
            self.send_header("Content-Type", self.guess_type(str(path)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(self.remaining))
            if range_value:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            return stream

        def copyfile(self, source, outputfile):
            if self.remaining is None:
                return super().copyfile(source, outputfile)
            remaining = self.remaining
            try:
                while remaining:
                    block = source.read(min(1024 * 256, remaining))
                    if not block:
                        break
                    outputfile.write(block)
                    remaining -= len(block)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    with LocalServer(("127.0.0.1", args.port), Handler) as server:
        port = server.server_address[1]
        print(f"只读本地服务：http://127.0.0.1:{port}/", flush=True)
        for f in sorted(root.glob("groups/*/latest-check.json")):
            packet = read(f)
            rel = Path(packet["comparison"]).relative_to(root).as_posix()
            print(f"{packet['group']} http://127.0.0.1:{port}/{rel}", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    def command(name, **kw):
        c = sub.add_parser(name, **kw)
        c.add_argument("--project", required=True)
        return c
    c = command("init", help="新目录建工程、真实源帧信息和整片概览")
    c.add_argument("--source", required=True)
    c = command("select", help="选本批1..3组")
    c.add_argument("--groups", required=True)
    c = command("prepare", help="按实际源帧切当前组并生成观察表")
    c.add_argument("--group", required=True)
    c = command("frames", help="解码指定源帧或片内帧，例 0,3,6 或 0:20:2")
    c.add_argument("--group")
    c.add_argument("--frames", required=True)
    c.add_argument("--tag", default="inspect")
    c = command("crop", help="从片内帧裁图并记录来源；不会自动抠像")
    c.add_argument("--group", required=True)
    c.add_argument("--frame", type=int, required=True)
    c.add_argument("--box", type=int, nargs=4, required=True, metavar=("X", "Y", "W", "H"))
    c.add_argument("--name", required=True)
    c.add_argument("--purpose", required=True)
    c = command("check", help="完整解码/绑定输入/真实同帧图/同钟页；不自动审美通过")
    c.add_argument("--group", required=True)
    c.add_argument("--output", required=True)
    c.add_argument("--inputs", nargs="+", required=True)
    c.add_argument("--points", help="额外片内检查帧：0,3,6 或 0:20:2")
    c = command("next", help="生成并打印当前 TASK.md")
    c.add_argument("--group")
    c = command("status", help="读取本批状态，不写文件")
    c = command("serve", help="仅本机只读HTTP预览，port=0选可用端口")
    c.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    try:
        if args.cmd == "next":
            print(make_task(args.project, args.group))
        elif args.cmd == "status":
            root = Path(args.project).resolve()
            p = load_project(root)
            print(json.dumps({"batch": p["batch"], "groups": [{"id": gid,
                   "state": state_of(root, p, get_group(root, p, gid))} for gid in p["batch"]]}, ensure_ascii=False, indent=2))
        else:
            globals()["cmd_" + args.cmd](args)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"未完成：{e}\n读取当前 TASK.md；修正实际输入/文件，不改检查条件来通过。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
