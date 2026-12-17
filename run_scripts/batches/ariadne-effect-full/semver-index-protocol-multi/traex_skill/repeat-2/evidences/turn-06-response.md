本轮已完成自动化回归补充并 review。

## 变更内容（`tests/test_index.py`）

现有回归已覆盖三类需求，本轮补上一条直接锁定“`__int__` ≠ `__index__`”的判别用例：

- **自定义索引**：`IndexProxy.__index__` → `test_version_index_accepts_index_protocol`（正索引等价）、负值/缺失部分拒绝等。
- **切片**：`test_version_index_accepts_index_protocol_in_slice`（起止点 `__index__`、缺省起止、步长保留、单元素解包）、`test_version_index_protocol_negative_slice_is_rejected`。
- **只实现 `__int__` 的错误输入**：`IntOnlyProxy` → `test_version_index_rejects_non_index_types`（直接下标）与 `test_version_index_rejects_non_index_types_in_slice`（切片边界），均断言 `TypeError`。
- **本轮新增** `test_version_index_uses_index_protocol_not_int_protocol`：同一对象同时实现 `__index__`（返回 1）与 `__int__`（返回 3），断言使用 `__index__` 的结果（`version[obj] == 2`，即 minor），确保两协议不被混淆。

所有用例均为普通 `test_*` 函数，无 skip/xfail、未放宽断言、无外部服务，可被指定命令直接发现并运行。

## Review 结论
- 回归对基线（仅 `isinstance(index, int)`）具备判别力：自定义 `__index__` 下标与切片在基线下会抛 `TypeError`，修复后返回正确值。
- 只实现 `__int__` 的对象保持 `TypeError`，且 `__index__` 优先于 `__int__`（新增用例锁定）。
- 无依赖或无关行为改动。

## 测试执行（UT）
- 命令：
  ```
  PYTHONPATH="src:/tmp/tmp.IrXTDHbuI6" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
  ```
- 退出码：`0`
- 结果：`166 passed in 0.20s`

未执行编译、部署、功能测试、AB 或 CD，符合本轮范围约束。