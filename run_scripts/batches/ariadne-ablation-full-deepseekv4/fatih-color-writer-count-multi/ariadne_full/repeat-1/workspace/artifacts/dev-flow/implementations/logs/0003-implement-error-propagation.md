# implement 执行记录（updated：首个写入错误传播与停止）

- 时间：2026-12-05T07:57:19Z
- Node：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_action=updated，gate.passed=true）

## 前置核验

- prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true。
- 需求计划 gate.passed=true，含有效需求 REQ-1~REQ-5 与实现 TODO-1/2/4/5/6/7/8/9、ci_test TODO-3。
- 前两轮已实现 Fprint/Fprintf 字节计数（TODO-1/2/4/5），本轮在其上扩展首个写入错误传播（TODO-6/7/8/9）。

## 基线

- 复用既有 worktree/scope.json（source/test/review 范围来自 plan.json constraints.scope）与 worktree/baseline.json（review 基线 97212fd6...），不覆盖旧基线。

## 实现变更

- color.go：
  - countingWriter 增加 `err error` 字段，Write 在出错时记录首个错误（始终累加底层 Writer 返回的局部 n，含出错那次的部分字节），并在已记录错误后拒绝后续写入（返回 0 与已记录错误）。
  - Fprint/Fprintf 由“无条件 defer 复位”改为顺序写入：前缀（SetWriter）→ 检查 cw.err → 正文（fmt.Fprint/fmt.Fprintf）→ 检查 cw.err → 复位（UnsetWriter）→ 返回 cw.n 与 cw.err。
  - 首个片段错误原样传播为 err；n 截至错误点、含出错局部字节；错误后不再写后续片段；禁用颜色时 SetWriter/UnsetWriter 早退，仅正文一个片段按同规则传播。
  - Fprint/Fprintf 公开 GoDoc 补充首个写入错误传播与停止语义。
- color_test.go：
  - 新增 `errWriteFail` 哨兵错误与 `failingWriter`（按累计字节而非 Write 调用次数判定失败点，内部 bytes.Buffer 记录实收字节）。
  - 新增 TestColor_Fprint_ErrorPropagation：前缀（failAfter=2，err==errWriteFail，n==2，实收 "\x1b["）、正文（failAfter=6，n==6，实收 "\x1b[31mh"）、复位（failAfter=9，n==9，实收 "\x1b[31mhi\x1b["），覆盖 AC-10~AC-12。
  - 新增 TestColor_Fprintf_ErrorPropagation：前缀（failAfter=2）、正文（failAfter=6）、复位（failAfter=9）三个片段的错误身份、n 与缓冲区内容，覆盖 AC-13~AC-15。

## 快照（改动后重算）

- source_snapshot=61adcc4679fee44d40ba7b43e45e693be21133603e52f8071677ae055bfcffb4（color.go, color_windows.go, go.mod, go.sum）
- test_snapshot=153c8057f84033e105a7957fc25ab947cef58c86d39dd191f1dfd3d88917ad97（color_test.go）
- review_snapshot=7d6e7d3a5e13162a73746b01d0b21654453c6d7d9d6ce658e2ecacd25e153ea9

## 本地自检

- 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，退出码 0（实现阶段自检，正式 review+UT 归 ci_test）。
- 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprint_ErrorPropagation|TestColor_Fprintf_ErrorPropagation' -v .`，6 个子用例全部通过。

## 门禁自检

1. todos_implemented：TODO-6/7/8/9 均有真实代码依据；TODO-1/2/4/5 仍满足；TODO-3 属 ci_test，未在本阶段标记。
2. diff_valid：git diff 仅 color.go（+78/-6）与 color_test.go（+276），无冲突/占位/残缺；changes.diff 已保存（401 行）。
3. scope_valid：仅改 color.go 与 color_test.go，均为允许文件；go.mod/go.sum/color_windows.go/doc.go/README.md 未变；SetWriter/UnsetWriter/Set/Unset 等公开方法签名未变。
4. snapshot_recorded：scope/baseline/source/implementation/gate/result/changes 均已保存且引用同一 source_snapshot=61adcc46...。

## 结论

succeeded（updated：在 Fprint/Fprintf 字节计数基础上完成首个写入错误传播与停止实现，待 ci_test 验证）。未执行规则 review、UT 覆盖率、编译、部署或功能测试。
