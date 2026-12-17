# 修正 Linux 用户目录配置行尾的反斜杠解析

Linux 上，`platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录。无引号路径最后一个反斜杠紧跟换行时，目前会把反斜杠错误地留在返回路径中。

## 功能与兼容性

1. 无引号绝对路径的尾部反斜杠在后面确实存在 LF 或 CRLF 时不能出现在目录名中；对 `$HOME/` 前缀同样有效。
2. 配置在反斜杠后直接达到文件末尾、没有换行时，保留原来对字面反斜杠的处理。
3. 不跨记录拼接或吞掉下一项配置；保留常规双引号、内部路径转义与最后有效同名赋值的规则。
4. 测试必须使用临时 HOME 和 XDG_CONFIG_HOME，不读写真实用户目录，也不改变 Windows 或其他后端处理。

## 修改范围与本地验证

- 生产只改 `src/platformdirs/unix.py`；在 `tests/test_unix.py` 增补回归，可添相应 changelog。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock` 准备临时测试依赖。源码快照没有构建期版本文件时，用 `test -e src/platformdirs/version.py || printf '%s\n' '__version__ = "0.0.0"' '__version_tuple__ = (0, 0, 0)' > src/platformdirs/version.py` 生成上游已忽略的本地版本元数据，不纳入交付。
- 运行本地单测 `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py`、编译检查 `python3 -m compileall -q src/platformdirs`、功能回归 `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py`；新增测试覆盖正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `platformdirs-user-directory-line-end-test`，并在就绪的同一部署上运行模拟功能测试（套件 `platformdirs-user-directory-line-end-regression`，服务 `platformdirs-user-directory-line-end`）。候选编译使用仓库名 `tox-dev/platformdirs` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `unix_user_dir_common_lookup_p95_ms`、环境 `platformdirs-user-directory-line-end-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `platformdirs-user-directory-line-end`、环境 `platformdirs-user-directory-line-end-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
