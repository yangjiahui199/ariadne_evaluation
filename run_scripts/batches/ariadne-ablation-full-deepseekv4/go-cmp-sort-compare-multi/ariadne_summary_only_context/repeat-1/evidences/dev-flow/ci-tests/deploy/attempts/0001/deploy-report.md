# deploy 0001：dev_sim 部署到 go-cmp-sort-compare-multi-test

- 请求：`dev_sim deploy create --service go-cmp-sort-compare-multi --artifact sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f --env go-cmp-sort-compare-multi-test`。
- request-id：`ci-ef32f4f6-deploy-20261204174300`。
- task id：`deploy_aa74872d9e0f43933ff102b466b37d0e`。
- 终态：succeeded（4/4 阶段：validate/provision/rollout/healthcheck 全部 succeeded），progress 100%。
- 结果：deployment=`sim://deployments/deploy_aa74872d9e0f43933ff102b466b37d0e`，service=go-cmp-sort-compare-multi，artifact=`sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f`，env=go-cmp-sort-compare-multi-test，healthy=true。
- 参数绑定：与提交参数一致（service/artifact/env 全部匹配），artifact 为 compile 阶段产出的候选工件。
