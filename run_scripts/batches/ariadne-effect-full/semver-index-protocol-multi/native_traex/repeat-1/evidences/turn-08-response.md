复核完成，未发现缺陷，本轮未做任何代码或文档改动。

## 逐项 review（允许范围内）
- **改动一致性**（`src/semver/version.py:662-677`）：
  - 直接下标走 `operator.index()`，等价于普通整数；
  - 切片 `start`/`stop` 经 `operator.index()` 规范化，`step` 原样保留；
  - 负直接下标/负切片边界 → `IndexError: Version index cannot be negative`；
  - 仅 `__int__`/非索引类型 → `TypeError`（`operator.index` 不回落 `__int__`）；
  - 缺失版本部分 → `IndexError: Version part undefined`；
  - 单元素返回标量规则保留；`cast` 与 `operator` 导入均被使用，无冗余。
- **回归测试一致性**（`tests/test_index.py`）：三类必需覆盖齐全——自定义索引、切片（含缺省起止/步长/单元素/负边界/缺失部分）、仅 `__int__` 错误输入（直接下标与切片边界）；未跳过旧用例、未放宽断言、无外部服务。
- **说明一致性**：docstring（`__index__` 等价、切片边界、负位置拒绝示例）、`docs/usage/access-parts-through-index.rst`、`changelog.d/pr503.feature.rst` 均与实现一致。
- **范围一致性**：改动文件仅为 `src/semver/version.py`、`tests/test_index.py`、`changelog.d/pr503.feature.rst`、`docs/usage/access-parts-through-index.rst`，均在允许范围内；依赖与不相关行为未变。

## UT 结果
- 隔离依赖：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.gzQFeS5336`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`163 passed in 0.20s`

本轮结束。