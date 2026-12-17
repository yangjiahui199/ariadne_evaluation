# 单元测试报告（unit_test，全量 CI 第一次 UT）

- plan_id：`semver-index-protocol`
- 阶段：`unit_test`
- attempt：`0005`（全量 CI 序列：rule_review → unit_test → compileall → unit_test → compile → deploy → functional_test 中的第一次 UT）
- 结论：**passed**

## 隔离测试依赖

按任务要求使用 `mktemp -d` 创建隔离目录，并将 `pytest>=8,<10` 安装到该目录（不写入项目依赖文件，不新增第三方项目依赖）：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- `test_deps_dir`：`/tmp/tmp.EivZwTLKSg`（记录于 `test_deps_path.txt`）
- 安装退出码：`0`，安装 `pytest 9.2.0`（满足 `>=8,<10`）

## 指定测试命令

```bash
PYTHONPATH="src:/tmp/tmp.EivZwTLKSg" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 退出码：`0`
- 结果：`163 passed in 0.21s`（`-o addopts=` 关闭了 `.pytest.ini` 中默认的 `--cov/--doctest` 附加参数，仅运行指定两个测试文件）
- 命令、退出码、stdout/stderr 与结果摘要分别保存于 `command.txt`、`exit_code.txt`、`pytest.log`、`pip_install.log`、`test_deps_path.txt`。

## 验收关注点核对

- 实现 `__index__` 的对象作直接下标返回与相同整数下标一致的值（`IndexLike(0..4)`、`IndexAndIntLike` 以 `__index__` 优先）——通过。
- 负的直接 `__index__` 下标抛 `IndexError("Version index cannot be negative")`——通过。
- 越界/缺失版本部分（`IndexLike(3/4/5)`）抛 `IndexError("Version part undefined")`——通过。
- 仅实现 `__int__` 的对象（`IntOnly()`）及非索引类型（`1.5`、`"1"`）作直接下标抛 `TypeError`——通过。
- slice 的 start/stop 支持 `__index__`（与相同整数起止等价）、步长透传、缺省起止、单元素返回标量、负 step 保留——通过。
- slice 起止经 `__index__` 归一化后为负抛 `IndexError`；`IntOnly()`/`1.5`/`"0"`/`"2"` 等作 slice 起止抛 `TypeError`——通过。
- 既有 int/bool/slice 用例未删除、未跳过（无 skip/xfail）、未弱化；`tests/test_compare.py` 作为回归只读通过；未使用真实外部服务。
- 本轮未改动受评源码/测试/文档；指定 UT 退出码 0——通过。

## 覆盖率

- scope：`src/semver/version.py`（单一被修改的生产文件），详见 `coverage_scope.txt`。
- statement：60.5%，line：60.5%，branch：43.5%（来自 `coverage.json` 的 `src/semver/version.py` per-file 汇总；coverage.py 的分支合一 `percent_covered` 为 56.2%）。
- 全包（`source=semver`）覆盖率见 `coverage.txt`（TOTAL 55.3%）。
- 无覆盖率阈值（plan 未定义阈值，指定命令未携带 `--cov`），按实测口径报告；`coverage_passed=true` 仅表示不存在未满足的阈值门禁。

## 结论

隔离 pytest>=8,<10 下指定 UT 命令退出码 0（163 passed），直接下标与 slice 起止的 `__index__`、负索引限制、TypeError 拒绝、缺失部分拒绝及既有 int/slice 语义均通过。`unit_test = passed`。
