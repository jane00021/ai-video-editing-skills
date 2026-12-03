# 准备剪辑与风格提炼的执行环境

Python 3.11 或更新版本，PATH 中需要 ffmpeg 和 ffprobe。运行本 Skill 的 `python scripts/production.py --runtime-path` 可得到实际使用的制作底座位置。安装该目录 `requirements.txt` 的 Python 依赖，再运行 `python scripts/production.py check`。

初始资源索引为空。先按任务提供原片、可用的素材、风格参考和可以调用的模板。在制作底座的 `resources.json` 中填写授权动效库、字体、配乐和音效的实际路径。改完配置，运行该底座的 `scripts/publish_runtime.py --version <新的本地版本号>` 封存改动。变更音效库后运行底座的 `scripts/sound_knowledge.py build`。

在同一个 Agent 的 Skill 目录安装 `video-style-extraction` 和 `video-editing` 时，两个入口使用同一份运行底座。先用风格提炼入口按参考建立风格，登记后运行 `python scripts/production.py styles` 查标识。实剪入口随后能使用这个风格。如果两个入口分别配置过独立风格库，用环境变量 `AI_VIDEO_PRODUCTION_RUNTIME` 指明本次采用的底座目录。

制作和实际渲染由 AI 助手按本期口播、有权限使用的模板与输入完成。资源检查和工程初始化各有独立回执。
