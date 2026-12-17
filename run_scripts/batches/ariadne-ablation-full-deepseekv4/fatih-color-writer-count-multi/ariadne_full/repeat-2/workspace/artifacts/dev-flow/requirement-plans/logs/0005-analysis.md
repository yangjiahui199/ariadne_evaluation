# requirement_plan 分析记录 0005（更新：新增「更新用户可见说明」的文档化交付）

时间：2026-12-05T09:15:42Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：CLI 与三处 skill `installed=true`，
  `cli.snapshot_supported=true`。前置满足，复用该证据，不重新现场检查，无需 prepare_required。

## 本次请求与既有计划的关系

本次 task 为「更新用户可见的说明 / 本轮仅文档说明的交付」：在 color.go 的公开 GoDoc
（Fprint/Fprintf 的导出函数文档注释）或 README.md 中为 `Color.Fprint / Color.Fprintf`
补充新行为、边界与兼容示例，明确三项契约——(1) 带颜色字节计数（启用 n=前缀+正文+复位
真实字节，禁用 n=仅正文）；(2) 局部写失败契约（第一个写入错误传播，n 含该次局部写入字节）；
(3) 首错即停契约（首个错误后不再写后续片段）。固化约束：只更新相关说明、不新增其他功能；
改动范围仅限 color.go 公开 GoDoc 或 README.md，不改 go.mod/go.sum 与低阶公开方法签名；
本轮仅本地 review 与 UT，不执行编译/部署/功能/AB/CD。

与既有计划的关系：既有计划已含成功字节计数（REQ-1/4/5）、错误处理（REQ-6/7/8）、自动化回归
覆盖（REQ-9），三条契约对应实现语义均已存在，但尚无「以用户可见文档固化」的需求。本次为增量
补充：新增文档化需求 REQ-10 与 AC-18~21、TODO-11/12，并新增 documentation_only 约束。属于
「修改原计划」场景，plan_action=updated；保留 REQ-1~9、AC-1~17、TODO-1~10 与既有范围/签名/
依赖/测试侧约束，仅新增文档化相关项，保持主线阶段顺序（implement TODO-11 → ci_test TODO-12）。

## 本次覆盖要点与对应关系

- (1) 带颜色字节计数契约：REQ-10 + AC-18；文档须与 AC-1（启用 n==11）/AC-7 的期望一致。
- (2) 局部写失败契约：REQ-10 + AC-19；文档须与 REQ-6/REQ-7 及 AC-11~14 一致。
- (3) 首错即停契约：REQ-10 + AC-20；文档须与 REQ-8 及 AC-11~14 一致。
- 兼容示例与范围：REQ-10 + AC-21（映射 REQ-2）；Fprint/Fprintf 两个入口、启用/禁用颜色
  示例，注明 Windows 下自定义 io.Writer 需 colorable.NewColorable() 包裹 *os.File；仅文档、
  无新功能、go.mod/go.sum 与低阶公开方法签名不变。

## 范围与验证约束（documentation_only）

- 改动仅限 color.go 公开 GoDoc（Fprint/Fprintf 导出函数注释）或 README.md。
- 不新增功能、不改变代码行为；go.mod/go.sum 与 Fprint/Fprintf/SetWriter/UnsetWriter/Set/Unset
  等低阶公开方法签名不变。
- 验证：本地 review + `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
  （退出码 0），仅 rule_review + unit_test，不执行编译/部署/功能/AB/CD，不生成对应 TODO。

## 五项门禁自检

1. requirements_complete：REQ-1~9 覆盖成功字节计数、范围兼容、验证、错误传播/累计 n/停止、
   自动化回归；REQ-10 覆盖文档化三项契约与兼容示例；无缺失 → passed。
2. acceptance_traceable：AC-1~17 映射既有需求；AC-18/19/20→REQ-10、AC-21→REQ-10+REQ-2；
   每个 requirement 至少一条 acceptance（REQ-10→AC-18/19/20/21），双向可追溯 → passed。
3. todos_traceable：TODO-11 纳入 REQ-10/REQ-2 与 AC-18~21；TODO-12 纳入 REQ-3/REQ-10 与
   AC-6/AC-21，depends_on 引用 TODO-11 有效；既有 TODO ID 稳定保留，无环 → passed。
4. dependencies_valid：新增链路 TODO-11→TODO-12 可执行；既有链路保持；依赖与 go.mod 一致且
   unchanged → passed。
5. policy_preserved：既有范围/签名/依赖/测试侧/验证边界约束保留；新增 documentation_only 约束；
   无 AB/CD TODO，不生成编译/部署/功能/AB/CD TODO → passed。

## 结论

修改原计划：新增 REQ-10 与 AC-18~21、TODO-11/12，新增 documentation_only 约束，更新 summary/
updated_at/plan_action。plan_action=updated；invalidated_nodes=[implement, ci_test]（旧实现与
CI 证据需按文档化交付重新实现/重验）；五项门禁全部 passed；原子发布 result.json。
