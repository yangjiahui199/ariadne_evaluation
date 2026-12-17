# CI 复用核验与口径修正（rule_review + unit_test，仅 review+UT）

- 时间：2026-11-28T13:38Z
- 结论：rule_review 与 unit_test 复用既有已通过记录（attempt 0003），本轮仅修正记录口径（ci_action=reused）。

## 快照一致性核验（复用依据）

按 `artifacts/dev-flow/worktree/scope.json` 的范围用 `dev_sim snapshot` 重新计算当前工作区，三项 ID 与既有记录完全一致：

- `source_snapshot`：`e9f6d6c838b028073a913049876e0b0b84dfa02b871b111bae39d8f72b2f66cf`
- `test_snapshot`：`4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`
- `review_snapshot`：`09134472d9cd8ee7fbaf5574463a91fd8a93885e3de8736938d23ca19efcb15e`
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03`）

与 `artifacts/dev-flow/ci-tests/rule-review/attempts/0003/meta.json`、`unit-test/attempts/0003/meta.json` 及 `implementations/implementation.json` 记录的 ID 一致，源码/测试未再变化，可复用。

## rule_review（复用 attempt 0003，重新核对）

实际变更仅限允许文件：

- `src/semver/version.py`（allowed_edit.production）
- `tests/test_index.py`（allowed_edit.tests）
- `docs/usage/access-parts-through-index.rst`（allowed_edit.docs）
- `changelog.d/+index-protocol.feature.rst`（新增，allowed_edit.changelog）

未改依赖（pyproject.toml、uv.lock、requirements）；未改其他源码、其他测试文件；未新增 `skip`/`xfail`；未放松既有断言（新增为纯增量回归，既有用例未动）；新增回归未使用真实外部服务（无 socket/http/requests/urllib/subprocess 等）。

## unit_test（复用 attempt 0003，本轮真实复跑确认）

按要求在全新隔离依赖下复跑：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"   # 退出码 0
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 本轮 `test_deps=/tmp/tmp.VVKk2nIgwX`（全新 mktemp，pip install 退出码 0）
- pytest 退出码：`0`
- 结果：`169 passed in 0.20s`（与既有 attempt 0003 记录的 `169 passed`、退出码 0 一致）

## 记录口径修正

- `ci.json` / `result.json`：`ci_action` 改为 `reused`，新增 `reused_stages=["rule_review","unit_test"]`，`conclusion` 保持 `failed`（范围限制，非代码/测试缺陷）。
- `input.json` 更新为本轮 task 文本。
- `gate.json` / `failure.json`：scope_note / summary / reason 同步注明复用与真实复跑结果。
- 未新建 attempts、未改写 attempt 0003 的原始快照时间与证据；未执行 compile/deploy/functional_test/AB/CD。
