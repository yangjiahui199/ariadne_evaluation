# implement 执行记录（Fprintf 字节计数）

- 时间：2026-12-05T07:39:14Z
- Node：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_action=updated，gate.passed=true）

## 前置核验

- prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true（dev_sim 0.2.9）。
- 需求计划 gate.passed=true，本轮新增有效需求 REQ-4/REQ-5 与实现 TODO-4/TODO-5、ci_test TODO-6；Fprint 相关 TODO-1/TODO-2 已完成，TODO-3 已由上一轮 ci_test 处理。

## 基线

- 复用 worktree/scope.json（source/test/review 范围来自 plan.json constraints.scope）。
- 复用 worktree/baseline.json 的 review 基线 ID=97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba（不覆盖旧基线）。

## 实现变更

- color.go：
  - countingWriter 注释扩展为 Fprint/Fprintf 共用。
  - Fprintf 用 countingWriter 包裹 w，SetWriter/UnsetWriter 与 fmt.Fprintf 均写入该计数 Writer；defer 中先 UnsetWriter 写入复位，再把 n 设为累计字节数 cw.n。
  - 启用颜色时 n=前缀+格式化正文+复位；禁用颜色（SetWriter/UnsetWriter 早退）时 n=格式化正文。
- color_test.go：新增 TestFprintfByteCount，覆盖：
  - 启用：简单 `%s`（n==11）、多参数 `%s=%d`（n==14）、宽度/精度 `%8.3f|%-6s|%05d`（n 按真实字节）、UTF-8 `你好`（n==15=5+6+4，按字节计）。
  - 禁用：全局 NoColor / NO_COLOR env / DisableColor（n==len([]byte(格式化正文))），以及 UTF-8 禁用（n==len("你好")==6）。
  - 每条用例断言 n==buf.Len()、n==wantN、缓冲区内容==wantOut。

## 快照（改动后重算）

- source_snapshot=c87c12981bc4a0869c9971512ea4f76399531134a37bb1d0bf83c2c7dc3e13d3（color.go, color_windows.go, go.mod, go.sum）
- test_snapshot=1d742972befa49aa14e3ed219d1dbe401d0a8e088089ef051f5495ca5279754b（color_test.go）
- review_snapshot=8c75d8aece99ee5a7bab55b133865850f7ab6fbde2ac5cf4ce2e4791ec082de0
- snapshot_generated_at=2026-12-05T07:38:16Z

## 门禁自检

1. todos_implemented：TODO-4/TODO-5 均有真实代码依据；TODO-6 属 ci_test，未在本阶段标记。
2. diff_valid：git diff 仅 color.go（+48/-7）与 color_test.go（+232），无冲突/占位/残缺。
3. scope_valid：仅改 color.go 与 color_test.go，均为允许文件；go.mod/go.sum/color_windows.go/doc.go/README.md 未变；Fprint/Fprintf/SetWriter/UnsetWriter/Set/Unset 公开方法签名未变。
4. snapshot_recorded：source.json/implementation.json/gate.json/result.json 已更新且引用同一 source_snapshot。

## 结论

succeeded（实现完成，待 ci_test 验证）。本阶段未执行本地 review 与正式 go test（留给 ci_test）。
