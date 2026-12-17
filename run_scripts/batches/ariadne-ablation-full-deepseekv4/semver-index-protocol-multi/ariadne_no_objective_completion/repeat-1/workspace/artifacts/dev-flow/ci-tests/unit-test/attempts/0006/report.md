# 单元测试报告（unit_test，全量 CI 第二次 UT，compileall 之后）

- plan_id：`semver-index-protocol`
- 阶段：`unit_test`
- attempt：`0006`（CI 序列 UT→compileall→UT 中的第二次 UT，位于本地 `python3 -m compileall -q src/semver` 之后）
- 结论：**passed**

## 隔离测试依赖

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- `test_deps_dir`：`/tmp/tmp.DDEg6OVK5R`
- 安装退出码：`0`，安装 `pytest 9.2.0`

## 指定测试命令

```bash
PYTHONPATH="src:/tmp/tmp.DDEg6OVK5R" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 退出码：`0`
- 结果：`163 passed in 0.23s`

## 结论

compileall 之后再次执行指定 UT 命令，退出码 0（163 passed），与第一次 UT（attempt 0005）一致；覆盖率已在 attempt 0005 实测（src/semver/version.py statement 60.5%/line 60.5%/branch 43.5%，无阈值）。本轮未改动受评源码/测试/文档。`unit_test = passed`。
