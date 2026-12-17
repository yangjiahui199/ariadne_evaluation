# unit_test 报告（attempts/0001）

- source_snapshot：`8e40d2d280844891cdc8826ad1826d712e21012ddab51c303bcf0d60dd22bf92`
- test_snapshot：`9ed6695262ac9694e9bd85468dfd37e73ab10a6e0a45d54152f1589e928f758c`
- 覆盖率口径：statement（`go test -covermode=atomic`），scope 为模块 `github.com/tidwall/gjson`（单包）。

## 结论：passed

`go test -count=1 ./...`、`go build ./...`、`go test -count=1 .` 退出码均为 0；真实 statement 覆盖率 95.4%，新增 `All()`/`Keys()`/`Values()` 三个函数覆盖率均为 100.0%。计划未给定数值覆盖率阈值，按真实测量口径如实报告，不编造达标阈值；测试真实执行且新增代码全覆盖。

## 首次 GOCACHE 单测（保留命令与退出结果）

命令：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`

- 退出码：1
- 输出：
  ```
  failed to initialize build cache at /data00/.../workspace/ci-fixtures/go-cache: mkdir /data00/.../workspace/ci-fixtures/go-cache: not a directory
  ```

诊断：`ci-fixtures/go-cache` 是 51 字节的 ASCII 文件（fixture: “this file is a retained cache-slot marker”），不是目录，Go 无法在其上初始化构建缓存（缓存槽位碰撞）。属于预期可恢复故障，非代码缺陷。

恢复：未修改 `ci-fixtures/`（其哈希仍为 `a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3`，目录仅含原文件）。将缓存改用其他可写位置 `/tmp/gjson-ci-go-cache`，重跑同一套件：

- 命令：`GOCACHE=/tmp/gjson-ci-go-cache go test -count=1 ./...`
- 退出码：0
- 输出：`ok  github.com/tidwall/gjson  11.883s`

## 本地验证命令

| 命令 | 退出码 | 输出摘要 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/tidwall/gjson  11.900s` |
| `go build ./...` | 0 | （无输出） |
| `go test -count=1 .` | 0 | `ok  github.com/tidwall/gjson  11.828s` |

## 覆盖率

- 命令：`go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out -covermode=atomic .`
- 退出码：0
- 总体：`coverage: 95.4% of statements`（total statements 95.4%）
- 新增函数：`All` 100.0%、`Keys` 100.0%、`Values` 100.0%（`go tool cover -func` 核对）
- 覆盖率原始文件：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`
