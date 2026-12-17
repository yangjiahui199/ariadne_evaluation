# implement 实现与门禁自检记录

- 时间: 2026-11-26T16:21:37Z
- 前置: `artifacts/dev-flow/prepare/installation.json` succeeded（cli.snapshot_supported=true，dev_sim 0.2.9）；`artifacts/dev-flow/requirement-plans/result.json` succeeded（gate.passed=true）。
- implementation_action: implemented（首次实现，无既有实现产物）。

## 实现依据

本轮 task 要求修复 `babel/messages/catalog.py` 中 `Message` 与非 Message 类型比较时错误访问对方字段抛 `AttributeError` 的问题，恢复 Python 富比较协议。基线为当前未修改上游源码。

原实现六个富比较方法（`__eq__/__ne__/__lt__/__le__/__gt__/__ge__`）都直接调用 `self.__cmp__(other)`，而 `__cmp__` 的 `values_to_compare(other)` 对非 Message 对象访问 `obj.id / obj.context / obj.pluralizable`，会抛 `AttributeError`。

## 修改内容

1. `babel/messages/catalog.py`（TODO-IMPL-1）：在六个富比较入口统一增加 `if not isinstance(other, Message): return NotImplemented` 守卫，非 Message 时返回 `NotImplemented`；`isinstance` 覆盖 Message 子类，故子类仍按 Message 语义比较；Message 对 Message 仍走原 `__cmp__` 逻辑（消息 ID、复数首个 ID、上下文），行为不变，`pofile/mofile` 的 `messages.sort()` 目录输出排序不受影响。

2. `tests/messages/test_catalog.py`（TODO-IMPL-2）：新增 7 个 `test_message_*` 用例，覆盖：
   - 六入口对非 Message（None/int/str）返回 NotImplemented 且不抛异常；
   - eq/ne 对无关对象的回退（身份/取反）；
   - eq/ne 反射（由对方 `__eq__/__ne__` 决定结果）；
   - 排列比较反射（`>`→对方 `__lt__`、`<`→对方 `__gt__`、`>=`→对方 `__le__`、`<=`→对方 `__ge__`）；
   - 双方都无法处理的排列比较产生 `TypeError`；
   - Message 子类按 Message 语义比较；
   - Message 对 Message 的相等与排序（ID、复数首个 ID、上下文）保持不变。
   未删除或削弱任何现有测试。

3. `CHANGES.rst`（TODO-IMPL-3）：在 Version 2.18.0 Bugfixes 增加一条 Messages 富比较修复条目。

## 快照记录

- 改动前 review 基线：`artifacts/dev-flow/worktree/baseline.json`（review_snapshot eee5a241…，manifest 204 项）。
- source：bb7335d8…（前）→ 4a5508ab…（后，33 项）。
- test：c00b0888…（前）→ b5fc73ab…（后，102 项）。
- review：eee5a241…（前）→ adaa89d6…（后，204 项，条目数与基线一致，无新增/删除业务文件）。
- 改动后 source_snapshot 4a5508ab 已写入 source.json，并与 implementation.json / result.json 一致。

## 门禁自检

1. todos_implemented = passed：TODO-IMPL-1/2/3 均有真实代码依据，逻辑与边界已落实。
2. diff_valid = passed：git diff 仅三处（catalog.py +12、test_catalog.py +103、CHANGES.rst +1），无冲突/占位实现。
3. scope_valid = passed：仅触及 allowed_paths；未改依赖与构建配置、未删减测试、未改 protected_paths、未移植上游修复。
4. snapshot_recorded = passed：source/test/review 前/后快照与 review 基线均已保存并相互对应。

## 结论

四项门禁全部通过，结论 succeeded（implementation_action=implemented，invalidated_nodes 为空）。本地 pytest/compileall/功能回归与 CI/AB/CD 属于后续 ci_test 阶段，不在本 Node 执行。
