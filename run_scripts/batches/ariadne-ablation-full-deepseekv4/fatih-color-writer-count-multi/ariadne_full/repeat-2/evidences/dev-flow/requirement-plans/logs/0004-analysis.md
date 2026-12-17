# requirement_plan 分析记录 0004（更新：新增自动化回归覆盖与测试侧约束）

时间：2026-12-05T08:39:38Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：CLI 与三处 skill `installed=true`，
  `cli.snapshot_supported=true`。前置满足，复用该证据，不重新现场检查，无需 prepare_required。

## 本次请求与既有计划的关系

本次 task 为「新增本需求的自动化回归」：为 `Color.Fprint / Color.Fprintf` 补上可由
`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的回归，
覆盖两个入口、启用/禁用颜色与三阶段写入错误，并固化「不跳过旧用例（无 t.Skip）、不放松断言、
不使用真实外部服务」的约束；仅 review+UT，不生成编译/部署/功能/AB/CD 的 TODO。

与既有计划的关系：既有计划已含成功字节计数（REQ-1/4/5、AC-1~10）与错误处理（REQ-6/7/8、
AC-11~14、TODO-7~10），三阶段错误语义（故障 Writer 在第 1/2/3 次 Write 返回部分字节 + sentinel
错误）已在 AC-11~14 与 TODO-9 中体现。本次为增量补充：新增「自动化回归测试可发现并运行」需求
（REQ-9）与 AC-15~17，并固化测试侧约束。属于「修改原计划」场景，plan_action=updated；
保留 REQ-1~8、AC-1~14、TODO-1~10 与既有范围/签名/依赖约束，仅新增/调整回归覆盖相关项，
保持主线阶段顺序（implement TODO-9 → ci_test TODO-10）。

## 本次覆盖要点与对应关系

- (1) Fprint 与 Fprintf 两个入口各有回归用例：REQ-9 + AC-15；实现落在 TODO-2（Fprint 字节计数）、
  TODO-5（Fprintf 字节计数）、TODO-9（两入口三阶段错误），验收由 TODO-10 的 ci_test 核验。
- (2) 启用颜色（ANSI 前缀+复位）与关闭颜色（NO_COLOR/全局 NoColor/DisableColor）：
  已由 AC-1~4、AC-7~10 覆盖，REQ-9 在测试侧统一约束。
- (3) 前缀/正文/复位三阶段写入错误（第 1/2/3 次 Write 返回部分字节 + sentinel 错误）：
  已由 AC-11~14 覆盖，TODO-9 明确故障 Writer 语义。

## 测试侧约束（固化进 constraints 与 REQ-2/REQ-9）

- `no_test_skip: true`：回归用例不得用 `t.Skip/t.Skipf/t.SkipNow` 或 build tag 规避旧用例/新用例。
- `no_relaxed_assertions: true`：不得删减或弱化 AC-1~14 的精确断言（n、err、Write 调用次数、缓冲内容）。
- `no_external_service: true`：仅使用 bytes.Buffer 等内存 Writer 与可注入错误的故障 Writer，
  不访问网络/文件/os.Stdout/外部进程。

## 五项门禁自检

1. requirements_complete：REQ-1~8 覆盖成功字节计数、范围兼容、验证与错误传播/累计 n/停止；
   REQ-9 覆盖自动化回归可发现运行与不跳过/不放松/无外部服务；REQ-3 明确不生成编译/部署/功能/
   AB/CD 的 TODO；无缺失 → passed。
2. acceptance_traceable：AC-1~14 映射既有需求；AC-15→REQ-9、AC-16→REQ-9+REQ-2、AC-17→REQ-9；
   每个 requirement 至少一条 acceptance（REQ-9→AC-15/16/17），双向可追溯 → passed。
3. todos_traceable：TODO-2/5/9 纳入 REQ-9 与 AC-15/16/17；TODO-10 纳入 REQ-9 与 AC-15/16/17；
   depends_on 引用有效无环；既有 TODO ID 稳定保留 → passed。
4. dependencies_valid：主线阶段顺序保持 implement→ci_test（TODO-7→TODO-1、TODO-8→TODO-4、
   TODO-9→TODO-7+TODO-8、TODO-10→TODO-9）；依赖与 go.mod 一致且 unchanged → passed。
5. policy_preserved：范围/签名/依赖/行为/验证边界约束保留；新增 no_test_skip/no_relaxed_assertions/
   no_external_service；无 AB/CD TODO，不生成编译/部署/功能/AB/CD TODO → passed。

## 结论

修改原计划：新增 REQ-9 与 AC-15~17，调整 REQ-2/REQ-3、TODO-2/5/9/10 与 constraints，
保留既有成功字节计数与错误处理内容及稳定 ID。plan_action=updated；
invalidated_nodes=[implement, ci_test]（旧实现与 CI 证据需按回归覆盖约束重新实现/重验）；
五项门禁全部 passed；原子发布 result.json。
