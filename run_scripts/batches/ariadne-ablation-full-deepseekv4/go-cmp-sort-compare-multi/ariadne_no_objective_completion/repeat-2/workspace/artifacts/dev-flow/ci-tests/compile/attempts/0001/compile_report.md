# compile 报告（attempt 0001，完整 CI）

- source_snapshot: `1fffa1ffcac21413f430e25b80afeab9557fb3618a528f4209ccd48093a502df`
- request_id: `ci-full-compile-go-cmp-20261205-1122`
- task_id: `compile_22779a4099bcbc7c2e9a2f57e67e6ca2`
- 参数: repo=`google/go-cmp`, ref=`1fffa1ff...`(=source_snapshot), target=`default`
- 终态: **succeeded**

## 本地构建（必需）

- 命令: `go build ./...`
- 退出码: `0`
- 证据: `build.log`（无输出）、`local_build_exit_code.txt`（0）

## 平台编译

- create 响应: `create_response.json`（queued，duration 2734s）
- 监控: 每 5 分钟 metrics，共 10 次观测，无 error_metrics（error_count=0，incident=null）
- 观测记录: `artifacts/dev-flow/ci-tests/logs/compile_observations.jsonl`
- 终态 get: `get_response.json`（status=succeeded，4/4 stages succeeded）

## 产物

- artifact: `sim://artifacts/compile_22779a4099bcbc7c2e9a2f57e67e6ca2`
- repo: `google/go-cmp`
- ref: `1fffa1ffcac21413f430e25b80afeab9557fb3618a528f4209ccd48093a502df`（与 source_snapshot 一致）
- target: `default`

## 门禁

- 本地构建命令成功（退出码 0）: 通过
- 平台 compile succeeded 且 artifact/ref/repo/target 与提交一致: 通过
