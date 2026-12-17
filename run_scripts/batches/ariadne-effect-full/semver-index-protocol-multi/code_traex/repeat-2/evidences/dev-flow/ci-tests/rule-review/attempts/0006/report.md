# Rule review — attempt 0006

- task: task#7 更新用户可见的说明（__getitem__ docstring）
- checked_at: 2026-11-28T12:43:37Z
- baseline_snapshot: 1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1
- review_snapshot: a5a31e3be527b375a10bf400489e8298b64e0b29282aed9393f9c3321a38de88

## 结论

passed：无违规。

## 变更清单（review manifest 相对 baseline）

用 `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --exclude .git --exclude src/semver/__pycache__ --exclude tests/__pycache__ --exclude .pytest_cache --manifest --json` 重算当前 review 快照，与基线比对：

- 无新增文件、无删除文件。
- 内容变化仅两文件：
  - `src/semver/version.py`：相对基线的累计变化为新增标准库 `import operator`、`__getitem__` 的 `__index__` 实现与 docstring 补充。
  - `tests/test_index.py`：新增 `_Index`/`_IntOnly` 辅助类型与自定义索引、切片、仅 `__int__` 错误输入三类回归。

两者均落在允许范围 C-1 内，未触碰受保护路径（其他业务源码、tests/ 下除 test_index.py 之外、pyproject.toml、uv.lock、tox.ini、.pytest.ini、src/semver/_deprecated.py、src/semver/cli.py）。

## task#7 专项核验（C-7 文档变更）

本轮实现仅再改 `src/semver/version.py` 的 `Version.__getitem__` docstring，未改动功能代码、未改动 tests/ 测试逻辑。docstring 已补充三类说明与兼容例子：

1. `__index__` 对象与普通整数下标等价（`ver[0], ver[Index(0)] == (3, 3)`、`ver[2], ver[Index(2)] == (5, 5)`）。
2. 切片边界同样支持 `__index__`（`ver[slice(Index(0), Index(2))] == (3, 4)`、`ver[slice(Index(0), Index(3), 2)] == (3, 5)`、`ver[slice(None, Index(2))] == (3, 4)`，`None` 缺省与 step 保持）。
3. 负位置仍拒绝（`ver[-1]` 与 `ver[slice(Index(-1), 2)]` 均抛 `IndexError: Version index cannot be negative`）。

`:param index:` 说明同步更新为“正整数偏移 / 实现 `__index__` 协议的对象 / 其 start/stop 也可实现 `__index__` 的 slice 对象”。

已用注入 `semver`/`Version` 命名空间的 doctest 运行器独立核验 docstring 全部 11 例：attempted=11、failed=0，示例与当前实际行为一致，未放宽或误述负索引限制（C-7）。

## 规则/约束核验

- C-1（允许目录）：仅 version.py 与 test_index.py 变化。通过。
- C-2（负索引限制保持）：docstring 明确负直接索引与负切片边界仍抛 `IndexError("Version index cannot be negative")`，与实现一致，未放宽。通过。
- C-3（依赖不变）：仅标准库 `operator`，无第三方依赖。通过。
- C-4（阶段范围）：本轮仅本地 review + UT，不执行编译/部署/功能测试/AB/CD。通过。
- C-5（隔离 UT 流程）：`test_deps=$(mktemp -d)` + `pip install --target "$test_deps" "pytest>=8,<10"` + `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0。通过。
- C-7 / REQ-7 / AC-17（仅文档、示例与实际行为一致、不改变行为/测试逻辑）：docstring 三类说明齐全，11 例 doctest 0 失败，功能代码与测试逻辑未变。通过。

## 本地代码审阅

- `__getitem__` 非 slice 分支：`operator.index(index)` 后构造 `slice(index, index+1)`，普通 int/slice 行为不变。
- `__getitem__` slice 分支：start/stop 为 None 保持，否则 `operator.index` 取等效 int，以 `slice(start, stop, index.step)` 重建并保留 step；负索引检查与单元素返回规则不变。
- 无禁止文件、无新增/删除文件、无第三方依赖、无 skip/xfail。

结论：无违规，规则 review 通过。
