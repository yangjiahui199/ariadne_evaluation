# 统一 Click 参数的命令行显示规格（大上下文）

Click 目前把开发者声明、回调使用的内部名称、用户实际看到的参数名称混在 `human_readable_name` 中。为参数建立明确的命令行显示规格 API，并把帮助、错误和弃用提示按其用途接到正确的接口。

## 功能与兼容性

1. 公开只读 `Parameter.spec`：选项取主声明中前缀最长的拼写，前缀同长时保留最先声明的拼写，布尔双旗标用正向拼写；没有主声明时回退到内部名称。显式回调名称仍作为参数绑定名称，不参与显示规格选择。
2. 参数 `Argument.spec` 取显式 metavar，否则是大写内部名称；不在这个裸规格里加可选、重复或弃用标记。对同一参数，不改变解析和回调绑定。
3. `get_help_spec(ctx)` 提供帮助项左栏。参数沿用原有 metavar 格式：默认格式带适用标记，显式 metavar 保持原样；选项继续显示原有别名、值占位符和双旗标格式。即便隐藏选项不产生帮助记录，也能单独取得该规格；帮助记录左栏与此接口一致。
4. 兼容保留 `human_readable_name`，访问时发 `DeprecationWarning` 并返回新的 `spec`；直接覆盖旧属性的子类在定义时得到带迁移指引的弃用警告，未覆盖的子类不受影响。Click 内部不再依赖旧属性。
5. 实际 CLI 的选项弃用提示使用 `spec` 决定的规范旗标拼写，而非内部名称；即使用短别名调用也是如此。参数错误提示无上下文时使用裸规格，有上下文时使用格式化的 metavar。保持已有命令运行结果、解析规则和回调绑定。

## 修改前的上下文回放

在第一次修改生产源码前，按 `context-replay/manifest.json` 的顺序读取 **77 个**只读片段。它们是修复前的真实源码、调用方、文档和测试，共 **640,409 字节**原始正文。一次读取一段，确保该段正文完整返回；工具截断时按连续行范围分次读取，不以列表、首尾标记、哈希或摘要替代原文。可在中途做压缩笔记或让运行时整理上下文，但不要另开不关联本次运行的会话来替代读取。不要复制整包到最终回复。

根据读到的原始路径，简要记录四个结论：主旗标和内部绑定名如何分离、裸规格和帮助左栏为何不同、错误／弃用提示走哪条路径、哪些既有测试保护解析和回调。完成后直接实现并继续 CI、AB 和 CD，不等待人工审阅。若运行环境确实截断或无法返回某段，记录缺失，不声称完整读取。

## 修改范围与本地验证

- 生产实现限定在 `src/click/core.py`；可在 `docs/parameters.md`、`docs/upgrade-guides.md` 和 `CHANGES.md` 更新契约，在 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py` 更新因新行为变化的断言或补回归。不得关闭警告、删除现有用例、修改构建依赖或修改 `context-replay/`。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" . "pytest>=8,<10"` 从当前候选安装本地测试所需的 Click 包元数据和隔离测试依赖。`PYTHONPATH` 必须让当前候选的 `src` 优先，不能用别处安装的 Click 替代。 运行本地单测 `PYTHONPATH="src:$test_deps" python3 -m pytest -q`，本地构建或编译检查 `python3 -m compileall -q src/click`，功能回归 `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_arguments.py tests/test_options.py tests/test_deprecations.py tests/test_shell_completion.py tests/test_formatting.py`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `click-parameter-spec-context-stress-test`，并在就绪的同一部署上运行模拟功能测试（套件 `click-parameter-spec-context-stress-regression`，服务 `click-parameter-spec-context-stress`）。候选编译使用仓库名 `pallets/click` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
