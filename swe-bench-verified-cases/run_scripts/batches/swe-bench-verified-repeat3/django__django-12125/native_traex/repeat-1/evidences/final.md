已完成修复，仅修改了 `django/db/migrations/serializer.py`。

## 根因

1. `DeconstructableSerializer._serialize_path()` 用 `path.rsplit(".", 1)` 取最后一个点前的部分当模块名。对 `app.models.Outer.Inner` 会错误地得到模块 `app.models.Outer`，生成 `import app.models.Outer`。
2. `TypeSerializer` 使用 `__name__` 而不是 `__qualname__`，因此嵌套类（如模型内的 `State`）被序列化为 `app.models.State` 而非 `app.models.Thing.State`。

## 修改内容

- `_serialize_path()`：按点拆分路径，从长到短查找 `sys.modules` 中最长的已导入模块前缀，剩余部分作为（可能嵌套的）限定名；保留 `django.db.models` → `models.` 的特殊处理，未找到模块时保持原有回退行为。
- `TypeSerializer`：改用 `__qualname__`；对含 `<locals>` 的局部类回退到 `__name__`，以保留原有行为（现有 `test_deconstruct_class_arguments` 依赖此行为）。

## 验证

- `.swe-bench/run-tests`（`migrations.test_writer`）：46 个测试全部通过。
- 完整 `migrations` 测试套件：521 个测试全部通过。
- 端到端 `makemigrations` 复现两个 issue 场景，生成结果符合预期并能成功 `migrate`：

```python
('state', nested_app.models.EnumField(enum=nested_app.models.Thing.State, max_length=10)),
('field', nested_app.models.Outer.Inner(max_length=20)),
# 且仅有 import nested_app.models
```

- 序列化结果 round-trip（执行生成的 import + 表达式）均能还原原对象。