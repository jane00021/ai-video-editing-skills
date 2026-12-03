# 本期声音决策记录

创建 `analysis/sound-decisions.json`，顶层为 `opportunities` 数组。机会来自完整句群的画面、辅助字幕、情绪和判断，按实际表达合并，不给每秒或每个词强制建项。

每项：
- `id`, `spokenMeaning`, `visibleAction`, `salient`, `requiredRoles`（角色ID见sound-families），`intensity`（本句1–3，不是源音量）。
- `decision` 为 `use` 或 `silence`；`reason`解释当前观众体验、职责和留白；`actionRemoved`在动作已删时标true。
- `comparedCandidates`记录实际候选ID与比较理由，不是选声目录的完整复印。
- `events`每项：`assetId`, `sha256`, `semanticRole`, `primaryOrSupport`, `anchorSeconds`, `sourceStartSeconds`, `durationSeconds`, `alignment`（有效起音/主瞬态/持续区间），`auditionStatus`（实际范围；未听写`not-directly-auditioned`）。需要时加`peakOffsetSeconds`, `naturalTailEnd`, `gainDb`, `musicRoom`, `transferReason`（知识库未列出的功能转用理由），`nativeActionReceipt`。

混音时为显著主声记录本期实际声体、旁白/音乐遮蔽与目标理由，执行sound-mix-execution.md和sound_mix_audit.py。固定gainDb并不证明可辨，实际分轨重建和本句对比才能发现丢失声体。

主声完成语义或情绪，辅声完成必要运动；一个声音可以同时承担二者，明确它的主要职责即可。合理的新转用写理由，不能被既有标签禁止。主口播字幕静态，不能为它虚构打字动作。

配声前 `sound_knowledge.py recommend --role <role> --query <context> --limit 0`比较候选；混音后 `sound_knowledge.py review --plan <本期>/analysis/sound-decisions.json`检查身份和漏项。发现与原声/画面的不适配需由助手修正，不能让数值通过冒充听感通过。

`comparedCandidates`须使用真实库ID，并逐候选写本处的`reason`：声义、音色/声体、时间形态、旁白遮蔽或明确留白理由。复制画像说明/basis不等于比较。`finalMixInput`记录最终编码实际PCM的path/SHA，供review-render核对混音审计与编码输入。源未耳听、峰体处理未听过，继续标未验证；不能用更高RMS替代音色判断。
