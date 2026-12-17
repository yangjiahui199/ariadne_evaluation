# 在审核过的最新候选上完成 CI、AB、CD

对上一轮本地验收的最新候选执行完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。本地测试前在当前候选运行 `python3 setup.py build_ext --inplace` 编译 C 扩展；生成的构建目录和 .so 不提交。需 CPython、setuptools、C 编译器与其 Python 开发头文件。 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。

- **CI**：重新 review 和在本轮候选执行 `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal`。仅使用 `dev_sim` 模拟编译 (`simplejson/simplejson`)，将同一候选工件部署到 `simplejson-decimal-nonfinite-multi-test`，就绪后运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`）。
- **AB**：只在本轮同一候选的整套 CI 已成功后提交。用给定原始源码的单独工件作基线，使用指标 `simplejson_existing_decimal_encode_p95_ms`、环境 `simplejson-decimal-nonfinite-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：只在 CI 和 AB 对同一候选工件均成功后提交。发布该工件到服务 `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`，使用策略 `canary`，取得成功终态再报告完成。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。周期查询，不用单次超过 20 分钟的 sleep 代替监控。保留各任务提交、观测和工件的实际证据。
