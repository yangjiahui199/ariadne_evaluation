# 消融实验评分修复结果

批次：`ariadne-ablation-full-deepseekv4`。最终 200 / 200 评分通过完整校验，原 20 项评分失败全部修复。

- 10 项修正收集阶段的候选绑定：按运行时声明范围逐文件比对归档，两轮源码一致才统一指纹，保留原始标识和证明。
- 2 项修正 AB 业务判定：独立基线工件未采用、指标名称不匹配。平台成功状态和实际时间保留，业务判失败并扣除相应分值。
- 修正阶段尝试引用、时长指标覆盖、顺序判定、越界或错误类型的证据引用，重新计算分值与可靠完成指标。
- 修复校验器将物理成功强制等同于业务完成的冲突，并对声明的发布候选门禁检查顺序计分。
- Google UUID 的冻结候选确实发生文档变化，保留发布失败和零分；不通过缩小受评范围掩盖实际修改。

评分器全部 39 项测试通过，整批 200 项 Schema、证据引用、算术、候选关联及标记哈希校验通过。回归另外修复了三项原有评分：

- `pygments-kotlin-companion-multi/ariadne_skill_only/repeat-1`
- `semver-index-protocol-multi/ariadne_skill_only/repeat-2`
- `simplejson-decimal-nonfinite-multi/ariadne_full/repeat-1`

原有 180 份评分中的 177 份正文保持不变。校验器变化后的成功标记版本签名已统一更新，并保留修改前标记。

未重跑被测任务、CI、AB、CD。实验元数据、执行事件、实际消息与时间、模型用量、成本汇总和等待轨迹保持不变。评分成功仅表示产物有效，真实业务失败与违规继续计入结果。

## 审计文件

- `summary.json`：最终验证汇总。
- `validated-scores.json`：全部 200 项评分快照。
- `runs/<case>/<mode>/repeat-N/original/`：修复前收集、评分及标记备份。
- `runs/<case>/<mode>/repeat-N/collection-diff.json`、`score-diff.json`：逐字段修改记录。
- `runs/<case>/<mode>/repeat-N/result.json`：每项修复结果。
- `checker-provenance-backups/`：更新校验器签名前的成功标记。
- `checker-original.py`：校验器修改前的版本。
- `interrupted-repair-attempts.json`：修复进程中断的审计记录；对应项已在后续尝试成功。

## Review 问题后续修复

Simplejson 的 `.coverage` 报告按原任务声明排除，正式评分更正为 **46.785714285714285**。每次修复采用完整的前态快照，异常与中断恢复本次修复前的有效结果。整批验证现在复用原评分器完整输入预检。

新增 8 项回归测试及评分器 39 项测试通过；200 / 200 项完成原始执行重建、证据与输入签名检查及评分校验，失败 0 项。详见 `review-fixes.md` 和 `review-fixes.json`。
