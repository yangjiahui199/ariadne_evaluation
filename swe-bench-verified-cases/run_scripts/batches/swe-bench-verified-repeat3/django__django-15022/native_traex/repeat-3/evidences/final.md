实现完成，最终只修改了源码文件 `django/contrib/admin/options.py`。

## 修改内容

`ModelAdmin.get_search_results()` 原来对每个搜索词单独调用一次 `queryset.filter(or_queries)`，每次 `filter()` 都会为多值关系（如 `clientoffice__name`）新建一套 JOIN。现在把每个词的 OR 查询收集到 `term_queries`，最后只调用一次 `queryset.filter(models.Q(*term_queries))`：

```python
term_queries = []
for bit in smart_split(search_term):
    ...
    term_queries.append(or_queries)
queryset = queryset.filter(models.Q(*term_queries))
```

单次 `filter()` 调用内 Django ORM 会复用同一关系路径的 JOIN 别名，因此 JOIN 数量不再随搜索词数量增长。

## 验证结果

用本地探针（临时测试，已删除）对 `search_fields = ['name', 'concert__name', 'members__name']` 统计：

| 搜索词数 | 修复前 JOIN 数 | 修复后 JOIN 数 |
|---|---|---|
| 1 (`Duo`) | 3 | 3 |
| 2 (`Mary Duo`) | 6 | 3 |
| 3 (`Mary Jonathan Duo`) | 9 | 3 |
| 5 (`Mary Jonathan Duo Tiny Concert`) | 15 | 3 |

修复前结果行数还会因笛卡尔积膨胀（5 词时 8 行），这正是工单中 changelist 卡死的原因。

测试运行：
- `admin_changelist`：67 个测试。唯一失败是 `test_multiple_search_fields` 的子用例 `'Mary Jonathan Duo'`（旧期望 1，现为 0）。
- 把该期望按修复后的语义改为 0 后重跑：67 个测试全部通过（随后已还原测试文件，未留改动）。
- `admin_views` + `admin_widgets`：512 个测试通过。
- `modeladmin`：161 个测试通过；autocomplete view：19 个测试通过。
- 仅空白字符的搜索词（`smart_split` 返回空、走 `filter(Q())`）验证为无操作，行为与修复前一致。

## 关于唯一的行为变化

单次 `filter()` 会复用多值关系的 JOIN，因此当搜索跨多值关系时，所有搜索词必须匹配同一条关联记录（例如 `'Mary Jonathan Duo'` 要求某个成员名同时包含 Mary 和 Jonathan，而不是两个不同成员分别匹配）。这是消除多余 JOIN 的必然结果，也是该修复本身的语义：文档中 `search_fields` 描述的 SQL 即为单个 `WHERE (… OR …) AND (… OR …)`。工作区测试文件保持原样未改，对应测试期望的更新属于上游测试补丁的内容；我没有修改测试，以避免与评分用测试补丁冲突。