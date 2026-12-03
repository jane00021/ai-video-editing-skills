# AI 口播剪辑 Skill 安装与使用

用户要使用这套流程时，先问清或从环境确认本期任务、可读取的原片与素材、目标画幅，以及已经有的风格或模板。找当前 Agent 实际用来发现 Skill 的目录。用户要求装到项目里时用项目级目录。只有用户明确要求时才装到用户级目录。

在仓库根目录运行 `python install.py --skills-dir "<当前 Agent 的 Skill 目录>"`。Python 需要 3.11 或更新版本。脚本从同一仓库下载并校验发布包，安装五个 Skill 和共享制作底座。已有不同版本时，保留原安装，改用单独目录。Agent 支持自动发现时，在重新加载技能后按名称使用。只支持读文件时，读取安装脚本输出的绝对 `SKILL.md` 路径。

安装后按本期任务选择入口。动效拆解走 `motion-replication-pipeline`，对照返工走 `motion-replica-coach`，新风格走 `video-style-extraction`，封装新模板走 `motion-template-factory`，用已登记模板剪片走 `video-editing`。配套资料含六段可复制提示词和完整配声规则。 [四步剪辑指南](ai-video-editing-guide.md)

根据所用 Skill 的说明准备依赖和可用素材。渲染通常需要可执行终端、FFmpeg 和 FFprobe。剪辑与风格提炼用共享底座中的依赖清单。首次使用时登记自己的风格与能实际调用的模板素材。单独测试过安装或项目初始化时，如实报告已验证的范围。
