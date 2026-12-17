修复完成。

## 问题根因

`QuerySet.none()` 调用 `Query.set_empty()`，后者只在查询外层的 `WHERE` 中加入 `NothingNode`。但对于组合查询（`union()`/`intersection()`/`difference()`），SQL 编译走 `get_combinator_sql()`，它只编译 `combined_queries` 中的子查询，完全忽略外层 `WHERE`，因此空标记从未生效，返回了全部结果。

## 修改内容（`django/db/models/sql/query.py`）

1. **`Query.set_empty()`**：将空标记传播到每个组合子查询：
```python
def set_empty(self):
    self.where.add(NothingNode(), AND)
    for query in self.combined_queries:
        query.set_empty()
```
这样 `get_combinator_sql()` 现有的 `if not query.is_empty()` 过滤会排除所有子查询，最终抛出 `EmptyResultSet`。

2. **`Query.clone()`**：克隆 `combined_queries`，避免 `combined.none()` 原地修改构建该组合查询时所共享的原始查询对象（保持 QuerySet 的不可变语义）。

## 验证

- 临时回归测试覆盖：union、union all、intersection、difference、嵌套组合、`[:0]` 切片、`values()`/`values_list()`、`exists()`/`count()`、`order_by()`、以及 issue 中的 `ModelMultipleChoiceField` + union queryset 空提交场景，全部通过（临时测试文件已删除）。
- `queries` 全量套件 395 项通过；`aggregation`、`expressions`、`ordering`、`model_forms` 合计 832 项通过。
- `.swe-bench/run-tests`（`queries.test_qs_combinators`）31 项通过（2 项按数据库能力跳过）。

最终仓库仅保留 `django/db/models/sql/query.py` 的源码修改。