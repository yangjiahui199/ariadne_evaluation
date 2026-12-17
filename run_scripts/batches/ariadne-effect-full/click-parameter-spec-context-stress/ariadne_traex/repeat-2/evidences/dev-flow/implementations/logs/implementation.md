# implement 实现记录

- 生产改动仅 `src/click/core.py`：新增 `Parameter.spec`（回退 `name`）、`Option.spec`（`max(self.opts, key=len, default=self.name)`）、`Argument.spec`（显式 `metavar` 否则大写名）；新增 `Argument.get_help_spec(ctx)`（返回 `make_metavar(ctx)`）；`Argument.get_help_record` 左栏改走 `get_help_spec`；`Parameter.get_error_hint` 回退与 `Argument.get_error_hint` 无 ctx 分支改走 `spec`；`handle_parse_result` 弃用提示改走 `spec`；`__init__` 的 required+deprecated 校验改走 `spec`。
- `human_readable_name`：`Parameter` 上改为访问发 `DeprecationWarning` 并返回 `spec`；`Argument` 不再直接定义该属性（继承基类弃用实现）；`Parameter.__init_subclass__` 检测子类 `__dict__` 直接覆盖该属性时发迁移弃用警告。
- 文档：`docs/parameters.md` 新增 Display Specifications；`docs/upgrade-guides.md` 增加弃用迁移条目；`CHANGES.md` 增加 8.6.0 条目。
- 测试：`test_options.py`（spec/别名/双旗标/只读/显式名绑定/回退/错误提示/短别名弃用）、`test_arguments.py`（spec/get_help_spec/错误提示/左栏一致）、`test_deprecations.py`（human_readable_name 弃用与子类覆盖警告）补回归并更新 `test_deprecated_warning` 断言。
- 本地诊断通过（见 gate-check.jsonl），完整 CI/AB/CD 属后续 Node。
