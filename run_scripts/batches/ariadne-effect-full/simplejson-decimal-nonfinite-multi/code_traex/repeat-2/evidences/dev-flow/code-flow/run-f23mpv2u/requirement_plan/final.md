完成。

本阶段（dev_flow/requirement_plan）已按当前有效需求「更新用户可见的说明」完成需求计划修改并核验通过：

- **需求落地**：新增 `req-7`（在 `CHANGES.txt` 或对应编码参数说明 `index.rst`/`encoder.py` docstring 补充 `simplejson.dumps` Decimal 序列化的新行为、边界与兼容例子，写清有限 Decimal 精度无变化、NaN/sNaN/Infinity 下 allow_nan/ignore_nan 行为，仅文档不新增功能），新增 `acc-11` 映射该需求，`todo-5` 更新为具体文档更新任务并关联 `req-7`，约束与 `protected_paths` 补「只更新说明、不改变运行时代码」「说明须与实际实现一致」。
- **未受影响内容保留**：`req-1..req-6`、`acc-1..acc-10`、`todo-1..todo-4` 及其稳定 ID 全部保留。
- **五项门禁**：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 均 passed（写入 `gate.json`）。
- **业务产物**：`input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`（新增 `CHANGES.txt` 读取记录）、`changes.jsonl`、`logs/analysis.md` 均已更新，JSON 均校验通过。
- **固定门禁文件**：`artifacts/dev-flow/requirement-plans/result.json` 已写入 `{"conclusion":"succeeded","ab_required":false,"cd_required":false}`。

注：本阶段只做需求计划与门禁核验（规划），不实施文档编辑与 UT；实际的 `CHANGES.txt` 补充与本地 review+`unittest discover` 由后续 implement/ci_test 阶段按 `todo-5`/`acc-11`/`todo-4` 执行，`invalidated_nodes=["implement","ci_test"]` 已记录。