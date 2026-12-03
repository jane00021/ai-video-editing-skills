# 语义分段制作与禁止循环

用户明确的新制作规则（2026-11-15），优先于旧文档中“表达需要即可复用”的宽泛例外。

- 先理解全片，再按约一分钟的完整语义单元分段制作；不是按整60秒硬切。逐段深入分析、选素材、比较原生机制、编排、内部检查和编码，当前段完成后再做下一段，最后拼接。整片授权仍有效，不因此每段额外等待审批；用户要求分段审看时遵从。
- 全片共用已用动效账，分段不清零。禁止把前段动效组序列轮换/循环铺到后段；禁止独立任务重复画面动效、字幕动效、同机制或换ID却同轮廓。只有真正承担章节切换等统一导航职责的动效可重复，须有具体章节边界与导航用途；“不同素材/不同任务/适合/统一风格/有必要性文字”均不能豁免。一个未中断实例内持续解释不算重新出场；修复或精确保留已认可原片不算新增复用。
- 优先寻找本地素材或者用户提供的素材，并且再用MG／SVG辅助原生基础动效。不是“没有素材才用MG/SVG”：真实素材承担证据/对象身份，MG/SVG辅助关系、过程与强调，两者结合当前口播分配职责，不强迫每句话堆装饰。记录搜索位置、用户素材、实际源身份及辅助用途；MG/SVG只进入原生支持槽，不替代全局排版与运动。
- 每句群先写口播意义、情绪和论证作用、观众前后理解变化，再确定实际素材状态变化。画面、辅助字幕、音效与音乐让位都对齐真实词点和可见动作；动作结束则相应声尾结束/自然释放。保留有理由的无新增动作/声音，不为凑数量逐字配声。
- 制作前在同一selection-plan登记 `segmentExecution`：`mode=semantic-sequential`、`activeSegmentId`、`segments:[{id,beatIds,semanticBoundaryReason,status}]`。只有一个active；其余是planned或complete，下一段开始前当前段必须complete。预先理解全片不等于同时批量制作全片。
- 已做前段的真实动效账由completionReceipt绑定的usage自动导出，priorNativeUsage不接受手填替代。当前段各nativeChoice记录归一化mechanism与silhouette；重复仅可用 `repeatException:{type:'chapter-transition',chapterBoundary, navigationReason}`，且实际确为导航动效。每句群 `materialDecision:{strategy:'existing-local'|'authored-mg-svg'|'presenter-only',searchRoots,reason,...}`；前两者需有真实 `sources:[{path,sha256}]`，原创还需支持该槽的nativeSlot说明。引用源不是证明已植入，最终调用收据仍须对应。

失败回到选型/编排，在制作前阻断；不能靠末端补理由表把循环放行。字段核验不是审美认证，不能诚称技术通过就是完整按方法完成。

执行以enforced-execution.md v2为准：前段complete必须有不可变完成收据，当前段独立实例；布尔认可复用不放行。
