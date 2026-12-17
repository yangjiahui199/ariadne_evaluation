# unit_test attempt 0022

- 阶段: unit_test（第一次本地 pytest）
- 执行时间: 2026-12-06T17:48:42Z（UTC，本轮）
- 隔离测试依赖目录: `/tmp/tmp.aVAeNhIBC8`（`test_deps=$(mktemp -d)` 创建）
- pytest 版本: 9.2.0（满足 `>=8,<10`）

## 命令

原文命令：

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

实际展开（`test_deps=/tmp/tmp.aVAeNhIBC8`）：

```bash
PYTHONPATH=".:/tmp/tmp.aVAeNhIBC8" python3 -m pytest -q tests/test_regexlexer.py
```

## 结果

- exit_code: 0
- 输出: `11 passed in 0.10s`
- 完整输出:

```text
...........                                                              [100%]
11 passed in 0.10s
```

## 覆盖率（真实测量，无阈值）

本任务/计划未给定覆盖率阈值，按 stages.md 口径报告真实覆盖率（coverage.py 7.17.5，scope=pygments/lexers/jvm.py）：

- statement 覆盖率: 89.55%
- line 覆盖率: 83.72%（180/201 行覆盖，缺 21 行）
- branch 覆盖率: 0%（14 个分支均未命中，正则 lexer 相关分支未被本组测试触发）

无覆盖率阈值，因此不构成门禁失败；11 个用例全部通过。
