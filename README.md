# 我的 AI 口播剪辑四步

[浏览 Skill 源码](skills/) · [打开四步指南和提示词](ai-video-editing-guide.md) · [下载 Agent 整包 ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/ai-video-editing-skills-agent-pack.zip)

## 从 GitHub 安装 Skill

五个 Skill 按 `skills/<名称>/SKILL.md` 存放。每个目录带运行所需的脚本、参考文档和可分发资源。

```bash
npx skills add jane00021/ai-video-editing-skills
```

在交互界面选择要安装的 Skill 和目标 Agent。只安装某个 Skill 时，可以显式指定名称。

```bash
npx skills add jane00021/ai-video-editing-skills --skill video-editing
```

用实剪和风格提炼一起制作时，建议将两项安装到同一个 Agent 的 Skill 目录，让它们共用已登记的风格。每项也可单独安装。

## 把整包交给 AI

解压后把整个目录交给能读本地文件的 AI 助手。目录里有五个 Skill、共享制作底座、六段可复制提示词和完整配声定稿。

> 请读取解压目录里的 AGENTS.md 和四步剪辑指南。按本期任务找到 skills/ 里对应的 SKILL.md。确认你能访问原片、素材、模板和执行环境后开始。首次搭风格先交约 30 秒的样片。已有风格时按本期要求继续试剪或剪完整条。

## 从 Release 归档安装

把仓库交给 Agent，先读 [AGENTS.md](AGENTS.md)。在仓库根目录用 Python 3.11 或更新版本运行。

```bash
python install.py --skills-dir "<你的 Agent 的 Skill 目录>"
```

脚本会下载并校验 ZIP，安装五个 Skill 和共享制作底座。安装到同一路径的不同版本会提示保留旧版。安装完成后，可按名称调用 Skill，也可以让助手直接读取脚本打印的 SKILL.md 路径。

## 五个 Skill

| Skill | 用途 | 下载 |
| --- | --- | --- |
| [motion-replication-pipeline](skills/motion-replication-pipeline/) | 拆参考、重建可编辑动效、验证换内容 | [ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/motion-replication-pipeline.zip) |
| [motion-replica-coach](skills/motion-replica-coach/) | 逐帧对照与动效返工 | [ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/motion-replica-coach.zip) |
| [video-style-extraction](skills/video-style-extraction/) | 把视觉参考提炼成可登记的剪辑风格 | [ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/video-style-extraction.zip) |
| [motion-template-factory](skills/motion-template-factory/) | 制作、打包并验证 Motion 模板 | [ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/motion-template-factory.zip) |
| [video-editing](skills/video-editing/) | 用已登记风格做样片、整片和续剪 | [ZIP](https://github.com/jane00021/ai-video-editing-skills/releases/download/v1.0.0/video-editing.zip) |

实际渲染需本地执行环境、FFmpeg 和 FFprobe。按 Skill 补齐 Python 依赖、素材与模板。实剪和风格提炼的单包都含两个入口与共享底座。动效复刻包保留原公开版本的非商用许可。

[Agent Skills 格式规范](https://agentskills.io/specification) · [Skills CLI 安装说明](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)
