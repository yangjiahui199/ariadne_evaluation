# ci_test 执行与监控日志

## 本地验证（2026-12-06T02:24Z 前后）

- `go test -count=1 ./...` → exit 0（ok github.com/spf13/pflag）
- `go build ./...` → exit 0
- `go test -count=1 -run 'IPNet' .` → exit 0（ok）
- 新增回归测试（ipnet_slice_value_test.go 5 个测试函数）全部通过：
  - TestIPNetSliceValueAsSliceValue：Value 断言为 SliceValue
  - TestIPNetSliceValueAppendNormalizationAndOrder：IPv4/IPv6 + 首尾空白 + 顺序 + 规范化
  - TestIPNetSliceValueReplace：Replace 整体替换 + 空集合清空
  - TestIPNetSliceValueRejectsInvalid：Append/Replace 非法 CIDR 报错且原列表不变
  - TestIPNetSliceValueGetSliceAfterParse：命令行 CSV 赋值兼容 + GetSlice 规范化顺序

## 快照核验（2026-12-06T02:24Z）

- source_snapshot 2f44d0ac… 与实现记录一致（44 entries）
- test_snapshot a27e0469… 与实现记录一致（35 entries）
- review_snapshot 59556389… 与实现记录一致（92 entries）
- review 基线 dabbe415…；差异仅为新增 ipnet_slice_value_test.go + 修改 ipnet_slice.go

## compile 监控（dev_sim）

- request-id: ci-cidrslice-20261206-compile-v1；task id: compile_9337726c1f148091be83b470685e7f7b
- 创建 02:25:54Z，估计结束 02:59:43Z（duration 2029s）
- 02:25:59 queued → 02:31:24 running(checkout) → 02:36:32 dependencies → 02:41:41 dependencies → 02:46:47 compile → 02:51:56 package → 02:57:03 package → 03:00:10 终态 get：succeeded
- artifact: sim://artifacts/compile_9337726c1f148091be83b470685e7f7b

## deploy 监控（dev_sim）

- request-id: ci-cidrslice-20261206-deploy-v1；task id: deploy_a08a900b68c6910b95c15550366477c1
- 创建 03:00:43Z，估计结束 03:23:55Z（duration 1392s）
- 03:00:47 queued → 03:06:11 validate → 03:11:17 provision → 03:16:25 rollout → 03:21:31 healthcheck → 03:24:34 终态 get：succeeded，healthy=true
- deployment: sim://deployments/deploy_a08a900b68c6910b95c15550366477c1

## functional_test 监控（dev_sim）

- request-id: ci-cidrslice-20261206-test-v1；task id: test_a870957a503b6e6aa22721119b688623
- 创建 03:25:06Z，估计结束 04:06:42Z（duration 2496s）
- 03:25:10 queued → 03:30:33 prepare → 03:35:39 prepare → 03:40:51 execute → 03:45:58 execute → 03:51:04 assertions → 03:56:12 assertions → 04:01:20 report → 04:06:24 report(99.46%) → 04:06:52 终态 get：succeeded，verdict=passed
- report: sim://reports/test_a870957a503b6e6aa22721119b688623

## 结论

rule_review / unit_test / compile / deploy / functional_test 五项全部 passed；候选工件、部署与功能套件参数绑定核验通过。
