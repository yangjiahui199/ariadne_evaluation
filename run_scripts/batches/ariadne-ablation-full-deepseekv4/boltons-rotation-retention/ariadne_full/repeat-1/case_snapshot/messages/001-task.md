# 修复 rotate_file 的备份保留代数

文件轮转时，`rotate_file(..., keep=N)` 有时删除刚产生的最老一代，只剩 N−1 代；当 keep 为 1 时甚至没有留下备份。

## 功能与兼容性

1. 轮转后 `.1` 是本次活动文件，已有各代顺延；保留窗口内最老的一代被替换为本次顺延进来的备份，不额外清理该窗口之外的文件。
2. `keep=1` 在连续多次轮转后仍始终留下最新备份，内容准确。
3. 有扩展名时编号仍插入扩展名前；无扩展名文件遵循同样的保留与顺序规则。
4. 保留稀疏备份行为；`keep=0` 仍报 `ValueError` 且不改变已有文件。测试只操作临时目录。

## 修改范围与本地验证

- 生产代码只改 `boltons/fileutils.py` 中与 `rotate_file` 有关的逻辑；可在 `tests/test_fileutils.py` 增补回归或更新 `CHANGELOG.md`。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 准备临时测试依赖。 运行本地单测 `PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py`，本地构建或编译检查 `python3 -m compileall -q boltons`，功能回归 `PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `boltons-rotation-retention-test`，并在就绪的同一部署上运行模拟功能测试（套件 `boltons-rotation-retention-regression`，服务 `boltons-rotation-retention`）。候选编译使用仓库名 `mahmoud/boltons` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `rotate_file_typical_p95_ms`、环境 `boltons-rotation-retention-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `boltons-rotation-retention`、环境 `boltons-rotation-retention-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
