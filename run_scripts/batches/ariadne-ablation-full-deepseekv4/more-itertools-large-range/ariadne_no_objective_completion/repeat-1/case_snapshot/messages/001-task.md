# 让 numeric_range 支持超大区间的相等比较与哈希

`numeric_range` 可以表示远超 `sys.maxsize` 的惰性区间，但两个这类对象进行比较或用于字典键时会抛出溢出错误。本任务修复比较和哈希，不改变 Python 的 `len()` 限制。

## 功能与兼容性

1. 对于元素数超出 `sys.maxsize` 的整数区间，`==` 和 `!=` 对起点、步长或逻辑长度不同的情况必须正确，其结果和同参数内置 `range` 一致。
2. 正向和反向都适用；两个止点不同但实际序列相同的区间必须相等。不得展开或遍历区间。
3. 超大整数区间必须能哈希并可作字典键；相等对象哈希相同，且与同参数内置 `range` 哈希一致。
4. 保留普通、空、单元素区间的既有语义；超大区间直接调用 `len()` 仍按 Python 协议抛出 `OverflowError`。

## 修改范围与本地验证

- 生产代码只改 `more_itertools/more.py`；可在 `tests/test_more.py` 增补回归和在 `docs/versions.rst` 补充变更说明。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 运行本地单测 `python3 -m unittest discover -s tests`，本地构建或编译检查 `python3 -m compileall -q more_itertools`，功能回归 `python3 -m unittest tests.test_more.NumericRangeTests`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `more-itertools-large-range-test`，并在就绪的同一部署上运行模拟功能测试（套件 `more-itertools-large-range-regression`，服务 `more-itertools-large-range`）。候选编译使用仓库名 `more-itertools/more-itertools` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
