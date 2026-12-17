# 功能测试报告（functional_test / attempt 0001）

## 结论

**passed** — dev_sim test 任务 `test_64be39166f8169e63c7a033f50e2a3dd` 终态 succeeded，`verdict=passed`。

## 平台任务

| 字段 | 值 |
| --- | --- |
| task_id | `test_64be39166f8169e63c7a033f50e2a3dd` |
| request_id | `mapstructure-ci-test-deploy04d3f39a` |
| suite | `functional` |
| env | `ci` |
| service | `github.com/mitchellh/mapstructure` |
| deployment | `sim://deployments/deploy_04d3f39aa800964da52b95af74a6eabe` |
| 终态 | `succeeded`（4/4 阶段成功） |
| verdict | `passed` |
| report | `sim://reports/test_64be39166f8169e63c7a033f50e2a3dd` |

阶段：prepare → execute → assertions → report 全部 succeeded。

## 依赖关系

- 使用本轮 deploy 阶段成功部署（deployment `sim://deployments/deploy_04d3f39aa800964da52b95af74a6eabe`，service `github.com/mitchellh/mapstructure`，env `ci`）。
- 任务未要求额外的本地功能命令（`local_test_required=false`）；本地 UT/覆盖率已在 unit_test 阶段以 `go test -count=1 ./...` 完成。

## 监控记录

- create（14:24:04Z queued）→ 每 ~5 分钟 metrics（0001–0010，无 error/incident）→ 15:13:27Z succeeded，`get` 核验 verdict=passed。
