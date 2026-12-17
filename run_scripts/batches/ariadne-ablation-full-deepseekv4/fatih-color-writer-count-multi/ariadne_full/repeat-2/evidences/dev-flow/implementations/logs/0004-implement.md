# implement 执行记录（错误传播 / 累计字节 / 错误后停止）

- 时间：2026-12-05T08:10:53Z
- Node：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_action=updated，gate.passed=true）

## 前置核验

- prepare/installation.json：conclusion=succeeded，cli.snapshot_supported=true（dev_sim 0.2.9）。
- 需求计划 gate.passed=true，本轮有效实现 TODO 为 TODO-1/2/4/5（成功字节计数，因 Fprint/Fprintf 主体再次变更需重新验证）与 TODO-7/8/9（错误处理）；TODO-3/6/10 为 ci_test，不在本 Node 标记。

## 基线

- 复用 worktree/scope.json（source/test/review 范围来自 plan.json constraints.scope）。
- 复用 worktree/baseline.json 的 review 基线 ID=97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba（不覆盖旧基线）。

## 实现变更

- color.go：
  - countingWriter 保留（Write 累加实际写出字节并透传错误）。
  - Fprint/Fprintf 不再通过 SetWriter/UnsetWriter 写入（两者丢弃错误），改为直接对 countingWriter 依序写入：
    1. 前缀：`cw.Write([]byte(c.format()))`（仅 `!c.isNoColorSet()`）；
    2. 正文：`fmt.Fprint(cw, a...)` / `fmt.Fprintf(cw, format, a...)`；
    3. 复位：`cw.Write([]byte(fmt.Sprintf("%s[%dm", escape, Reset)))`（仅 `!c.isNoColorSet()`）。
  - 每个阶段 `err != nil` 立即 `return cw.n, err`（首个错误、含该次局部写入的累计字节）；全部成功 `return cw.n, nil`。
  - 成功路径 n 保持 REQ-1/REQ-4/REQ-5：启用颜色 n=前缀+正文+复位，禁用颜色 n=正文；正文写入顺序、内容与格式化语义不变。
- color_test.go：
  - 新增 failWriter（limit 字节上限 + err，记录 Write 调用次数）。
  - 新增 TestFprintWriteError / TestFprintfWriteError，覆盖前缀/正文/复位三种来源（含局部写入与 0 字节前缀失败），断言 err==errBoom、n==累计字节（==buf.Len()）、Write 调用次数与错误后停止（缓冲区无后续片段）。

## 快照（改动后重算）

- source_snapshot=305f926a6e82f8045ae8e732336e6d49c1f720ac92cad75a2f6d12bb8c73e47f（color.go, color_windows.go, go.mod, go.sum）
- test_snapshot=d284b779f2295763389f75618bcbd90502a39f5f9f3784addd4d51c3607fd9ec（color_test.go）
- review_snapshot=1fb1de9a60615a5c88d1f5fefc7e68a2641ab11038b5e498bf16d2b7d6d4d8ff
- snapshot_generated_at=2026-12-05T08:10:53Z

## 门禁自检

1. todos_implemented：TODO-1/2/4/5/7/8/9 均有真实代码依据；TODO-3/6/10 属 ci_test，未在本阶段标记。
2. diff_valid：git diff HEAD 仅 color.go（+74/-6）与 color_test.go（+400），无冲突/占位/残缺；changes.diff 已重算。
3. scope_valid：仅改 color.go 与 color_test.go，均为允许文件；go.mod/go.sum/color_windows.go/doc.go/README.md 未变；Fprint/Fprintf/SetWriter/UnsetWriter/Set/Unset 公开方法签名未变；格式化正文语义不变。
4. snapshot_recorded：source.json/implementation.json/gate.json/result.json 已更新且引用同一 source_snapshot。

## 结论

succeeded（实现完成，待 ci_test 验证）。本阶段未执行本地 review 与 go test（留给 ci_test）。
