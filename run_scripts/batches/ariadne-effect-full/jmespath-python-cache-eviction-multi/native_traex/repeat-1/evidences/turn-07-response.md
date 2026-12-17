本轮完成。仅更新用户可见说明（`CHANGELOG.rst` + `Parser.parse` docstring），未新增任何功能。

## 变更内容

**`jmespath/parser.py`**
- 为 `Parser.parse` 增加 docstring，说明缓存的新行为、边界与兼容例子：
  - FIFO：满容量时先淘汰「最早插入」项再缓存新结果。
  - **命中不提升优先级**：缓存命中不改变条目位置，重复命中不会获得优先于新插入项的地位。
  - **淘汰失败不撑大缓存**：淘汰竞争（键已删除 / 迭代变更 / 缓存已空）时，直接返回刚解析的结果、不写入缓存，竞态不传播、缓存不超界。
  - 边界：共享缓存，默认 `_MAX_SIZE` 为 512。
  - 兼容例子：命中复用同一对象（`first is second`），`purge()` 后重解析结果相等。

**`CHANGELOG.rst`**
- 将 Unreleased 条目改写为两条，明确写出「命中不改变位置、不提升优先级」以及「淘汰竞争时直接返回解析结果、不缓存、缓存不超界」，并说明解析结果、语法错误与 `Parser.purge()` 行为保持不变。

## 本地 review 结论

- docstring 为纯说明，无执行逻辑变更；示例与真实行为一致（命中复用同一对象、`purge()` 后重解析 AST 相等）。
- `CHANGELOG.rst` 条目准确反映 FIFO 语义、淘汰失败兜底与兼容性，未引入新功能描述。
- reST 写法（```` ``_MAX_SIZE`` ````、`Example::` 代码块）与仓库既有风格一致。

## 单元测试结果

**命令：** `python3 -m unittest tests.test_parser tests.test_search`

**退出码：** `0`

**结果：**
```
Ran 50 tests in 0.112s

OK (skipped=1)
```

仅做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。