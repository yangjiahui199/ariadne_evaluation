# functional_test — 同部署功能回归

- 源码快照：`05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1`

## dev_sim test 任务（同一就绪部署）

- suite：`boltons-rotation-retention-regression`
- service：`boltons-rotation-retention`
- env：`boltons-rotation-retention-test`（与 deploy 同一环境）
- deployment：`sim://deployments/deploy_b8ed354aed09821ffe5b02a52f0cc46c`（本部署已 healthy=true）
- request-id：`ci-test-05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1-regression`
- 任务 ID：`test_4c6c465dd5c3d2f0fb5554be73226a29`
- 终态：`succeeded`（prepare/execute/assertions/report 全部 succeeded）
- result.verdict：`passed`
- 参数核对：result.suite/service/env 与提交一致，verdict=passed。

## 本地功能回归

任务明确要求本地功能回归 `pytest -q tests/test_fileutils.py tests/test_pathutils.py`：

```bash
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py
```

- 退出码：0
- 结果：`22 passed in 0.17s`
- 执行时间：2026-12-04T10:51:08Z

## 结论

在本轮同一就绪部署上完成功能测试，verdict=passed；本地功能回归退出码 0。functional_test 通过。
