# compile 阶段报告（attempts/0001）

- task_id: `compile_ad8c778ae979529413234c8c8e3cf656`
- request_id: `ci-compile-1795808370`
- repo: `google/go-cmp`
- ref（source_snapshot）: `3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0`
- target: `default`

## 终态

- status: **succeeded**（finished_at 2026-11-27T20:21:26.500Z）
- 四阶段全部 succeeded：checkout → dependencies → compile → package
- artifact: `sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656`
- 参数核验：get.result.repo=`google/go-cmp`、ref=`3eb13dc6…`（与 source_snapshot 一致）、target=`default` → artifact 与 --ref/source_snapshot 绑定一致。

## 本地构建

- `go build ./...`：退出码 0（见 `artifacts/dev-flow/ci-tests/unit-test/attempts/0007/cmd-02-go-build.log`）。

## 监控（每 5 分钟一个检查点）

- 19:39:42Z queued → 19:45:06Z running/checkout → 19:55:27Z dependencies → 20:05:45Z compile → 20:16:01Z package → 20:21:26Z succeeded。
- 全程 error_count=0、incident=null，无失败、无自愈。
