# implement 执行记录（updated：Fprintf 字节计数）

- 时间：2026-12-05T07:23:09Z
- Node：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_action=updated，gate.passed=true）

## 前置核验

- prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true（dev_sim 0.2.9）。
- 需求计划 gate.passed=true，含有效需求 REQ-1/2/3/4 与实现 TODO-1/2/4/5、ci_test TODO-3。
- 上一轮已实现 Fprint 字节计数（TODO-1/TODO-2，source_snapshot=6528ee7b...），本轮在其上扩展 Fprintf（TODO-4/TODO-5）。

## 基线

- 复用既有 worktree/scope.json（source/test/review 范围来自 plan.json constraints.scope）与 worktree/baseline.json（review 基线 97212fd6...），不覆盖旧基线。

## 实现变更

- color.go：
  - countingWriter 注释更新为覆盖 Fprint 与 Fprintf。
  - Fprintf 复用 countingWriter 包裹 w，SetWriter/UnsetWriter 与 fmt.Fprintf 均写入该计数 Writer；defer 中先 UnsetWriter 写入复位，再把 n 设为累计字节数 cw.n。
  - 启用颜色时 n=前缀+格式化正文+复位；禁用颜色（SetWriter/UnsetWriter 早退）时 n=格式化正文；字节计数按 len 而非 rune，格式化输出由 fmt.Fprintf 完整生成、未截断或改变。
  - Fprintf 公开 GoDoc 补充字节计数语义说明。
- color_test.go：新增 TestColor_Fprintf_ByteCount，覆盖 AC-7（%s:%d n==14，内容完整）、AC-8（UTF-8 你好 n==15，按字节非 rune）、AC-9（NO_COLOR/全局 NoColor/DisableColor n==5），并断言缓冲区内容完整保留。

## 快照（改动后重算）

- source_snapshot=64137481ac669140af2be09a5febb5a5e192b2241409cc4866cb31be4c1db998（color.go, color_windows.go, go.mod, go.sum）
- test_snapshot=2c9ec84910cb31aa339ac22003ce8a3fadae8a05de6b345d61658ee65d59e7f3（color_test.go）
- review_snapshot=0d255d1e4013d238021a6d92cd6c3ca1c23744fe5d7097db94caaec0d3b9887c

## 本地自检

- 执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，退出码 0（实现阶段自检，正式 review+UT 归 ci_test）。
- 执行 `go vet ./...`，退出码 0。
- `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprint_ByteCount|TestColor_Fprintf_ByteCount' -v .` 全部子用例通过。

## 门禁自检

1. todos_implemented：TODO-1/TODO-2/TODO-4/TODO-5 均有真实代码依据；TODO-3 属 ci_test，未在本阶段标记。
2. diff_valid：git diff 仅 color.go（+45/-7）与 color_test.go（+172），无冲突/占位/残缺；changes.diff 已保存（256 行）。
3. scope_valid：仅改 color.go 与 color_test.go，均为允许文件；go.mod/go.sum/color_windows.go/doc.go/README.md 未变；公开方法签名未变。
4. snapshot_recorded：scope/baseline/source/implementation/gate/result/changes 均已保存且引用同一 source_snapshot=64137481...。

## 结论

succeeded（updated：在 Fprint 基础上完成 Fprintf 字节计数实现，待 ci_test 验证）。未执行规则 review、UT 覆盖率、编译、部署或功能测试。
