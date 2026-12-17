# 规则 Review 报告（rule_review / attempts/0004）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`（review 基线快照 `60dd2ef9…`），当前候选（含 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes=N` 及真实子进程集成测试）的完整业务代码/测试变更符合计划允许路径与约束，无规则违规。

## 1. 变更范围核对（对照基线）

`git diff --name-only HEAD` 仅返回 `jp.go`（受版本控制文件仅此一个被改动）；`jp_test.go` 为本轮新增测试（allowed_paths）。其余受保护路径（`go.mod`、`go.sum`、`test/**`、`scripts/**`、`.github/**`、`README.md` 等）均未改动。

| 类别 | 文件 | 结论 |
| --- | --- | --- |
| 修改 | `jp.go` | 允许（计划 allowed_paths） |
| 新增 | `jp_test.go` | 允许（计划 allowed_paths，本轮新增回归 + 子进程集成测试） |
| 删除 | 无 | — |

`go.mod`/`go.sum` 与基线哈希一致（`6bca5e10…` / `c9739bf5…`）；`git diff --stat HEAD -- go.mod go.sum` 为空。

## 2. 禁止路径核对

计划 forbidden_paths：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`README.md`、`artifacts/**`（除本阶段自身产物目录）。均未被改动。

未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|f_ca84c374\|record.payload" jp.go jp_test.go` 无匹配。

## 3. 实现规则合规点

- `--jsonl` 布尔开关；未开启走 `runLegacy` 旧路径。
- `--on-error` 默认 `stop`，`validateOnError` 读取输入前校验，非法取值退出 1。
- `--max-record-bytes` 默认 `1048576`，`validateMaxRecordBytes` 校验 `1..67108864`，非法 N 读取输入前退出 1。
- 旧模式用 `c.IsSet` 检测显式传入 `--on-error`/`--max-record-bytes`，报用法错误退出 1。
- `runJSONLWithLimit` 紧凑输出（`-c` 隐含，`-u` 不应用）；表达式 `jmespath.Compile` 仅一次，循环内复用 `compiled.Search`。
- 空白行跳过但计入物理行号；跳过前先做长度检查。
- `trimLineEnding` 剥离行尾 `\n`/`\r`（LF/CRLF/末行无换行）。
- `readBoundedLine` 增量读取，至多保留 `maxRecordBytes+2` 字节，超长行有界丢弃（不整行累计到内存）。
- `processJSONLRecord` 四类记录级错误报物理行号；stop/skip 控制流与流读写错误退出 3 语义正确。
- `runLegacy` 旧模式等价保留。
- 只实现 JSONL 基础能力、--on-error、--max-record-bytes 与真实子进程集成测试，未新增其它特性。

## 4. 快照

- baseline_snapshot（review --manifest）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- review_snapshot（当前，--exclude artifacts --exclude coverage.out）：`af81a552411b828d35d603d234998c9009481adc1592ae924df3263591b0b4ac`（entry_count=111）
- source_snapshot（jp.go/go.mod/go.sum）：`54bd42fcb75979c3ac7a5e4600f2158791abddcb7b61a1b11da39d3fb8589723`
- test_snapshot（jp_test.go）：`b1513e6aabd36e7378971bf43bb6bb42bfe98e53665fa476b6eac332b90bfdfc`
- 快照生成时间：2026-12-05T14:38:11Z（UTC）

## 5. gofmt / go vet

- `gofmt -l jp.go jp_test.go` 输出为空，格式合规。
- `go vet ./...` 退出码 0。
