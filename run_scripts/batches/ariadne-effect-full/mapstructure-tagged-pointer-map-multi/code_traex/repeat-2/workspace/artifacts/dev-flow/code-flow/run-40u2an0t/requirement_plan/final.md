本阶段 `dev_flow/requirement_plan` 已完成并核验通过。

完成内容：
- 读取了现有计划（上一轮依据背景首次创建的 `rp-mapstructure-tagged-pointer-map`），结合本轮完整需求判定为「修改」，在原 `plan.json`/`plan.md` 上更新，未另建计划。
- 细化 `REQ-1`：struct→map 时把**非 nil** 且指向含配置标签结构体的指针字段递归转为嵌套 map，内部标签决定键（无标签回退字段名），不写入原始指针。
- 新增 `REQ-6`/`ACC-6`/`TODO-5`：本地 review 实际变更 + `go test -count=1 ./...` + 保存命令/退出码/结果；明确仅 review + UT，不做模拟编译/部署/功能测试/AB/CD。
- 同步把回归验证 `TODO-4` 细化为 `go test -count=1 ./...`；`invalidated_nodes=["implement"]`，`changes.jsonl` 追加 updated 记录。
- 五项门禁（requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved）全部 passed，写入 `gate.json`。
- 前置 prepare 安装证据完整（cli installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

调度决定：任务明确不做 AB/CD，故 `ab_required=false`、`cd_required=false`。

固定门禁文件已落盘：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

完成。