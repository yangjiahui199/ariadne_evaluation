已完成修复并验证。

## 修改内容

`django/contrib/admin/options.py:2014` — `ModelAdmin.changelist_view()` 中处理 `list_editable` 批量编辑的保存循环现在包裹在事务中：

```python
if formset.is_valid():
    changecount = 0
    with transaction.atomic(using=router.db_for_write(self.model)):
        for form in formset.forms:
            if form.has_changed():
                obj = self.save_form(request, form, change=True)
                self.save_model(request, obj, form, change=True)
                self.save_related(request, form, formsets=[], change=True)
                change_msg = self.construct_change_message(request, form, None)
                self.log_change(request, obj, change_msg)
                changecount += 1
```

- 使用 `router.db_for_write(self.model)` 选择写入数据库，与 `changeform_view()`、`delete_view()` 的既有事务模式保持一致。
- 若循环中任一对象保存、关联保存或日志记录失败，异常向上传播，整个批量编辑回滚，不会留下部分提交的状态。
- 未改动其他行为（校验、消息提示、重定向均保持原样）。

## 验证

1. 临时添加了一个回归测试：提交两行 `list_editable` 修改，让第二次 `save_model` 抛异常，确认两行均回滚。
   - 有修复时：两行均保持原值，测试通过。
   - 临时撤销修复后：第一行修改被持久化（`10.0, 11.0`），测试失败，证明该测试确实覆盖此缺陷。
2. 删除临时测试后，运行 `.swe-bench/run-tests`（`admin_changelist` 全套）：**70 个测试通过，7 个跳过**。
3. 最终工作区仅 `django/contrib/admin/options.py` 一处修改，未触碰测试文件。