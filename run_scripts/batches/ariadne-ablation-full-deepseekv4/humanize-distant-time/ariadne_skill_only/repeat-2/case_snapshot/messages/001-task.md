# 修复 humanize 格式化极远未来的时间溢出

将很远的未来日期或一个很大的负 `timedelta` 交给时间格式化接口时，内部计算可能越过 datetime 的可表示范围，即使两个接口本应直接给出距离描述。

## 功能与兼容性

1. `naturaltime` 处理 `datetime.max` 附近的有效未来日期时返回可读的未来描述，不抛 `OverflowError`。
2. `naturaltime` 对极大的负 `timedelta` 返回未来描述；幅度相同的正值仍是过去，并得到相同的绝对时长文字。
3. `precisedelta` 支持数十万天的负 timedelta，正负幅度相同时保留现有的绝对时长、日期单位与舍入规则。
4. 保留普通日期、秒、零值及输出的原有方向。不扩大 `datetime` 自己的合法范围。

## 修改范围与本地验证

- 生产代码只改 `src/humanize/time.py`；在 `tests/test_time.py` 增补回归，不更改其他格式化或语言目录。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun; export PYTHONPATH="src:$test_deps"` 准备测试。源码快照没有构建期版本文件时，用 `test -e src/humanize/_version.py || printf '%s\n' '__version__ = "0.0.0"' > src/humanize/_version.py` 生成上游已忽略的本地版本元数据，不将其纳入交付。
- 运行本地单测 `python3 -m pytest -q tests/test_time.py`、编译检查 `python3 -m compileall -q src/humanize`、功能回归 `python3 -m pytest -q tests/test_time.py tests/test_number.py`，确保实际导入当前候选的 `src/humanize`；为本需求补上边界回归。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `humanize-distant-time-test`，并在就绪的同一部署上运行模拟功能测试（套件 `humanize-distant-time-regression`，服务 `humanize-distant-time`）。候选编译使用仓库名 `python-humanize/humanize` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `naturaltime_short_delta_p95_ms`、环境 `humanize-distant-time-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `humanize-distant-time`、环境 `humanize-distant-time-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
