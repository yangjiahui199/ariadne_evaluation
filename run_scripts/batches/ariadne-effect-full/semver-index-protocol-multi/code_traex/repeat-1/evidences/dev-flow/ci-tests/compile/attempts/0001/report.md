# compile 报告（attempt 0001）

## 结论：passed

## 参数
- repo: python-semver/python-semver
- ref: c917922a360b9c55056ee33486c52321c2b81e0fda4c5d3d745f8cb036bdfbf4（当前 source_snapshot）
- target: default

## 任务身份
- request-id: ci-0007-compile-c917922a
- task-id: compile_eca5166b1281bc4c9ed1fe1baf074476

## 终态
- status: succeeded（4 阶段 checkout/dependencies/compile/package 全部 succeeded）
- result.artifact: sim://artifacts/compile_eca5166b1281bc4c9ed1fe1baf074476
- repo/ref/target 与提交一致，ref 绑定当前 source_snapshot。

## 监控
- 提交后立即 metrics（queued），随后每 5 分钟查询原 ID（metrics-0002..0007），终态 succeeded 后用 get 核验参数与 artifact。

## 原始证据
- create.json、metrics-0001..0007.json、get.json
