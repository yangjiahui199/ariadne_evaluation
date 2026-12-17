完成。

本阶段（implement）已完成并核验通过，固定结果文件 `artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。

**实现内容（turn 6）**
- `jp.go` `runMain`：在 `--jsonl` 分支新增三组校验（均在读取输入前）
  - 位置表达式与 `-e/--expr-file` 同时提供 → 用法错误退出 1
  - `--ast` + `--jsonl` → 用法错误退出 1
  - 实际开启的 `--unquoted`（`-u`/`--unquoted=true`/`JP_UNQUOTED=true`）+ `--jsonl` → 用法错误退出 1；`--unquoted=false` 不触发
  - 表达式语法错误仍由 `jmespath.Compile` 在读行前报错退出 1；旧模式行为不变
- `README.md`：新增 “JSON Lines (--jsonl) Mode” 章节，明确表达式输入方式、输入来源、流式输出、空白行、字节长度限制、stop/skip、退出码 0/1/2/3
- `jp_test.go`：新增 9 个 CLI 回归测试覆盖入口/冲突/语法错误/旧模式不变

**验证结果**
- `gofmt -l`：无输出；`go vet ./...`：无告警
- `go test ./...`：63 个测试全部通过
- `go test -coverprofile=coverage.out ./...`：**实测覆盖率 37.5%**（`processJSONL` 95.2%、`readRecordLine` 82.1%；`main`/`runMain`/`runJSONL` 由 CLI 子进程 exec 测试覆盖，不计入 profile）

**快照与产物**
- source `003b1760…`（jp.go+README.md）、test `14909d10…`、review `aef98053…`（`dev_sim snapshot`，2026-11-27T21:02:16Z）
- 已更新 `implementation.json`、`gate.json`、`source.json`、`changes.diff`、`changes.jsonl`、`input.json`、`scope.json`（source 增加 README.md）及 `logs/0006-implement.md`；四项实现门禁全部通过，进度为“已实现，待 CI 验证”，`invalidated_nodes=[ci_test]`

按本轮要求未执行 CI 编译/部署/功能测试与 AB/CD。