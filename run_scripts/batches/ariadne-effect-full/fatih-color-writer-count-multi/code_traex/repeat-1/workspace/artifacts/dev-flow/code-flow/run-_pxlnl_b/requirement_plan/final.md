完成。

本轮（requirement_plan）已处理第六条用户任务「新增本需求的自动化回归」，并在原计划 `rp-fatih-color-writer-n-count` 上做修改：

- 新增 **REQ-3**（Fprint/Fprintf 自动化回归：两入口、启用/关闭颜色、每阶段写入错误、精确 go test 命令可发现、不跳过旧用例/不放松断言/不用外部服务）
- 新增 **AC-14..AC-18**，新增 **TODO-TEST-3 / TODO-REVIEW-3**，**TODO-CI-1** 覆盖 REQ-1+REQ-2+REQ-3
- `invalidated_nodes = ["implement", "ci_test"]`（需按新增回归验收重验）
- 五项门禁全部通过，`ab_required=false`、`cd_required=false`（未要求 AB/CD）

现状核验：`color_test.go` 已有的 `TestColorWriteCount` / `TestColorWriteErrorPropagation` 已覆盖两入口、启用/禁用、每阶段错误，无 `t.Skip`，仅用内存 writer；实测 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0。

已写入固定门禁文件 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

业务产物同步更新：`plan.json`、`plan.md`、`gate.json`、`input.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`。