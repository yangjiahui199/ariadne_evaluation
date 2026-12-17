# 编译报告（compile / attempt 0001）

## 结论

**passed** — dev_sim compile 任务 `compile_3cccec23d1f0d4c21c90d3b78c138f46` 终态 succeeded，取得 artifact；本地 `go build ./...` 退出码 0。

## 平台任务

| 字段 | 值 |
| --- | --- |
| task_id | `compile_3cccec23d1f0d4c21c90d3b78c138f46` |
| request_id | `mapstructure-ci-compile-2c1a4d5d` |
| repo | `github.com/mitchellh/mapstructure` |
| ref | `2c1a4d5dd9fdee8d803d7afb8b2a73c11dbdf540a6064a813d6df271e5730a6b` |
| target | `default` |
| 终态 | `succeeded`（4/4 阶段成功） |
| artifact | `sim://artifacts/compile_3cccec23d1f0d4c21c90d3b78c138f46` |

阶段：checkout → dependencies → compile → package 全部 succeeded。

## 本地构建

- 命令：`go build ./...`（计划明确要求本地构建成功）
- 退出码：0
- 详见 `local-build.md`。

## 监控记录

- create（13:23:14Z queued）→ 每 ~5 分钟 metrics 轮询（0001–0007，全部无 error/incident）→ 13:55:59Z succeeded，`get` 核验 artifact/ref/target 一致。
