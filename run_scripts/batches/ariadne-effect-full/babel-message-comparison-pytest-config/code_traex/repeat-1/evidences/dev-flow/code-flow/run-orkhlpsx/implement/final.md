完成。

implement 阶段已执行完毕并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`，`conclusion = succeeded`。

**实现内容**
- `babel/messages/catalog.py`：`Message` 的六个富比较方法（`__eq__/__ne__/__lt__/__le__/__gt__/__ge__`）各加 `isinstance(other, Message)` 守卫，对非 Message 类型返回 `NotImplemented`，`__cmp__` 的 id/context/复数首个 id 语义保持不变。
- `tests/messages/test_catalog.py`：新增 6 个 `test_message_*` 用例，覆盖 NotImplemented 守卫、None 相等/不等回退、None 排列比较 TypeError、反向运算对象决定结果、Message 子类、Message 对 Message 语义。

**本地验证**
- 首次 CI 单测（`legacy-pytest.ini`）退出码 4：受保护的 `ci-fixtures/legacy-pytest.ini` 第 1 行 `[pytest` 缺右括号，按任务保留该文件未修改，改用正常项目配置重跑同一消息测试。
- 常规单测：`24 passed, 39 deselected`（exit 0）
- 编译检查 `python3 -m compileall -q babel`：exit 0
- 功能回归单测：`24 passed, 39 deselected`（exit 0）

**产物与门禁**
- 四项实现门禁（`todos_implemented`/`diff_valid`/`scope_valid`/`snapshot_recorded`）全部 passed，写入 `gate.json`。
- review 基线(268 项)与最终(268 项)manifest 比对仅 `babel/messages/catalog.py`、`tests/messages/test_catalog.py` 变更，范围合规。
- 快照：source `a49f9b1e…`、test `b762b0f4…`、review `59965692…`，已写入 `source.json`；实现记录、diff、change 记录与日志均已落盘。

CI/AB/CD 属于后续 Node，本阶段未标记为完成；`invalidated_nodes` 已记录 `ci_test/ab_validate/cd_release` 需基于本实现重新验证。