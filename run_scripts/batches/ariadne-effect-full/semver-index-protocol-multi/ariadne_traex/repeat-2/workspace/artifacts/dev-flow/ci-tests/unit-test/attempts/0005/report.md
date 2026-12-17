# Unit Test：复核累计交付（隔离依赖 + pytest）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 时间：2026-11-28T14:50:36Z

## 结论

通过。pytest 退出码 0，`169 passed in 0.20s`。

## 命令与结果

- 隔离依赖：复用 prep 已就绪产物 `/tmp/tmp.9gZDkzKNet`（含 pytest 9.2.0；计划约束「prep 安装产物可复用，无需重新安装」）。
- 测试命令：

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 退出码：`0`
- 结果：`169 passed in 0.20s`

## 覆盖率（真实测量，无阈值配置）

- 命令（coverage.py 7.17.5，base env）：

```bash
PYTHONPATH="src:$test_deps" python3 -m coverage run --source=semver --branch \
  --data-file="$COVDIR/.coverage" -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 口径：`source=semver, branch=True`，匹配 `.coveragerc` `[run] source = semver`、`branch = True`。
- statement coverage = 59.3%（292/492）
- line coverage = 59.3%（292/492）
- branch coverage = 42.4%（56/132）

计划 `delivery.ci` 未配置覆盖率阈值，`coverage_passed=true` 表示测量成功（退出码 0）并如实报告真实数字，不代表达到某个（未配置的）最低阈值。覆盖数字与上一轮（attempt 0004）一致，佐证本轮纯复核、代码与测试行为未变。

## 范围

仅 review + unit_test。未执行模拟编译、部署、功能测试、AB 或 CD（`plan.json delivery.ci.excluded_stages = [compile, deploy, functional_test]`；AB/CD 未要求）。
