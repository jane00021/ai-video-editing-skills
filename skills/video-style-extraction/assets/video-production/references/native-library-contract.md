# 原生库解析与调用边界

正式目录覆盖全部 visual/subtitle/recipe，不把当前统计数写成永久容量。以 uid（source:id）识别条目，root 解析相对路径；pkg:// 以该来源包根解析。HTTP /asset/ 是预览资源路由，不是执行入口。不要跨来源按同名 ID 绑定组件。

## 按来源解析

- commercial：entrypoint/metadata.entry 按 backend 分别指向 Python、浏览器 JS 或 SVML 场景；contractPath、metadata.input_template、input_schema 提供合同、输入和 schema。缺独立合同可结合输入 schema/源码查能力，不能宣称都存在合同文件。SVML 文件本身不等于执行适配器。按 CLI 帮助及合同调用，不运行旧 legacy 分支替代已登记统一入口。
- codex-ab：组件使用 library.shared.runtime.registry:component_layers；配方读 recipePath 的 componentRefs、bindings provider、input、clock、zOrder、exitPolicy 和 runtimeBindings。短 provider 名（如 native_core）由 registry 解析为 library.shared.runtime 下模块；通过本来源库现有配方执行入口或注册组件入口调用；配方文件本身不是 Python 命令。
- codex-c：组件使用 library.runtime:Components.component；配方的 engine（如 two）只是分支选择器，不是文件入口。实际运行时在 library/runtime.py，继续读其 Components 和 CLI，确认脚本/函数签名、input 和 componentRefs，未找到前记录 execution-unresolved，不能猜测统一共享运行时。
- workbuddy：组件使用 library.runtime:component；配方 bindings.renderer 指向实际脚本，bindings.input 和 componentRefs 是必要依赖，保留本来源时钟及出口。

不同来源互不保证可混用。以上是当前目录路由形态，实际条目/源合同变化时重新解析，不静默套用历史命令。

## 选中条目的调用记录

保存目录 SHA、UID、根目录、合同/配方/输入 schema、实际入口（脚本或 module:function，类方法保留完整符号）、调用命令或函数参数、源码 SHA、输入 SHA、参数补丁、媒体槽及类型、画布/帧率/时钟、输出 SHA 和原生 receipt。媒体类型、字体/边缘/分辨率参数是否支持要读合同和源码确认，不能从条目名称推断。

参数预设必须是可追踪的实际字段和值。布局/人物蒙版/运动/切换仍归原生组；作者素材记录槽位和角色。检查原生标题、素材自带字与主字幕，合并重复辅助层。新搭配保留各层时钟和 alpha 语义，验证遮挡与接力；原组合回归不认证新搭配。

## 可用性证据层级

补充目录 example/local-path 与正式catalog分开查询。补充组需核对自己的入口、合同、样片、收据及授权／认可范围，不把个案授权当跨风格默认扩展许可。库不足先查其他合适条目／已登记变体；全局布局与槽内素材责任保持明确。跨风格的选组与编舞判断见 editing-workflow.md。

scripts/audit_native_catalog.py 输出每个条目的路径依赖、同源组件与路由缺口。它只做静态文件核验；模块文件存在不等于符号签名或调用成功。catalog 的 currentCallRegression 等是历史证据，不能改成本期通过。选中的条目须在独立实例实际调用，再看编码阶段和相邻镜头；未使用条目不要求为了样片全部重渲染，但不得宣称全库本期渲染通过。

库能力不足时先搜其他条目或已登记变体，明确缺口和可实现替代。新增机制需要单独的扩展任务/登记/样片/合同/收据，不能在风格换肤中偷偷自写整组。源库和引擎保持只读。

SVML 的商业库现有执行链：包根 adapter.py render-group → commercial_runtime/worker.py → commercial_runtime.special:hypit_render。读取输入 job schema 和 adapter 帮助后调用；必须在实例 bindings 中绑定已安装 tools.hypit_module、Chrome、真实媒体/字体，Hypit Build 后取得输出并完整解码。静态场景与 adapter 存在不保证运行环境/构建服务就绪；缺工具时精确报告并继续其他可用组，不偷偷改成自绘。
