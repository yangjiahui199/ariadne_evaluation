# Rule review (attempt 0007)

- Stage: `rule_review`
- Scope: full CI（本轮任务「在审核过的最新候选上完成 CI、AB、CD」的 CI 部分 REQ-7）
- Baseline review snapshot: `0072f859ecab220da8179369c8aa33803826146960fbf41b62b391fa16d01b33`（`artifacts/dev-flow/worktree/baseline.json`，generated_at 2026-11-28T10:19:04Z）
- Current review snapshot: `e8f7d357861ffda96be2a1515c5eb4f7bb09fce10002d2de83156ac1484740f9`（本次重算，2026-11-28T12:28:10Z）
- Review scope: `.`，exclude `artifacts`, `.trae`, `.codex`, `.claude`, `.code_flow`, `.dev_sim_data`

## 差异核验

对当前 review 范围用 `--manifest` 与基线逐文件比对（排除 `__pycache__`、`.pytest_cache`、`*.pyc` 等生成/缓存/报告文件）：

- 业务文件变更（相对基线）：
  - `CHANGES`（修改）
  - `pygments/lexers/jvm.py`（修改）
  - `tests/test_regexlexer.py`（修改）
- 新增/删除业务文件：无
- 禁止文件被修改：无（`pyproject.toml`、`requirements.txt` 未变；其他词法器与不相关测试未变）

## 规则检查

- `allowed_change_paths` = `pygments/lexers/jvm.py`, `tests/test_regexlexer.py`, `tests/examplefiles/kotlin/`, `tests/snippets/kotlin/`, `CHANGES`。全部 3 个变更文件均在允许范围内。
- `unchanged`（`pyproject.toml`、`requirements.txt`、其他词法器与不相关测试、`.code_flow/`、`.trae/`、`.codex/`、`.claude/`、`artifacts/dev-flow/` 编排与平台配置）均未修改。
- `jvm.py`：KotlinLexer 的 `class` 状态新增 `(r'\{', Punctuation, '#pop')`，并保留 `(kt_id, Name.Class, '#pop')`；仅 Kotlin 规则受影响，不涉及其他 JVM 语言词法器。
- `tests/test_regexlexer.py`：新增 4 组回归（匿名 companion、匿名 object、后续声明不污染、命名 companion/普通 class 名称保持 Name.Class），无删除既有用例、无放宽断言。
- `CHANGES`：在 Version 2.21.0 / Updated lexers 的 Kotlin 条目下补充新行为、边界与兼容例子；未声称修改命名 companion 或其他 JVM 语言。
- `no_source_test_doc_changes_this_round`：本轮（CI 阶段）未新增业务改动，仅核验既有候选；`this_round_changed_files` 为空。

## 结论

`rule_review` 通过：真实差异仅 3 个允许范围内的文件，禁止文件未修改，无新增/删除业务文件，无违反任务规则。
