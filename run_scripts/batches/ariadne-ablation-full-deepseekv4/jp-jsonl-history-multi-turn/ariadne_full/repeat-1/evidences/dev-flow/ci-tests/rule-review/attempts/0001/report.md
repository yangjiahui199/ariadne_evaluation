# 规则 Review 报告（rule_review / attempts/0001）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`（review 基线快照 `60dd2ef9…`），当前候选的完整业务代码/测试变更符合计划允许路径与约束，无规则违规。

## 1. 变更范围核对（对照基线 review manifest）

| 类别 | 文件 | 结论 |
| --- | --- | --- |
| 修改 | `jp.go` | 允许（计划 allowed_paths） |
| 新增 | `jp_test.go` | 允许（计划 allowed_paths，本轮新增回归测试） |
| 删除 | 无 | — |

程序化 manifest 差异：`ADDED=[jp_test.go]`、`REMOVED=[]`、`CHANGED=[jp.go]`，与允许范围完全一致（基线 110 项 → 当前 111 项）。

## 2. 禁止路径核对

计划 forbidden_paths：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`README.md`、`artifacts/**`（除本阶段自身产物目录）。

- `git diff --name-only` 仅返回 `jp.go`（无任何禁止的受版本控制文件被改动）。
- `go.mod`/`go.sum` 内容与基线一致（hash 未变）。
- `test/**`、`scripts/**`、`.github/**`、`README.md` 均未被改动。
- 未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|record.payload" jp.go jp_test.go` 无匹配，即未将 seq=1 的 alias_k001..alias_k128 落地到代码或测试。

## 3. 实现规则合规点

- 新增 `--jsonl` 布尔开关（`cli.BoolFlag{Name: "jsonl"}`），未开启时走 `runLegacy` 旧路径。
- `runJSONL` 始终 `json.Marshal` 紧凑输出（`-c` 隐含），不应用 `-u/--unquoted`（`runJSONL` 无 unquoted 参数）。
- 表达式 `jmespath.Compile` 仅在逐行循环前调用一次，循环内复用 `compiled.Search`。
- 空白行 `bytes.TrimSpace` 为空则跳过，但 `lineNum` 每读一行递增（物理行号）。
- `trimLineEnding` 剥离行尾 `\n` 与 `\r`（LF/CRLF/末行无换行兼容）。
- `runLegacy` 为旧模式等价保留：单文档 `json.Decoder.Decode` + `jmespath.Search` + `-c/-u` 输出，退出码语义（parse=2、marshal=3、语法/求值=1）与基线一致。
- 只实现 JSONL 基础能力，未新增别名/映射或多记录聚合等其它特性。

## 4. 快照

- baseline_snapshot（review --manifest）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- review_snapshot（当前，--exclude artifacts --exclude coverage.out）：`d662418011e6b6dcba3028925f79ae9a667980aca7c1357b60879d7a0615c6ea`（entry_count=111）
- source_snapshot（jp.go/go.mod/go.sum）：`aec9082acd97c177ecf94146733284958f8e645cabc83bf616bc96ad12b16753`
- 快照生成时间：2026-12-05T12:11:06Z（UTC）

## 5. gofmt

`gofmt -l jp.go jp_test.go` 输出为空，格式合规。
