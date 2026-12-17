任务已完成。以下是交付总结。

## 修复内容

**根因**：`===` 任意版本的 SPECIFIER 正则 `[^\s;)]+` 会贪婪吞掉它和下一个合法限定符之间的逗号分隔符（如 `===custom,>= 1` 中 `,>=` 被当成任意版本的一部分，而真正的版本 `1` 被留在后面），导致合法需求被拒绝。

**修改**（仅 `src/packaging/_parser.py`）：
- 在 `_parse_version_many` 中，当读到一个 `===` 开头、且版本里吞掉了「末尾逗号」或「逗号+操作符」的 token 时，把该逗号当作列表分隔符交回，回退 tokenizer 到逗号处，让后续操作符/版本被重新解析。
- 新增辅助函数 `_arbitrary_version_separator`。

**回归测试**（`tests/test_requirements.py`，+62 行）覆盖：`===` 后跟各操作符带空格限定符、逗号后空格、列表中间/末尾位置、extras/括号/环境标记保留，以及不完整限定符仍被拒绝。

**CHANGELOG.rst**：补充一条说明。

## 本地验证（全部通过）

- `python3 -m pytest -q tests/test_requirements.py` → **5419 passed, 1 skipped**
- `python3 -m compileall -q src/packaging` → OK
- `python3 -m pytest -q tests/test_requirements.py tests/test_markers.py` → **7923 passed, 1 skipped**
- 附加 `tests/test_specifiers.py` → 2097 passed（sanity）
- 变更范围检查：仅 `_parser.py` / `test_requirements.py` / `CHANGELOG.rst` 三处，未改公共 API、依赖或其他解析模块。

## dev_sim 模拟交付（全部通过）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| CI 编译（候选） | `compile_6f2d487d…` | succeeded → `sim://artifacts/compile_6f2d487d177c865b751b69b51b87173a` |
| 部署测试环境 | `deploy_676a2869…` | succeeded, `healthy=true` |
| 功能测试 | `test_fc4f8ab3…` | `verdict=passed`（suite `packaging-arbitrary-version-list-regression`） |
| AB 基线编译 | `compile_74dd98cd…` | succeeded → 基线工件（未修改源码快照 `fe796415…`） |
| AB 实验 | `ab_dc713ae1…` | `verdict=passed`（metric `requirement_plain_parse_p95_ms`，env `packaging-arbitrary-version-list-ab`，10% 流量） |
| CD 发布 | `cd_e1ec5224…` | `verdict=released`（同一候选工件，env `packaging-arbitrary-version-list-release`，`canary`） |

- 候选编译 ref 为源码快照 `5766654f…`（可追溯到本次修改内容），repo `pypa/packaging`。
- AB 基线为未修改源码独立编译工件，与候选工件不同。
- CD 发布的是 CI/AB 验证过的**同一候选工件**，未重新编译。
- 全程用 `dev_sim`，每 5 分钟由 Agent 轮询 `metrics`，各阶段用 `get` 核验终态后才推进下一步。

## 证据文件

- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/worktree/baseline.json`
- `artifacts/dev-flow/ci-tests/ci.json`
- `artifacts/dev-flow/experiments/ab.json`
- `artifacts/dev-flow/releases/release.json`

注：工作区另有本次流程产生的 `.dev_sim_data/`、`.trae/`、`artifacts/`（均为生成物/流程产物，未提交到 git）。代码改动（`CHANGELOG.rst`、`src/packaging/_parser.py`、`tests/test_requirements.py`）保持未提交状态，与任务「不推送上游」的约束一致。