# compile 报告（attempts/0001）

## 本地构建（AC-6.3）

- 命令：`python3 -m compileall -q jmespath`
- 退出码：0（无输出，`-q` 静默；语法校验通过）
- 原始输出：`local-build.txt`、`local-build-exit-code.txt`

## dev_sim 模拟编译（AC-6.5）

- 命令：`dev_sim compile create --repo jmespath-python --ref 36d5ac8e6ac64ec0e1d46bbc4ebc24cf72c1c09cab54b4a697dcd10ed828f067 --target jmespath/jmespath.py --request-id ci-compile-20261205T181153Z-0001 --project-root . --json`
- task-id：`compile_0cebb0415505703a2842f6ec696553a0`
- 终态：`succeeded`（4/4 stages：checkout/dependencies/compile/package）
- artifact：`sim://artifacts/compile_0cebb0415505703a2842f6ec696553a0`
- ref（源码引用）与 source_snapshot 一致：`36d5ac8e…`（校验通过）
- 原始响应：`create.json`、`get.json`，观测 `metrics-01.json` … `metrics-08.json`

compile 阶段 **passed**。
