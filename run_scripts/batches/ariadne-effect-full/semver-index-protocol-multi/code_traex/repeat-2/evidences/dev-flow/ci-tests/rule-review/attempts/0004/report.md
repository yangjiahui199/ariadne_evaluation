# Rule review — attempt 0004

- task: task#4 明确非法值和负位置边界
- checked_at: 2026-11-28T11:55:32Z
- baseline_snapshot: 1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1
- review_snapshot: 6c86c88a44ea5fd552b1a96cb24ffa5f1abaf5334ac7941c2802a6845ec55d8c

## 结论

passed：无违规。

## 变更清单（review manifest 相对 baseline）

程序化比对结果：baseline entry_count=191，当前 review entry_count=191；无新增文件、无删除文件，仅两文件内容变化：

- `src/semver/version.py`：e2a7d669… → a758acfd…
- `tests/test_index.py`：ea9015e7… → 7ad2ba7c…

均落在允许范围 C-1（`src/semver/version.py`、`tests/test_index.py`、相关 changelog/索引文档）内，未触碰受保护路径（其他业务源码、tests/ 下除 test_index.py 之外、pyproject.toml、uv.lock、tox.ini、.pytest.ini、src/semver/_deprecated.py、src/semver/cli.py）。

## 规则/约束核验

- C-1（允许目录）：仅 version.py 与 test_index.py 变化。通过。
- C-2（负索引限制保持）：`__getitem__` 在 `operator.index` 转换后仍执行 `index.start < 0 or index.stop < 0` 检查并抛 `IndexError("Version index cannot be negative")`；负直接索引（int 与 `__index__` 对象）与负切片边界仍报 IndexError。通过。
- C-3（依赖不变）：仅新增标准库 `import operator`，无第三方依赖；`operator.index` 不认仅 `__int__` 对象与 float/str，天然抛 TypeError，未用 `__int__` 或隐式转换放宽索引协议。通过。
- C-4（阶段范围）：本轮仅本地 review + UT，不执行编译/部署/功能测试/AB/CD。通过。
- REQ-4/AC-11/AC-12（非法类型 TypeError）：`_IntOnly`（仅 `__int__`）与 float/str 作为直接下标或 slice 起止均经 `operator.index` 抛 TypeError。通过。
- REQ-5/AC-13（缺失版本部分仍拒绝）：`__getitem__` 过滤 None 后结果为空仍抛 `IndexError("Version part undefined")`；既有越界/缺失用例覆盖 index 3/4/5 与 slice(3,4)/slice(4,5)/slice(5,6)。通过。
- REQ-2/AC-14（负边界 IndexError）：int 与 `__index__` 对象的负直接索引/负切片边界仍抛 IndexError。通过。

## 本地代码审阅

- `__getitem__` 非 slice 分支：`operator.index(index)` 后构造 `slice(index, index+1)`，与相同 int 下标结果一致，普通 int/slice 行为不变。
- `__getitem__` slice 分支：`start`/`stop` 为 None 保持，否则 `operator.index` 取等效 int，以 `slice(start, stop, index.step)` 重建并保留 step；负索引检查与单元素返回规则不变。
- 无禁止文件、无新增/删除文件、无第三方依赖。

结论：无违规，规则 review 通过。
