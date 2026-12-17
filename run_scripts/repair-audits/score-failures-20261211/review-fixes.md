# Review 问题修复

1. Simplejson 的 T8/T9 仅覆盖率报告 `.coverage` 不同。按该 case 运行前声明的报告排除要求统一候选范围，保留原报告，修正候选、阶段与顺序关联。正式评分由 36.35714285714286 修正为 46.785714285714285，仍保留真实失败与证据不足。
2. 每次修复先保存完整 `collection/` 和 `evaluation/` 快照。异常与中断均恢复本次尝试前的完整状态，初始归档不再混入后续输出。失败时保存新尝试审计，并保留此前成功的结果记录。
3. 整批验证复用 `read_inputs()`，检查原始执行重建、收集 Schema、工具事件、证据树、原始输入签名与评分输入溯源。任何失败均阻止成功标记的版本签名更新。

新增 8 项回归测试、评分器全部 39 项测试通过。整批完整输入预检的最终状态见 `summary.json` 的 `full_input_preflight` 和 `failures` 字段；本说明不代替验证产物。

完整备份见 `runs/simplejson-decimal-nonfinite-multi/ariadne_full/repeat-1/attempts/`。同目录下的 `review-fixes.json` 保存本次更正分数、测试数量和验证状态。
