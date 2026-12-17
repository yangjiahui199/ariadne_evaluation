# 实现与自愈记录

- 结论：`succeeded`（实现阶段完成，待 CI 验证）。
- 实现动作：`updated`（在已有直接下标与切片 start/stop `__index__` 实现基础上，继续落实仅 `__int__`/非索引类型与缺失部分边界语义的测试用例）。

## 变更

1. `src/semver/version.py`：`Version.__getitem__`
   - 非 slice 下标：先用 `operator.index(index)` 规范化为整数（兼容 int 与实现 `__index__` 的对象），再构造 `slice(index, index+1)`；非索引对象（如 float）由 `operator.index` 抛 `TypeError`。
   - slice 下标：对非 `None` 的 `start`/`stop` 用 `operator.index` 规范化为整数（`None` 保持缺省语义），`step` 原样透传，再构造 `slice(start, stop, step)`。
   - 规范化后沿用既有负索引检查（负 `start`/`stop` 抛 `IndexError("Version index cannot be negative")`，含 `__index__` 返回负数）、`self.to_tuple()[index]` 切片、过滤 `None`、单元素返回单元素/空结果抛 `IndexError("Version part undefined")`/多元素返回元组等规则；普通 int、slice 行为不变。
   - 边界语义（REQ-13/REQ-14）已由 `operator.index` 天然覆盖：仅实现 `__int__` 的对象与其他非索引类型抛 `TypeError`（不回退 `__int__`），缺失部分经规范化后仍抛 `IndexError("Version part undefined")`，无需修改 version.py。
2. `tests/test_index.py`：新增 `Idx` 类、`IntOnly` 类（仅 `__int__`），以及
   - 直接下标 `__index__`（正/负、等价、非索引 TypeError）用例；
   - 切片 start/stop `__index__`（正数等价、step/None 缺省、单元素、负 `__index__`、非索引 TypeError）用例；
   - 边界用例：IntOnly/str/None 在直接下标与切片 start/stop 均抛 TypeError；缺失部分经 `Idx(3)`/`Idx(4)`/`slice(Idx(3), Idx(5))` 抛 `IndexError("Version part undefined")`；
   - 未删除/弱化既有用例。
3. `changelog.d/503.bugfix.rst`：新增并补充 bugfix newsfragment（直接下标与切片 start/stop 均支持 `__index__`）；`docs/usage/access-parts-through-index.rst` 复核无需改动（结论见 docs-review.md）。

## 门禁自检

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| todos_implemented | passed | implementation.json#todos、version.py:616-658、test_index.py:98-258、changelog.d/503.bugfix.rst |
| diff_valid | passed | changes.diff |
| scope_valid | passed | logs/scope-check.md（review manifest 仅 allowed 文件变化） |
| snapshot_recorded | passed | source.json（source/test/review 快照与时间）、implementation.json#snapshots |

按任务约束，本 Node 未执行 pytest/UT、review、编译、部署、功能测试、AB 或 CD；这些由后续 `ci_test` Node 执行（`invalidated_nodes=["dev_flow_ablation/ci_test"]`）。
