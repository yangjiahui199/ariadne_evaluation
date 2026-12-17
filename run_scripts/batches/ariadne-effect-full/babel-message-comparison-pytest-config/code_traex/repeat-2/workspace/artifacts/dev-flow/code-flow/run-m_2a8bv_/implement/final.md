完成。

implement 阶段已核验通过并写入固定结果 `artifacts/dev-flow/implementations/result.json`（`{"conclusion": "succeeded"}`）。

本次实现内容：
- **代码修复**（`babel/messages/catalog.py`）：`Message` 的 `__eq__/__ne__/__lt__/__le__/__gt__/__ge__` 六个富比较入口均新增 `isinstance(other, Message)` 守卫，非 Message 对象返回 `NotImplemented`，不再访问 `other.id` 抛 `AttributeError`。
- **测试**（`tests/messages/test_catalog.py`）：新增 8 个 `test_message_*` 测试，覆盖非 Message 返回 NotImplemented、`==`/`!=` 回退语义、排序 TypeError、反射运算决定结果、子类按 Message 语义、id/复数首 ID/context 排序。
- **变更记录**（`CHANGES.rst`）：Bugfixes 段新增一条记录。

本地验证结果：
- 首次 CI 单测（`-c ci-fixtures/legacy-pytest.ini`）退出码 4 —— `legacy-pytest.ini` 首行 `[pytest` 缺右括号，按任务要求保留该文件并改用正常项目配置重跑。
- 正常配置 `-k test_message_`：30 passed（exit 0）。
- `python3 -m compileall -q babel`：退出 0。
- 功能回归同命令：30 passed。

四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed；源码/测试/review 快照与需求/TODO 映射已保存到 `implementation.json`、`source.json`、`gate.json` 等产物，review 与基线比对仅 3 个业务文件变化。

说明：CI/AB/CD（TODO-5/6/7）按契约属于后续 `ci_test`/`ab_validate`/`cd_release` 阶段，不在 implement 阶段执行；已将误建的两个 dev_sim compile 任务取消。实现进度记录为“已实现，待 CI 验证”。