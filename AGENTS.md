# AI 口播剪辑 Skill 安装与使用

用户要使用这套流程时，先问清或从环境确认本期任务、可读取的原片与素材、目标画幅，以及已经有的风格或模板。找当前 Agent 实际用来发现 Skill 的目录。用户要求装到项目里时用项目级目录。只有用户明确要求时才装到用户级目录。

仓库的 `skills/` 目录可从 GitHub 直接安装。使用 Skills CLI 时运行 `npx skills add jane00021/ai-video-editing-skills`，在界面选择本期需要的 Skill 和目标 Agent。只读取仓库文件的助手，可直接打开 `skills/<名称>/SKILL.md`，该目录包含脚本和参考资料。通过 Release 归档安装时，运行 `python install.py --skills-dir "<当前 Agent 的 Skill 目录>"`，或直接使用已解压的整包。

安装后按本期任务选择入口。动效拆解走 `motion-replication-pipeline`，对照返工走 `motion-replica-coach`，新风格走 `video-style-extraction`，封装新模板走 `motion-template-factory`，用已登记模板剪片走 `video-editing`。配套资料含六段可复制提示词和完整配声规则。 [四步剪辑指南](ai-video-editing-guide.md)

根据所用 Skill 的说明准备依赖和可用素材。渲染通常需要可执行终端、FFmpeg 和 FFprobe。剪辑与风格提炼用共享底座中的依赖清单。首次使用时登记自己的风格与能实际调用的模板素材。单独测试过安装或项目初始化时，如实报告已验证的范围。
