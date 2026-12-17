# unit_test 覆盖率 scope 与口径

- 测量范围（scope）：`src/platformdirs`（业务源码根，与 source.json 的 source.paths 中业务源码一致）
- 排除：`src/platformdirs/version.py`（hatch-vcs 构建期生成、被 .gitignore 忽略的临时本地元数据，不属交付源码）、`__pycache__`（pytest 缓存未启用）
- 口径：coverage.py 7.17.5，branch 开启；用 pytest-cov 7.1.0 在 `tests/test_unix.py` 上执行
- 阈值：task 与 plan 未给定覆盖率阈值，按 Node 契约报告真实覆盖率，不编造达标

## 结果（src/platformdirs 总体，剔除临时 version.py）

| 口径 | 覆盖率 |
| --- | --- |
| statement | 60.71% |
| line | 59.48% |
| branch | 51.27% |

## 被测模块（本次修复对象）

| 模块 | statement | line | branch |
| --- | --- | --- | --- |
| src/platformdirs/unix.py | 99.58% | 99.29% | 97.73% |

## 说明

task/plan 指定的单测仅 `tests/test_unix.py`，其直接被测对象为 `unix.py`（99%+ 覆盖）。`src/platformdirs` 整体口径覆盖所有后端模块（windows/macos/android/ios 等），这些模块未被本单测阶段要求执行，因此整体覆盖率偏低属预期；此处如实记录，不据此放宽或收紧任何未规定的阈值。
