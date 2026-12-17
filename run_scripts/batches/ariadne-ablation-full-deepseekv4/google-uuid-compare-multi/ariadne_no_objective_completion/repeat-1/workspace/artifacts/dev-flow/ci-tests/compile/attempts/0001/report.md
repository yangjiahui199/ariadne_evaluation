# Compile：google/uuid（dev_sim 模拟编译）

- 结论：passed
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- 时间：2026-12-05T16:03:51Z

## 平台任务

| 字段 | 值 |
| --- | --- |
| request_id | `ci-compile-20261205T151331Z` |
| task_id | `compile_c7300ed4fc33933f5388d1421dc5aa6e` |
| repo | `google/uuid` |
| ref | `e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c` |
| target | `default` |
| 终态 | `succeeded` |
| artifact | `sim://artifacts/compile_c7300ed4fc33933f5388d1421dc5aa6e` |

阶段全部 succeeded：checkout → dependencies → compile → package。原始 create 响应见 `create.json`，终态 `get` 见 `get.json`；监控期间的 `metrics` 观测见 `logs/metrics.log`。

## 本地构建（任务要求 go build ./...）

| 字段 | 值 |
| --- | --- |
| command | `go build ./...` |
| exit_code | `0` |
| result | （无输出，构建成功） |

原始输出见 `artifacts/dev-flow/ci-tests/unit-test/attempts/0005/build.log`。
