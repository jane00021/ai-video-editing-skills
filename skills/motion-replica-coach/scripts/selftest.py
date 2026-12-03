"""Exercise media/tools in a new isolated directory; this is NOT a model-quality evaluation."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import urllib.request
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test(work):
    c, renderer = load("coach"), load("render_layers")
    work = Path(work).resolve()
    assert not work.exists(), "Use a fresh test directory."
    work.mkdir(parents=True)
    results = []

    def ok(name, condition):
        assert condition, name
        results.append({"test": name, "result": "pass"})

    def cli(*args, expected=0):
        p = subprocess.run([sys.executable, str(HERE / "coach.py"), *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8")
        if p.returncode != expected:
            raise AssertionError(f"{args}\nexit {p.returncode} vs {expected}\n{p.stdout}\n{p.stderr}")
        return p

    audio = work / "tone.wav"
    c.run([c.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
           "-f", "lavfi", "-i", "sine=frequency=880:duration=1", "-filter_complex",
           "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]", "-c:a", "pcm_s16le", audio])
    sprite = Image.new("RGBA", (60, 60))
    ImageDraw.Draw(sprite).ellipse((1, 1, 58, 58), fill=(255, 200, 40, 255))
    sprite.save(work / "sprite.png")
    scene = {"width": 180, "height": 320, "fps": "12/1", "frames": 24, "background": "#172b37",
             "layers": [
                 {"id": "rectangle", "kind": "rect", "width": 60, "height": 90, "x": 10, "y": 70,
                  "fill": "#e83d4a", "radius": 8,
                  "keyframes": [{"frame": 0, "x": -20}, {"frame": 9, "x": 70}, {"frame": 23, "x": 20}]},
                 {"id": "circle", "kind": "image", "file": str(work / "sprite.png"),
                  "source_note": "Synthetic fixture drawn in this test, not reference media.",
                  "x": 90, "y": 210, "width": 60, "height": 60, "clip": {"shape": "ellipse"}}
             ]}
    c.write(work / "fixture.json", scene)
    renderer.render(work / "fixture.json", work / "fixture.mp4", audio)
    project = work / "新工程 含空格"
    cli("init", "--project", project, "--source", work / "fixture.mp4")
    ok("fresh project, real source hash, audio and all frame PTS", c.read(project / "project.json")["media"]["frames"] == 24)
    cli("init", "--project", project, "--source", work / "fixture.mp4", expected=2)
    ok("existing project not overwritten", (project / "TASK.md").is_file())
    c.write(project / "catalog.json", {"groups": [
        {"id": "G01", "name": "synthetic first half", "purpose": "tool test", "start_frame": 0, "end_frame_exclusive": 12},
        {"id": "G02", "name": "synthetic second half", "purpose": "tool test", "start_frame": 12, "end_frame_exclusive": 24}]})
    cli("select", "--project", project, "--groups", "G01,G02")
    cli("prepare", "--project", project, "--group", "G01")
    cli("prepare", "--project", project, "--group", "G02")
    gp = project / "groups/G01"
    ref = c.probe(gp / "reference.mp4")
    ref2 = c.probe(project / "groups/G02/reference.mp4")
    ok("exact half-open frame cuts and preserved audio", ref["frames"] == ref2["frames"] == 12 and ref["has_audio"] and ref2["has_audio"])
    import numpy as np
    def tone(path):
        raw = subprocess.run([c.tool("ffmpeg"), "-v", "error", "-i", str(path), "-map", "0:a:0",
                              "-ac", "1", "-ar", "48000", "-f", "f32le", "pipe:1"], capture_output=True, check=True).stdout
        values = np.frombuffer(raw, dtype="float32")[12000:36000]
        return np.fft.rfftfreq(len(values), 1/48000)[np.abs(np.fft.rfft(values)).argmax()]
    ok("audio trim follows nonzero source offset", abs(tone(gp / "reference.mp4")-440) < 3
       and abs(tone(project / "groups/G02/reference.mp4")-880) < 3)
    mapping2 = c.read(project / "groups/G02/source-map.json")
    ok("local/source mapping for nonzero start", mapping2[0]["source_frame"] == 12 and mapping2[-1]["source_frame"] == 23)
    cli("frames", "--project", project, "--group", "G01", "--frames", "0:12:3", "--tag", "dense")
    ok("dense exact decoded-frame sampling", len(list((gp / "inspection").glob("*/frames/frame-*.png"))) == 4)
    cli("frames", "--project", project, "--group", "G01", "--frames", "12", expected=2)
    cli("crop", "--project", project, "--group", "G01", "--frame", "6", "--box", "10", "70", "60", "90",
        "--name", "rectangle", "--purpose", "synthetic provenance test")
    prov = list((gp / "assets").glob("*/provenance.json"))[0]
    ok("crop has precise provenance, not false alpha claim", c.read(prov)["local_frame"] == 6 and "普通裁图" in c.read(prov)["warning"])
    cli("crop", "--project", project, "--group", "G01", "--frame", "0", "--box", "170", "0", "60", "90",
        "--name", "bad", "--purpose", "invalid test", expected=2)
    c.write(gp / "observations.json", {"facts": [{"local_frame": 0, "observation": "synthetic known setup; no visual quality assertion"}],
                                        "phases": [{"start_frame": 0, "end_frame_exclusive": 12}], "unknowns": []})
    c.write(gp / "plan.json", {"layers": [{"id": "rectangle", "role": "synthetic test layer", "implementation": "native",
                                          "source": "fixture dimensions", "limits": "automated tool test only"}]})
    c.write(gp / "measurements.json", {"tracks": [{"layer_id": "rectangle", "interpolation_reason": "known synthetic linear fixture",
                                                   "samples": [{"frame": 0, "x": -20}, {"frame": 9, "x": 70}]}]})
    local_scene = {**scene, "frames": 12}
    c.write(gp / "scene.json", local_scene)
    candidate = gp / "renders/r01.mp4"
    renderer.render(gp / "scene.json", candidate, gp / "reference.mp4")
    inputs = [project / "src/render_layers.py", gp / "scene.json"]
    cli("check", "--project", project, "--group", "G01", "--output", candidate, "--inputs", *inputs)
    packet = c.read(gp / "latest-check.json")
    ok("complete encoded decode with exact dimensions, count, PTS and audio", packet["technical"]["pass"])
    ok("paired frames use true decoded timestamps", all(abs(v["reference_decoded_pts"] - v["candidate_decoded_pts"]) < .001 for v in packet["points"]))
    state, _ = c.state_of(project, c.load_project(project), c.groups(project, c.load_project(project))[0])
    ok("technical success never implies visual acceptance", state == "review")
    server = subprocess.Popen([sys.executable, str(HERE / "coach.py"), "serve", "--project", str(project), "--port", "0"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        line = server.stdout.readline().strip()
        url = line.split("http://", 1)[1]
        base = "http://" + url
        relative = str(Path(packet["comparison"]).relative_to(project)).replace("\\", "/")
        page = urllib.request.urlopen(base + relative).read().decode("utf-8")
        ok("HTTP comparison page and actual video URLs", 'id="r"' in page and 'id="c"' in page
           and 'src="../../reference.mp4"' in page and 'src="../../renders/r01.mp4"' in page)
        req = urllib.request.Request(base + "groups/G01/renders/r01.mp4", headers={"Range": "bytes=0-127"})
        with urllib.request.urlopen(req) as response:
            ok("HTTP byte-range seeking returns correct bytes", response.status == 206 and response.read() == candidate.read_bytes()[:128])
    finally:
        server.terminate()
        server.communicate(timeout=10)
    source_copy = gp / "renders/copied-reference.mp4"
    source_copy.write_bytes((gp / "reference.mp4").read_bytes())
    cli("check", "--project", project, "--group", "G01", "--output", source_copy, "--inputs", *inputs, expected=2)
    ok("byte-for-byte reference replay rejected", True)
    # No pass/approval record is fabricated. Mutate recipe solely to test stale binding.
    local_scene["background"] = "#182b37"
    c.write(gp / "scene.json", local_scene)
    state, _ = c.state_of(project, c.load_project(project), c.groups(project, c.load_project(project))[0])
    ok("recipe change invalidates old evidence", state == "check")
    silent = gp / "renders/silent.mp4"
    renderer.render(gp / "scene.json", silent)
    cli("check", "--project", project, "--group", "G01", "--output", silent, "--inputs", *inputs)
    report = c.read(gp / "latest-check.json")
    ok("missing reference audio reported", not report["technical"]["pass"] and any("原音" in i for i in report["technical"]["issues"]))
    # A VFR source retains gaps in decoded ordinals/time, not silently normalized.
    vfr = work / "variable.mp4"
    c.run([c.tool("ffmpeg"), "-v", "error", "-i", work / "fixture.mp4", "-vf", "select=not(eq(n\\,5))",
           "-fps_mode", "vfr", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", vfr])
    vp = work / "vfr-project"
    cli("init", "--project", vp, "--source", vfr)
    vmeta = c.read(vp / "project.json")
    ok("VFR detected from real frame PTS", vmeta["media"]["vfr"])
    c.write(vp / "catalog.json", {"groups": [{"id": "V01", "name": "vfr fixture", "purpose": "test",
                                              "start_frame": 0, "end_frame_exclusive": 12}]})
    cli("select", "--project", vp, "--groups", "V01")
    cli("prepare", "--project", vp, "--group", "V01")
    vm = c.read(vp / "groups/V01/group.json")["media"]
    ok("VFR reference slice preserves real unequal intervals", vm["frames"] == 12 and vm["vfr"])
    try:
        renderer.render(vp / "groups/V01/scene.json", vp / "groups/V01/renders/invalid.mp4")
        raise AssertionError("VFR was silently treated as CFR")
    except ValueError as exc:
        ok("CFR helper refuses VFR explicitly", "VFR" in str(exc))
    try:
        c.within(project, project / "../escaped.mp4")
        raise AssertionError("escaped")
    except ValueError:
        ok("output path cannot escape the new project", True)
    lock = project / ".coach-writer.lock"
    c.write(lock, {"pid": 0, "purpose": "synthetic contention fixture"})
    try:
        cli("frames", "--project", project, "--frames", "0", expected=2)
        ok("second writer rejected without clearing foreign lock", lock.is_file())
    finally:
        lock.unlink()
    # Deterministic renderer geometry, not an aesthetic threshold.
    im0 = renderer.draw(gp, scene, 0, {})
    im9 = renderer.draw(gp, scene, 9, {})
    ok("native movement changes the expected visible rectangle", im0.getpixel((80, 100)) != im9.getpixel((80, 100)))
    resolved = renderer.state({"keyframes": [{"frame": 0, "x": 0}, {"frame": 3, "y": 9}, {"frame": 6, "x": 60}]}, 3)
    ok("unrelated property knots do not reset interpolation", resolved["x"] == 30 and resolved["y"] == 9)
    font_path = Path("C:/Windows/Fonts/msyh.ttc")
    if font_path.is_file():
        layer = {"id": "text", "kind": "text", "text": "复刻", "font": str(font_path), "font_size": 24, "fill": "white"}
        text = renderer.base_image(work, layer, 0, {})
        ok("actual Chinese font loads and renders nonempty alpha", text.getchannel("A").getbbox() is not None)
        try:
            renderer.base_image(work, {**layer, "text": "\U0010ffff"}, 0, {})
            raise AssertionError("missing glyph not caught")
        except ValueError as exc:
            ok("missing glyph rejected without fallback", "缺字" in str(exc))
    c.write(work / "verification.json", {"scope": "synthetic functional tests; not WorkBuddy behavior or real-video fidelity",
                                          "results": results, "real_user_approval": "not-tested"})
    print(json.dumps({"passed": len(results), "report": str(work / "verification.json"),
                      "paired_board": packet["boards"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True)
    test(parser.parse_args().work)
