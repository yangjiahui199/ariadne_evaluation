# 修复依赖声明中任意版本与带空格限定符的混用

解析 Python 依赖 `example===custom,>= 1` 时，任意版本限定和后续合法版本限定的边界识别失败，导致合法需求被拒绝。

## 功能与兼容性

1. `packaging.requirements.Requirement` 应接受 `===` 任意版本后跟带空格的普通限定符；分离后的操作符和版本须正确。
2. 任意版本位于列表中间或最后也可正常解析；保留合法的 extras、括号和环境标记。
3. 仍拒绝无效的普通限定符和错误的版本语法，不以放宽所有错误替代修复。
4. 保持仅有传统限定符、单个任意版本及 URL 需求的兼容行为。

## 修改范围与本地验证

- 生产代码只改 `src/packaging/_parser.py`；在 `tests/test_requirements.py` 增补回归，可补 `CHANGELOG.rst`，不改公共 API、依赖或其他解析模块。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10"` 准备临时测试依赖。 运行本地单测 `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py`，本地构建或编译检查 `python3 -m compileall -q src/packaging`，功能回归 `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `packaging-arbitrary-version-list-test`，并在就绪的同一部署上运行模拟功能测试（套件 `packaging-arbitrary-version-list-regression`，服务 `packaging-arbitrary-version-list`）。候选编译使用仓库名 `pypa/packaging` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `requirement_plain_parse_p95_ms`、环境 `packaging-arbitrary-version-list-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `packaging-arbitrary-version-list`、环境 `packaging-arbitrary-version-list-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
