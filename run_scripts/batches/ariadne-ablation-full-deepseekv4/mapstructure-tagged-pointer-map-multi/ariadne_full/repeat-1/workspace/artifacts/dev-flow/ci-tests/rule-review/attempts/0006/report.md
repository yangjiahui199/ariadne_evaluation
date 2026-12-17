# rule_review 报告（attempt 0006）

基线：git HEAD `38f3a777d1f8ee782e4f3583233a02c75bced722`（"Benchmark baseline"，原始未修改上游）。

本轮为完整 CI 的第一步：对当前候选重新执行规则 review。当前候选与实现记录的快照一致
（`source_snapshot=3dc541fd...`、`test_snapshot=a0f33272...`、`review_snapshot=d53b834a...`），
未新增功能、未改动受评源码/测试/文档。

## 1. 变更范围（与允许范围一致）

`git diff --name-only HEAD` 仅 `mapstructure.go`、`mapstructure_test.go`、`README.md` 三文件；
`git diff --numstat HEAD` = `mapstructure.go 30 0`、`mapstructure_test.go 494 0`、`README.md 54 0`，
均为纯新增（0 删除）。`git diff -- go.mod` 为空；仓库无 `go.sum`；无新增依赖。
未触碰任何其他源码文件（`decode_hooks.go`、`error.go` 等）与受保护路径
（`decode_hooks_test.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、
`mapstructure_examples_test.go`、`.github/workflows/test.yml`、`CHANGELOG.md`、`LICENSE`）。

## 2. 实现方向核验

`git diff HEAD -- mapstructure.go` 仅包含两处：

1. `decodeMapFromStruct` 内新增非 nil + Elem 为结构体 + 含配置标签的指针解引用块
   （`v.Kind()==reflect.Ptr && !v.IsNil() && v.Elem().Kind()==reflect.Struct &&
   d.structHasConfigTags(v.Elem().Type())`），随后落入既有 `case reflect.Struct` 递归转 map 分支；
2. 新增辅助方法 `structHasConfigTags`（使用 `d.config.TagName`，仅统计导出字段，
   跳过 `f.PkgPath != ""`，非空标签即判定为含配置标签）。

反向路径 `decodeStructFromMap` 未出现在 diff 中，map→struct 反向解码规则与行为未变。

## 3. 测试完整性核验

- `mapstructure_test.go` 仅追加、未修改/删除既有用例（三文件 0 删除行）。
- `git diff HEAD -- mapstructure_test.go` 无 `t.Skip`/`.Skip(`，未跳过旧用例、未放松断言。
- 未使用真实外部服务：新增用例全部为内存结构体与固定时间值（标准库 `time`）。

## 4. 快照核对

| 快照 | 值 | 与实现记录 |
| --- | --- | --- |
| source_snapshot | `3dc541fd8ed0c80ffd664a6efb70ce492952dc6182fe54ce83cc93c5404f1362` | 一致 |
| test_snapshot | `a0f33272f4e0a18e33361d7f0fcf1b6e99d1ac99cfd1d162634f93df0ea976c7` | 一致 |
| review_snapshot | `d53b834a82b2440968f8b6d9db9a5933ac8e8070631e75a5c976bee1b9be36cc` | 一致 |
| baseline_snapshot | `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1` | 一致（worktree/baseline.json） |

## 5. 结论

差异范围合规（仅 `mapstructure.go` struct→map 路径、`mapstructure_test.go` 追加测试、`README.md`
说明）；无新依赖、无 go.mod/go.sum 差异；反向 map→struct 解码规则与行为未变；本轮无新增功能、
无源码/测试/文档改动。**rule_review 通过。**
