# 门禁自检明细

- requirements_complete：passed —— REQ-1~REQ-7 保留，REQ-3 更新为用户可见说明（明确无符号(0..255)字典序、0/-1/+1、非版本位或时间排序 + 兼容例子）；seq 7 需求无遗漏，约束落入 CONST-9。
- acceptance_traceable：passed —— AC-1..19 逐条映射 REQ-1..7，均有明确可验证判据；REQ-3 由 AC-5（说明内容）/AC-7（diff 范围）/AC-19（兼容例子）覆盖。
- todos_traceable：passed —— TODO-1/2/3 映射需求，含依赖图与完成条件；REQ-3 由 TODO-1（GoDoc + 兼容例子）与 TODO-3（README 按需）承接；无 AB/CD TODO。
- dependencies_valid：passed —— 依赖图为 DAG（TODO-2/3 → TODO-1），无外部依赖，验证命令 `go test -count=1 ./...` 可执行；回归不使用真实外部服务。
- policy_preserved：passed —— 范围与受保护路径明确，不改变表示/生成/解析，验证仅 review + `go test -count=1 ./...`；新增 CONST-9（仅更新说明、不新增功能）为收紧约束，未放宽既有约束。
