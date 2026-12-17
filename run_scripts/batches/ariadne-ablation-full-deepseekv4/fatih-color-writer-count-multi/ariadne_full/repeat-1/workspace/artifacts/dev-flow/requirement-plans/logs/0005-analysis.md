# requirement_plan 分析记录 0005（本轮有效需求更新为「仅补充用户可见说明」）

时间：2026-12-05T09:30:00Z（UTC）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功（沿用 0001 结论，未重新现场检查）。
- 既有 `plan.json` 已含 Fprint/Fprintf 字节计数（REQ-1/REQ-4）、首个写入错误传播（REQ-5）与
  自动化回归覆盖（REQ-6）需求；`implementations/implementation.json` 显示 REQ-1~REQ-6 对应
  实现 TODO（TODO-1~TODO-9）均已 implemented，`ci-tests/ci.json` 显示 unit_test 退出码 0、
  statement coverage 90.8%（该轮行为+回归已通过本地 review 与 UT）。

## 本轮 task 与既有计划的关系

本轮 task（「更新用户可见的说明」）要求：在 `color.go` 的公开 GoDoc 或 `README.md` 补充
`Color.Fprint / Color.Fprintf` 的新行为、边界和兼容例子；只更新相关说明，不新增其他功能。
结合前几轮已实现并验证的字节计数与错误传播行为，本轮有效需求更新为**仅补充用户可见说明**，
属于需求调整（新增文档需求 + 收敛改动范围），在原计划上 `updated`，不另起一份，保留稳定 ID
与未受影响内容。

## 本轮有效需求（REQ-7，追加到原 plan.json）

仅在 `color.go` 公开 GoDoc（`Fprint`/`Fprintf` 方法注释）或 `README.md` 中补充说明，覆盖：

1. **字节计数**：启用颜色时成功 `n` 等于底层 `io.Writer` 实际收到的字节数（含 ANSI 彩色前缀
   与复位序列字节）；禁用颜色（`NO_COLOR` 非空 / 全局 `NoColor` / `DisableColor()`）时 `n`
   仅计正文字节、不含任何 ANSI 前缀或复位。
2. **局部写失败契约**：两种方法均传播前缀/正文/复位三个片段中第一个写入错误，成功 `n` 包含
   出错那次局部 `Write` 的字节，出错后不再写后续片段。
3. **边界/兼容示例**：补充说明上述字节计数与局部写失败行为的示例。

说明必须与 REQ-1/REQ-4/REQ-5 已实现的语义一致，不得新增其他功能。

## 现状核对（仅分析，不实现）

- `color.go` 的 `Fprint`（第 278~290 行）与 `Fprintf`（第 319~332 行）公开 GoDoc 已以文字描述
  字节计数与首个错误传播语义，但尚未包含边界/兼容示例；`doc.go` 包级文档与 `README.md` 尚未
  描述该字节计数与错误传播语义。本轮文档改动据此补充说明与示例。
- `color.go` 功能代码（countingWriter、Fprint/Fprintf 顺序片段写入）与 `color_test.go` 回归
  已实现并验证，本轮不改动。

## 计划修改点（追加到原 plan.json）

- 新增 `REQ-7`（仅补充用户可见说明：字节计数、局部写失败契约、边界/兼容示例）。
- 新增 `AC-20`（字节计数说明）、`AC-21`（局部写失败契约说明）、`AC-22`（边界/兼容示例）、
  `AC-23`（文档改动范围：仅说明、不新增其他功能）、`AC-24`（文档变更 review+UT 验证）。
- 新增 `TODO-10`（implement：补充文档说明与示例）、`TODO-11`（ci_test：文档变更 review+UT）。
- `REQ-2` 描述收敛为本轮仅更新相关说明、不改功能代码/测试/依赖/低阶公开方法签名；
  `REQ-2` source 增加「更新用户可见的说明」。
- 约束：`allowed_change_files` 由 `{color.go, color_test.go, doc.go, README.md}` 收敛为
  `{color.go, README.md}`；新增 `doc_only_change=true`。
- 既有 `REQ-1/REQ-4/REQ-5/REQ-6`、`AC-1~AC-19`、`TODO-1~TODO-9`、`TODO-3` 保留不变
  （已实现并验证）；验证命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
  与 review+UT 边界不变。

## 门禁自检

1. requirements_complete：REQ-1~REQ-7 完整，最新 task（REQ-7 文档需求与 docs-only 范围）已应用。
2. acceptance_traceable：AC-1~AC-24 均映射到 requirement；REQ-1~REQ-7 均有 acceptance 覆盖。
3. todos_traceable：TODO-1~TODO-11 均映射 requirement/acceptance；depends_on 无悬空、无环
   （TODO-10 无前置、TODO-11→TODO-10）。
4. dependencies_valid：既有实现/测试 TODO 已实现（implementation.json 佐证）；新增
   TODO-10（文档实现）→ TODO-11（文档 ci_test）；实现先于 ci_test；依赖 unchanged。
5. policy_preserved：改动范围收敛为仅 color.go 公开 GoDoc / README.md；go.mod/go.sum 禁止修改；
   低阶公开方法签名与行为不变；依赖与不相关行为不变；仅 review+UT，禁止编译/部署/功能/AB/CD；
   无 AB/CD TODO。

## 失效声明

- 文档需求新增与改动范围收敛使旧实现与 CI 证据不再完整覆盖本轮有效需求：
  `invalidated_nodes = [dev_flow_ablation/implement, dev_flow_ablation/ci_test]`。
- AB/CD 未要求，不生成其 TODO，也不失效 ab_validate/cd_release。

## 结论

原计划上 updated，plan_action=updated；追加 changes.jsonl 记录；五项门禁全部 passed；
原子发布 result.json。
