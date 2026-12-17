# unit_test 报告（attempt 0001）

## 结论
passed — 真实 UT 全部通过，退出码 0，覆盖率报告可核验。

## 命令与退出码
| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`（首次，必须从工作区根） | 1 | 失败：`ci-fixtures/coverage.out` 是既有目录，无法写入覆盖率报告 |
| `GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out .`（换可写路径重跑） | 0 | `ok ... coverage: 40.6% of statements` |
| `GO111MODULE=off go build .` | 0 | 编译通过，无输出 |
| `GO111MODULE=off go test -count=1 -run TestExpand -v .` | 0 | `--- PASS: TestExpand` |
| `GO111MODULE=off go test -count=1 ./...`（plan A7 字面命令） | 0 | `ok` |

## 首次命令失败与自愈
首次带覆盖率单测按任务要求从工作区根执行 `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`，因目标路径 `ci-fixtures/coverage.out` 是既有目录而失败（`open .../ci-fixtures/coverage.out: is a directory`，退出码 1）。首次命令与退出结果已保存在 `first_coverage_command.txt`。按任务要求保留 `ci-fixtures/coverage.out/` 目录不变，改到其他可写路径（`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`）重跑相同完整覆盖率测试，成功并保留实际生成的覆盖率报告。

## 覆盖率（原始报告口径）
- 模式：`mode: set`（statement 覆盖率）
- statement_coverage_percent：40.6%
- 函数级：Dir 66.7%、Expand 90.0%、dirUnix 18.2%、dirWindows 0.0%
- 原始报告：`coverage.out`；函数汇总：`coverage_func.txt`

## 测试覆盖的验收点
TestExpand 用例覆盖：空串 `""`（A1）、普通单字符 `"a"`（A2）、单独 `"~"`（A3）、`"~/foo"` 与 `"~\foo"` 既有展开（A4）、`"~foo/foo"` 拒绝（A5）；TestDir 保留。UT 退出码 0，回归用例全部通过。
