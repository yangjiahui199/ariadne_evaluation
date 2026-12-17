# 规则 Review 报告（rule_review / attempts/0002）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`（review 基线快照 `60dd2ef9…`），当前候选（含 `--jsonl` 与 `--on-error=stop|skip`）的完整业务代码/测试变更符合计划允许路径与约束，无规则违规。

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

- `git diff --name-only` 仅返回 `jp.go`（受版本控制文件仅此一个被改动）。
- `jp_test.go` 为本轮新增测试，属 allowed_paths。
- `go.mod`/`go.sum` 与基线哈希一致（`6bca5e10…` / `c9739bf5…`）。
- `test/**`、`scripts/**`、`.github/**`、`.ariadne/**`、`README.md` 均未被改动。
- 未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|f_ca84c374\|record.payload" jp.go jp_test.go` 无匹配。

## 3. 实现规则合规点

- 新增 `--jsonl` 布尔开关；未开启时走 `runLegacy` 旧路径。
- 新增 `--on-error` 字符串开关，`Value: "stop"`（默认 stop）；`validateOnError` 在读取输入前校验，非法取值经 `errOut` 报错返回 1。
- `runJSONL` 始终 `json.Marshal` 紧凑输出（`-c` 隐含），不应用 `-u/--unquoted`。
- 表达式 `jmespath.Compile` 仅在逐行循环前调用一次，循环内复用 `compiled.Search`。
- 空白行 `bytes.TrimSpace` 为空则跳过，但 `lineNum` 每读一行递增（物理行号）。
- `trimLineEnding` 剥离行尾 `\n` 与 `\r`（LF/CRLF/末行无换行兼容）。
- `processJSONLRecord` 四类记录级错误（invalid JSON / multiple JSON values / trailing garbage / 求值错误）均带 `line %d` 报错；`runJSONL` 按 `--on-error` 应用 stop/skip 控制流，流读写错误恒返回 3。
- `runLegacy` 为旧模式等价保留：单文档 decode + `jmespath.Search` + `-c/-u` 输出，退出码语义（parse=2、marshal=3、语法/求值=1）与基线一致。
- 只实现 JSONL 基础能力与 --on-error 错误处理，未新增别名/映射或多记录聚合等其它特性。

## 4. 快照

- baseline_snapshot（review --manifest）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- review_snapshot（当前，--exclude artifacts --exclude coverage.out）：`c8040597b43cbe5429b1911657c784d27274a2c661836cf925bc88dd8ea9a45b`（entry_count=111）
- source_snapshot（jp.go/go.mod/go.sum）：`54b2afc6a63645726cc7545f8e0a0bbf43bee9440016b74ebd1823fb84b0d599`
- 快照生成时间：2026-12-05T12:54:22Z（UTC）

## 5. gofmt

`gofmt -l jp.go jp_test.go` 输出为空，格式合规。
