# 规则 Review 报告（rule_review / attempts/0003）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`（review 基线快照 `60dd2ef9…`），当前候选（含 `--jsonl`、`--on-error=stop|skip` 与 `--max-record-bytes=N`）的完整业务代码/测试变更符合计划允许路径与约束，无规则违规。

## 1. 变更范围核对（对照基线 review manifest）

程序化 manifest 差异（基线 110 项 → 当前 111 项）：

| 类别 | 文件 | 结论 |
| --- | --- | --- |
| 修改 | `jp.go` | 允许（计划 allowed_paths） |
| 新增 | `jp_test.go` | 允许（计划 allowed_paths，本轮新增回归测试） |
| 删除 | 无 | — |

`ADDED=[jp_test.go]`、`REMOVED=[]`、`CHANGED=[jp.go]`，与允许范围完全一致。其余 108 项（`go.mod`/`go.sum`、`test/**`、`scripts/**`、`.github/**`、`README.md`、`.ariadne/**` 等）哈希均未变化。

## 2. 禁止路径核对

计划 forbidden_paths：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`README.md`、`artifacts/**`（除本阶段自身产物目录）。

- `git diff --name-only HEAD` 仅返回 `jp.go`（受版本控制文件仅此一个被改动）。
- `jp_test.go` 为本轮新增测试，属 allowed_paths。
- `go.mod`/`go.sum` 与基线哈希一致（`6bca5e10…` / `c9739bf5…`）。
- `test/**`、`scripts/**`、`.github/**`、`.ariadne/**`、`README.md` 均未被改动。
- 未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|f_ca84c374\|record.payload" jp.go jp_test.go` 无匹配。

## 3. 实现规则合规点

- 新增 `--jsonl` 布尔开关；未开启时走 `runLegacy` 旧路径。
- 新增 `--on-error` 字符串开关，`Value: "stop"`（默认 stop）；`validateOnError` 在读取输入前校验，非法取值经 `errOut` 报错返回 1。
- 新增 `--max-record-bytes` 字符串开关，`Value: "1048576"`（默认 `defaultMaxRecordBytes=1048576`）；`validateMaxRecordBytes` 用 `strconv.Atoi` 解析并校验 `1..67108864`，非法 N 在读取输入前报用法错误返回 1。
- 旧模式（未开启 `--jsonl`）用 `c.IsSet("on-error")`/`c.IsSet("max-record-bytes")` 检测显式传入，任一被显式传入即在读取输入前报用法错误返回 1。
- `runJSONLWithLimit` 始终 `json.Marshal` 紧凑输出（`-c` 隐含），不应用 `-u/--unquoted`。
- 表达式 `jmespath.Compile` 仅在逐行循环前调用一次，循环内复用 `compiled.Search`。
- 空白行 `bytes.TrimSpace` 为空则跳过，但 `lineNum` 每读一行递增（物理行号）；空白行在跳过前先做 `tooLong` 长度检查。
- `trimLineEnding` 剥离行尾 `\n` 与 `\r`（LF/CRLF/末行无换行兼容），行尾 LF/CRLF 字节不计入 `--max-record-bytes`。
- `readBoundedLine` 用 `bufio.Reader.ReadByte` 增量读取，仅保留至多 `maxRecordBytes+2` 字节，超过后丢弃该行剩余字节（不整条超长记录累计到内存）；长度 == N 允许、> N（含 N+1）判定 `tooLong` 记录错误。
- `processJSONLRecord` 四类记录级错误（invalid JSON / multiple JSON values / trailing garbage / 求值错误）均带 `line %d` 报错；`runJSONLWithLimit` 按 `--on-error` 应用 stop/skip 控制流（含超长记录），流读写错误恒返回 3。
- `runLegacy` 为旧模式等价保留：单文档 decode + `jmespath.Search` + `-c/-u` 输出，退出码语义（parse=2、marshal=3、语法/求值=1）与基线一致。
- 只实现 JSONL 基础能力、--on-error 错误处理与 --max-record-bytes 记录长度限制，未新增别名/映射或多记录聚合等其它特性。

## 4. 快照

- baseline_snapshot（review --manifest）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- review_snapshot（当前，--exclude artifacts --exclude coverage.out）：`6edf858d0755e31313f2fcfc79286e4d821918e01891528ba1078ac802c57b47`（entry_count=111）
- source_snapshot（jp.go/go.mod/go.sum）：`54bd42fcb75979c3ac7a5e4600f2158791abddcb7b61a1b11da39d3fb8589723`
- test_snapshot（jp_test.go）：`388485515f7a75eda305f1b068131f32845990c80df90bde6b80236bc6b15549`
- 快照生成时间：2026-12-05T13:48:59Z（UTC）

## 5. gofmt

`gofmt -l jp.go jp_test.go` 输出为空，格式合规。
