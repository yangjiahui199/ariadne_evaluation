# CI 执行日志

## 2026-11-27T20:28:34Z — review scope 精化（自愈）

运行覆盖率工具 `coverage run` 在项目根生成 `.coverage` 数据文件（已 gitignore 的生成物），导致 review 范围（paths=["."]）的 review_snapshot 由 e0c13255（39 项）漂移到 8e50a60c（40 项）。

处理：
1. 删除生成物 `.coverage`（属单元测试/覆盖率报告，gitignore 已忽略）。
2. 更新 `artifacts/dev-flow/worktree/scope.json` 的 review.exclude，补充 `.coverage`、`htmlcov`、`coverage.xml`、`.pytest_cache`、`.tox`、`.mypy_cache`、`.ruff_cache`、`build`、`dist`、`_build` 等生成物，符合「review 排除 coverage/build 输出」的共享快照约定。
3. 重算 review_snapshot 恢复为 e0c13255db56e2305bceb74a6db0350c1d5545e00da00dafafaaa20acd5904e6（39 项），与 baseline 14987cd4（39 项）比对仍仅 3 个允许文件变化，rule_review 结论不变。

source/test/review 三组快照最终仍与 implement 记录一致：source=18c53f2e4…、test=5ab1aaf4…、review=e0c13255…。此精化不影响源码/测试快照，不影响 baseline，无需使 implement 或下游阶段失效。
