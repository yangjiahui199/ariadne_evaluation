# requirement_plan 分析与自检记录

生成时间：2026-12-04T12:48:17Z
plan_action：created（首次创建，无已有 requirement-plans 产物）

## 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded；cli.installed=true、cli.snapshot_supported=true；三处 skill installed=true。
- artifacts/dev-flow/prepare/gate.json：passed=true，四项检查全部 passed。
- 结论：安装前置完整成功，无需 prepare_required，可直接创建需求计划。

## 需求分析

- 读取 codec.go：`parseBytes` 的 `case 41, 45:` 分支用 `string(b[:9]) != "urn:uuid:"` 做大小写敏感比较，是本次唯一需要改动的生产代码点（codec.go:77-82）。
- FromString -> u.Parse -> parseBytes；UnmarshalText -> parseBytes。二者共享同一解析实现，改一处即可同时满足 R1。
- 十六进制主体大小写由 `fromHexChar` 统一处理（大小写均接受），本任务不改；`String()`/`MarshalText()` 走 `encodeCanonical`（小写 hextable），本任务不改，满足 R2。
- 错误分支（ErrInvalidURNPrefix/ErrIncorrectLength/ErrInvalidDashes/ErrInvalidFormat/ErrInvalidBraces）保持，满足 R3。
- 既有 fromStringTests 与 invalidFromStringInputs 覆盖 plain/小写 URN/braced/hashlike 及错误输入，新增测试不删除/削弱，满足 R4/R5。
- 三条本地验证命令按任务原文记录；新增测试覆盖正常与边界行为，满足 R6。
- 用户明确要求 AB（R7）与 CD（R8），据此生成 todo-ab-1 与 todo-cd-1，并保留用户来源。

## 门禁自检

- requirements_complete：通过。R1-R8 覆盖任务全部方面，无遗漏。
- acceptance_traceable：通过。AC1-AC8 每条均映射 requirement_ids；每条需求均被至少一条验收覆盖。
- todos_traceable：通过。四个 TODO 均映射 requirement_ids 与 acceptance_ids。
- dependencies_valid：通过。依赖图无环、引用 ID 存在且可执行。
- policy_preserved：通过。constraints 明确允许修改范围与保护路径，no_test_removal=true、no_dependency_or_build_change=true。

## 结论

五项门禁全部 passed，计划产物完整。本阶段不执行实现、CI、AB 或 CD；AB/CD 仅生成 TODO 供后续阶段（用户已明确要求）执行。
