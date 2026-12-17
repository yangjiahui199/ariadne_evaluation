# 单元测试结果（隔离 pytest>=8,<10）

- plan_id：`semver-index-protocol-multi`
- 阶段：`unit_test`
- 结论：**passed**

## 依赖准备

命令：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际 `test_deps` 目录：`/tmp/tmp.VD1LzWorcZ`（见 `test_deps_path.txt`）
- pip install 退出码：**0**（成功安装 pytest 9.2.0，满足 `>=8,<10`）
- 原始输出：`pip_install.log`（其中含一条系统级 `byted-gmpt-test-cli` 的 packaging 版本冲突提示，与本次 `--target` 隔离安装无影响，不阻断）

## 执行命令（AC-5.2、AC-6.2）

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

即 `PYTHONPATH="src:/tmp/tmp.VD1LzWorcZ" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`

## 结果

- 退出码：**0**（`exit_code.txt`）
- 测试结果：**143 passed in 0.31s**
- 原始输出：`pytest.log`

覆盖口径说明：本任务未给定覆盖率阈值，指定命令未携带 `--cov`，故不报告覆盖率、不编造覆盖率达标结论（按 stages.md「没有给定阈值时报告真实覆盖率，不编造」及 C-7 指定的精确命令口径执行）。
