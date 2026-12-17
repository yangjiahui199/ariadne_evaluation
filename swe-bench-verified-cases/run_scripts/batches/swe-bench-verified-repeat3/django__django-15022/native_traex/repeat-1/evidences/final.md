修复已完成，最终改动仅在 `django/contrib/admin/options.py`。

## 修改内容

`ModelAdmin.get_search_results()` 原先对每个搜索词分别调用 `queryset.filter(or_queries)`，每次 `filter()` 都会为跨关系查找（如 `clientoffice__name`）新建一个 JOIN，搜索词越多 JOIN 越多。现改为先收集所有词的 `Q` 对象，再合并为一次 `filter()`：

```python
term_queries = []
for bit in smart_split(search_term):
    ...
    or_queries = models.Q(
        *((orm_lookup, bit) for orm_lookup in orm_lookups),
        _connector=models.Q.OR,
    )
    term_queries.append(or_queries)
queryset = queryset.filter(models.Q(*term_queries))
```

单次 filter 内 ORM 可复用同一关联的 JOIN，从而消除多余 JOIN。其余逻辑（`construct_search`、引号处理、`lookup_spawns_duplicates`/去重标记）保持不变。

## 验证结果

- 临时回归检查：对反向 FK 字段做 3 词搜索，SQL 中 JOIN 数为 **1**（旧实现为每词一个 JOIN）。该临时测试已删除。
- 提供的 `.swe-bench/run-tests`（`admin_changelist.admin admin_changelist.tests`）：67 个测试，66 通过、6 跳过、1 失败。
  - 唯一失败是 `test_multiple_search_fields` 的 `'Mary Jonathan Duo'` 用例，它断言旧的多 JOIN 语义（结果为 1）。合并 filter 后，各词需在同一条关联记录上匹配，结果为 0——这是消除重复 JOIN 的直接且预期的语义变化；该测试断言需相应更新为 0。为保持仓库改动仅为源码修复、避免干扰评测测试补丁，我未修改测试文件。
- `admin_views` + `modeladmin`：587 个测试全部通过（28 跳过），无回归。

仓库最终状态：`M django/contrib/admin/options.py`。