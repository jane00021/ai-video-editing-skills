# 禁止循环与独立重复：统一执行规则

画面与辅助字幕按真实独立出场，分别检查同UID、同机制及同轮廓；改词、素材、颜色、ID、人物位置、任务名或必要性说明不能豁免。只允许真正承担章节导航的重复；需semanticRole=chapter-navigation和repeatException={type:chapter-transition,chapterBoundary,navigationReason,boundaryEvidence}。boundaryEvidence引用当前真实章节记录（id、role、fromChapter、toChapter），源与目标章节必须不同。

一个未中断、同instance、同continuityTaskId且时段精确相接的原生过程是一次出场；离开后再进入或换独立任务是新出场。同一句群有两次独立动效也查重复，不能以相同beatId跳过。主口播静态字幕、自然原景和常驻支撑底层不用伪装成新组。

选型由当前语义、容量、人物、读区和词钟决定，不为避重自造库外排版。章节候选仍比较真实替代与留白。执行选择的mechanism/silhouette必须按实际结构归一化，不能靠改名规避。

计划nativeChoices每次独立出场必须有occurrenceId。跨段账由前段segment-complete.json绑定的实际motion-usage生成，不接受手填priorNativeUsage或空账覆盖。只有editing-state inherit的认可/精确payload证据可继承，exactApprovedReuse布尔标志禁止。

实际账analysis/motion-usage.json的occurrences须含id、beatIds、groupId（完整UID）、kind、semanticTask、mechanism、silhouette、start/end、activeSpans、timingBasis、nativeReceipt(path/sha256)、encodedFrames、encodedObservation。连续实例另有instance/continuityTaskId；章导航另有上述例外。receiptRecords绑定真实收据。独立段输出使用whole-film表示当前输出全范围，而非声称原录音整片已交付。

segment_policy、motion_variety与mandatory_motion_review共同调用execution_policy.repetition；最终检查重新核前段真实收据。泛化必要性文字不再是放行条件。任一失败回compared，失效当前受影响句群的后续门禁；待审包也不豁免。

检查入/过冲/读稳/退与邻镜，诚实标注轮廓、素材和人物职责。统计用于发现惯性，不以数量证明质量，不重复渲染或扫描精确继承的认可画面。程序核身份和规则覆盖，语义/美术仍需实际观察。
