修复完成。

## 问题根因
`FileField.__init__` 中，可调用 storage 会被立即求值并保存到 `self.storage`，原始 callable 存在 `_storage_callable`。但 `deconstruct()` 先判断 `self.storage is not default_storage`——当 callable 返回 `default_storage` 时该判断为假，导致 `storage` kwarg 被错误省略，`makemigrations` 结果不稳定。

## 修改
`django/db/models/fields/files.py:298` 的 `FileField.deconstruct()`：只要构造时传入过 callable（存在 `_storage_callable`），就始终输出原始 callable；否则维持原有逻辑（非 `default_storage` 的实例才输出）。

```python
if hasattr(self, "_storage_callable"):
    kwargs["storage"] = self._storage_callable
elif self.storage is not default_storage:
    kwargs["storage"] = self.storage
```

## 验证
- 场景检查：callable 返回 `default_storage` / 自定义 storage 均正确保留 callable；自定义实例保留；未传 storage、显式 `default_storage`、`None` 仍省略（保持原有行为）；`deepcopy` 与重复 deconstruct 稳定。
- 迁移序列化：`MigrationWriter.serialize()` 输出 `models.FileField(storage=storagemod.get_storage, upload_to='')`；deconstruct 后重建字段仍解析为 `default_storage`。
- `.swe-bench/run-tests`（`file_storage`）：148 个测试全部通过。
- `field_deconstruction` + `model_fields`：471 个测试通过（9 跳过）。

最终仅改动 `django/db/models/fields/files.py`，未触碰测试文件，工作区保留该变更。