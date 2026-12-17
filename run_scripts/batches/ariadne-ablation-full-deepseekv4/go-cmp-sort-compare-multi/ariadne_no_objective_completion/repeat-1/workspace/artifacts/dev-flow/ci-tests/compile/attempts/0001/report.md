# Compile Report — attempt 0001（dev_sim 模拟编译）

- status: passed
- repo: google/go-cmp
- ref: 03cddac270520fbec2fb6dd82fa1c9cf0e0adebb45ed136aeddfa5cdb0a36463（当前 source_snapshot）
- target: default
- request-id: ci-test-compile-20261205T104842Z
- task_id: compile_a3ba99acc39f368dd58075e853d3c992
- created_at: 2026-12-05T10:48:42.146Z
- finished_at: 2026-12-05T11:31:02.146Z（duration_seconds=2540）

## 本地构建（local_build_required=true）

| 命令 | 退出码 |
| --- | --- |
| `go build ./...` | 0 |

本地 `go build ./...` 已在 unit-test 阶段执行并成功（原始输出见 unit-test/attempts/0007/go_build_output.txt）。

## dev_sim compile 提交与观测

- create（退出码 0，reused=false）：返回 id=compile_a3ba99acc39f368dd58075e853d3c992，status=queued。
- 立即 metrics（metrics_0001）：status=queued，无错误、无 incident。
- 每 5 分钟 metrics（metrics_0002..0009）：queued → running，阶段 checkout → dependencies → compile → package 依次推进，error_count 恒为 0、incident 恒为 null。
- 终态 get：**status=succeeded**，progress_percent=100，四个阶段全部 succeeded。

## 工件

`get.result.artifact = sim://artifacts/compile_a3ba99acc39f368dd58075e853d3c992`（repo=google/go-cmp，ref=03cddac...，target=default），与提交参数一致，用于后续部署。

## 结论

dev_sim 模拟编译（google/go-cmp）对当前 source_snapshot 取得 succeeded 终态并返回有效 artifact。compile: **passed**。
