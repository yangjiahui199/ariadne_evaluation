完成。

本轮 `requirement_plan` 阶段已按「修改（updated）」路径在原计划上更新并核验通过，并已落盘固定最小结果。

**语义判断**：本轮 task「保留有限 Decimal 精度及旧接口」与上一轮（input.json 记录的「C 编码器与纯 Python 规则一致」）不同——新增「有限 Decimal 保留精度**和已有尾零格式**」「普通 float 无特殊行为漂移」「分别验证两种编码器」，属于对现有需求的调整/补强，因此在原 `plan.json`/`plan.md` 上修改，保留稳定 ID 与未受影响内容（req-2/req-3/req-4、acc-2..acc-7、todo-1/todo-2/todo-5）。

**需求调整**：
- req-1 补强为「有限 Decimal 保留精度与已有尾零格式」（含尾随零与小数位、等价 `str(d)`、双后端一致、基线保持）。
- 新增 req-5「普通 float 无特殊行为漂移」（非有限 float 的 allow_nan/ignore_nan 与规范 token、有限 float 精度/表示保持基线，float 路径不改）。
- acc-1 补「保留已有尾零格式 + 分别验证两种编码器」；新增 acc-8（float 无漂移，`test_float.py` 全量通过 + float 路径未改）。
- todo-3/todo-4 补尾零格式用例、`test_float.py` 核验与「分别验证两种编码器」，并挂接 req-5。

**五项门禁**：全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

**调度决定**：`ab_required=false`、`cd_required=false`（task 明确「不执行…AB/CD」）。失效范围 `invalidated_nodes=["implement","ci_test"]`。

已落盘：
- `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`
- 同步更新 `input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`，追加 `changes.jsonl` 与 `logs/analysis.md`。

本阶段只做需求规划；`build_ext --inplace` 编译与 `unittest discover` 属于后续 implement/ci_test 阶段。