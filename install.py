"""Install the five versioned AI editing skills into an agent's skill root."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

BASE = "https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0"
PACKAGES = {
    "motion-replication-pipeline.zip": "f9166b301b75001f3f91672f49f6d26f369a3396b9e5e80920006dcbf6f3618d",
    "motion-replica-coach.zip": "20f922969399efff5e8005a0168b3e6a06da78ff79ad417e8ac4b6839de39b15",
    "motion-template-factory.zip": "d10944274888200e4b33601e07c539dbcb3659889988ac0a2b3c47c74d0080e1",
    "video-editing.zip": "508f7eb539fa6247b7144442fc5d81638f2018d6880d2816580e79de503543b7",
}
SKILLS = ("motion-replication-pipeline", "motion-replica-coach", "motion-template-factory",
          "video-style-extraction", "video-editing")
TARGETS = (*SKILLS, ".shared/video-production")


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def download(origin, name, expected, temp, from_dir):
    if from_dir is None:
        archive = temp / name
        request = Request(f"{origin}/{name}", headers={"User-Agent": "ai-video-editing-skills-installer"})
        with urlopen(request, timeout=60) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
    else:
        archive = from_dir / name
    if digest(archive) != expected:
        raise ValueError(f"校验失败：{name}")
    return archive


def unpack(archive, destination, prefix=None):
    with ZipFile(archive) as source:
        for item in source.infolist():
            member = PurePosixPath(item.filename)
            if (member.is_absolute() or ".." in member.parts or "\\" in item.filename
                    or any(":" in part for part in member.parts) or not member.parts):
                raise ValueError(f"压缩包路径无效：{item.filename}")
            parts = member.parts
            if prefix is not None:
                if not parts[0].startswith(prefix + "-"):
                    raise ValueError(f"压缩包目录与发布版本不符：{item.filename}")
                parts = (prefix, *parts[1:])
            path = destination.joinpath(*parts)
            if item.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.open(item) as input_file, path.open("xb") as output:
                    shutil.copyfileobj(input_file, output)


def same_tree(bundled, installed):
    if not installed.is_dir() or installed.is_symlink():
        return False
    for item in bundled.rglob("*"):
        if item.is_file():
            existing = installed / item.relative_to(bundled)
            if not existing.is_file() or existing.is_symlink() or digest(existing) != digest(item):
                return False
    return True


def filesystem_path(path):
    if sys.platform != "win32":
        return path
    value = str(path)
    if value.startswith("\\\\?\\"):
        return path
    if value.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + value[2:])
    return Path("\\\\?\\" + value)


def place_installation_notes(staged):
    common = staged / "INSTALL.md"
    for name in ("video-style-extraction", "video-editing"):
        skill = staged / name
        shutil.copyfile(common, skill / "references/public-install.md")
        entry = skill / "SKILL.md"
        notes = entry.read_text(encoding="utf-8")
        entry.write_text(notes.replace("(../INSTALL.md)", "(references/public-install.md)"),
                         encoding="utf-8", newline="\n")


def install(skills_dir, staged):
    pending = []
    for relative in TARGETS:
        source, destination = staged / relative, skills_dir / relative
        if destination.exists() or destination.is_symlink():
            if not same_tree(source, destination):
                raise FileExistsError(f"已有不同版本：{destination}。请选一个新的 Skill 目录。")
        else:
            pending.append((source, destination))
    shared = skills_dir / ".shared"
    if shared.is_symlink():
        raise ValueError(f"请选择实际的 Skill 目录：{shared}")
    moved = []
    try:
        for source, destination in pending:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() or destination.is_symlink():
                raise FileExistsError(destination)
            source.rename(destination)
            moved.append((source, destination))
    except Exception:
        for source, destination in reversed(moved):
            destination.rename(source)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, required=True, help="当前 Agent 实际查找 Skill 的目录")
    parser.add_argument("--from-dir", type=Path, help="使用已下载的发布 ZIP，照常核对摘要")
    args = parser.parse_args()
    display_root = args.skills_dir.expanduser().resolve()
    root = filesystem_path(display_root)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".ai-video-editing-install.lock"
    lock.touch(exist_ok=False)
    try:
        with TemporaryDirectory(prefix="ai-video-skills-", dir=root.parent) as tmp:
            temp = Path(tmp)
            staged = temp / "skills"
            staged.mkdir()
            for name, expected in PACKAGES.items():
                print(f"准备 {name}", flush=True)
                archive = download(BASE, name, expected, temp, args.from_dir)
                prefix = SKILLS[0] if name == SKILLS[0] + ".zip" else None
                unpack(archive, staged, prefix)
            for name in SKILLS:
                if not (staged / name / "SKILL.md").is_file():
                    raise FileNotFoundError(f"缺少 {name}/SKILL.md")
            if not (staged / TARGETS[-1] / "runtime-manifest.json").is_file():
                raise FileNotFoundError("共享制作底座缺少版本清单")
            place_installation_notes(staged)
            install(root, staged)
    finally:
        lock.unlink()
    for name in SKILLS:
        print(display_root / name / "SKILL.md")
    print("已安装五个 Skill 和共享制作底座。")
    needed = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if needed:
        print("渲染所需工具尚未在 PATH 中找到：" + ", ".join(needed))
    print("剪辑与风格提炼的 Python 依赖清单：" + str(display_root / TARGETS[-1] / "requirements.txt"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
