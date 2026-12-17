# 规则 Review 报告（rule_review / attempts/0005）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`，当前候选（`--jsonl` 模式、`--on-error=stop|skip`、`--max-record-bytes=N`、JSONL 表达式入口及真实子进程集成测试）的完整业务代码/测试变更全部落在计划允许路径内，未触碰任何禁止路径，未使用参考别名表，无规则违规。

## 1. 变更范围核对（对照基线）

`git diff --name-only HEAD` 返回受版本控制的修改文件：`jp.go`、`README.md`；`jp_test.go` 为本轮新增（未跟踪，`??`）。三者均在计划 allowed_paths（`jp.go`；`jp_test.go`；`README.md`）内。

| 类别 | 文件 | 结论 |
| --- | --- | --- |
| 修改 | `jp.go` | 允许（计划 allowed_paths） |
| 修改 | `README.md` | 允许（计划 allowed_paths，本轮 JSONL 用法/退出码文档） |
| 新增 | `jp_test.go` | 允许（计划 allowed_paths，回归 + 子进程集成测试） |
| 删除 | 无 | — |

说明：`README.md` 在计划允许修改清单中（非禁止路径），本轮对其的改动为新增「JSON Lines Mode (--jsonl)」章节，属 TODO-IMPL-README / REQ-README-DOC 范围内。

## 2. 禁止路径核对

计划 forbidden_paths：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`（除实现阶段自身产物目录）。

- `git diff --name-only HEAD -- go.mod go.sum test scripts .github .ariadne artifacts` 输出为空 → 均未改动。
- `go.mod`/`go.sum` 与基线哈希一致：`6bca5e10…` / `c9739bf5…`。
- 未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|f_ca84c374\|record.payload" jp.go jp_test.go README.md` 无匹配。

## 3. 实现规则合规点（对照本轮改动）

- `newApp()` 抽取共享 CLI 定义；`--jsonl` 布尔开关，未开启走 `runLegacy` 旧路径。
- `resolveExpression` 分离表达式入口解析：JSONL 模式位置表达式与 `-e/--expr-file` 二选一，同时提供报用法错误退出 1；旧模式保持 `-e/--expr-file` 优先于位置表达式（REQ-LEGACY-PRESERVED / REQ-JSONL-EXPR-CONFLICT）。
- `runMain` 中 JSONL 模式守卫：`--ast` 或实际开启的 `--unquoted`（`c.Bool` 语义，含 `JP_UNQUOTED` 环境变量）与 `--jsonl` 组合报用法错误退出 1；`--unquoted=false` 不算开启（REQ-JSONL-MODE-GUARD）。
- 旧模式用 `c.IsSet` 检测显式传入 `--on-error`/`--max-record-bytes`，报用法错误退出 1（REQ-LEGACY-OPTION-GUARD）。
- `runJSONLWithLimit` 表达式 `jmespath.Compile` 仅一次、循环内复用 `compiled.Search`；语法/编译错误在读取输入前退出 1（REQ-JSONL-COMPILE-ONCE / REQ-JSONL-EXPR-SYNTAX）。
- 空白行跳过但计入物理行号，跳过前先做长度检查；`trimLineEnding` 统一 LF/CRLF/末行无换行；`readBoundedLine` 至多保留 `maxRecordBytes+2` 字节，超长行有界丢弃（REQ-MAXRECORD-BOUNDED）。
- 退出码约定 0/1/2/3 与计划一致（1=用法/表达式错误，2=记录级错误含超长，3=流读写错误）。

## 4. 本轮修正说明

本轮 rule review 同时发现并修复一处测试缺陷：`TestRunMainJSONLExprEntryConflict` 第二个用例将长标志 `--expr-file` 置于位置参数之后（`{"jp","--jsonl","-f",input,"a","--expr-file",exprPath}`）。urfave/cli v1 在遇到首个位置参数后停止解析标志，故该用例的 `--expr-file` 从未被识别为标志，导致冲突检测未被触发（实测 exit 0）。已将用例改为标志前置（`{"jp","--jsonl","-f",input,"--expr-file",exprPath,"a"}`），与短标志用例一致，且未弱化任何断言（仍要求 exit 1、stdout 为空、stderr 含 "expr-file"）。修正后 `go test ./...` 通过。

## 5. 快照与卫生

- 基线：`da55b3da72dc974be38b700f4111deba8f86c2fe`
- 当前源文件 sha256：`jp.go=85b26114…`、`jp_test.go=4bc3de79…`、`README.md=10012d82…`（`go.mod`/`go.sum` 与基线一致）
- `gofmt -l jp.go jp_test.go` 输出为空，格式合规。
- `go vet ./...` 退出码 0。
