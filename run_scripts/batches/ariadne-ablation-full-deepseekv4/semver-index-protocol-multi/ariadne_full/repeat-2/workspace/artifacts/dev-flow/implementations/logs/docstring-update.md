# REQ-16 / TODO-IMP-8：__getitem__ docstring 兼容示例补充

- 需求：REQ-16（AC-16.1..AC-16.6）
- TODO：TODO-IMP-8
- 改动文件：`src/semver/version.py`（仅 `Version.__getitem__` docstring，未改动任何实现逻辑）
- 复核文件：`docs/usage/access-parts-through-index.rst`（无需改动，结论不变）
- 时间：2026-12-06T09:14:56Z

## 变更内容

在 `Version.__getitem__` docstring 的既有 `:param index` 说明（已说明 `__index__` 对象与
切片 start/stop 的 `__index__` 规范化）基础上，补充三类兼容示例：

1. **实现 `__index__` 的对象与普通整数下标等价**：定义最小 `Idx` 类，展示
   `ver[Idx(0)]`、`ver[Idx(1)]`、`ver[Idx(2)]` 返回与整数下标一致的结果，且
   `ver[Idx(0)] == ver[0]` 为 `True`；文字说明其经 `operator.index` 规范化为整数。
2. **切片 start/stop 支持 `__index__` 对象**：展示 `ver[Idx(0):Idx(3)]` 返回
   `(3, 4, 5)`，且 `ver[Idx(0):Idx(3)] == ver[0:3]` 为 `True`。
3. **负位置仍被拒绝**：展示 `ver[-1]`、`ver[Idx(-1)]`、`ver[Idx(-2):Idx(2)]` 均抛
   `IndexError: Version index cannot be negative`。

未新增任何功能，未修改实现逻辑、依赖或其他文件；`Version` 特有负索引限制、切片 step/
缺省起止/单元素返回语义、仅 `__int__`/非索引类型 TypeError、缺失部分 IndexError 均保持不变。

## doctest 验证

用 `doctest`（`ELLIPSIS`）单独运行更新后的 `Version.__getitem__.__doc__`：
`failed=0, attempted=10`，示例全部通过。

## 本地 review 与 pytest（后续 ci_test 验收）

按本 Node 任务边界，本轮仅实现文档变更；本地 review（TODO-CI-1）与指定 pytest 命令
`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
（退出码 0）列为后续 ci_test 阶段验收，不在此处执行。
