已完成修复。

## 修改内容

在 `django/contrib/admin/options.py` 的 `ModelAdmin.changelist_view` 中，为 `list_editable` 批量编辑的保存循环加上了事务：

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

这里沿用了该文件中 `delete_view` 已有的模式（`transaction.atomic(using=router.db_for_write(self.model))`），确保任一行的保存或日志记录失败时，整批 `list_editable` 修改回滚，不会留下部分写入状态。

## 验证

- 编写了临时测试：对两条 `Swallow` 记录批量编辑，并让第二次 `save_model` 抛异常。修复前第一条记录已被持久化（`(9.0, 9.0)`），测试失败；修复后两条记录均回滚到原值，测试通过。验证后已删除该临时测试文件。
- 使用 `.swe-bench/run-tests` 运行 `admin_changelist` 完整测试套件：**70 个测试全部通过**（7 个跳过，均为无浏览器环境的 Selenium 测试）。
- 最终工作区仅保留 `django/contrib/admin/options.py` 的源码修改。