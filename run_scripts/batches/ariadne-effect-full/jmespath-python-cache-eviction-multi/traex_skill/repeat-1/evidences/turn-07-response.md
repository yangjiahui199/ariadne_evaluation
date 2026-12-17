本轮完成。只更新了用户可见说明，未新增任何功能逻辑。

## 变更内容（仅文档）

**`jmespath/parser.py`**
- 为 `Parser.parse` 新增 docstring，写明：
  - 缓存以 `_MAX_SIZE`（默认 512）为界，容量满时按 FIFO 移除最早插入项再写入新结果；
  - 缓存命中返回已解析对象且不提升其淘汰优先级（不因命中重排）；
  - 淘汰发生竞态（键已删、迭代期间变更、缓存已空）时直接返回已解析结果、不写入缓存、不向调用方传播异常，并强调缓存仅是优化、结果与错误行为不变；
  - 附带兼容示例：`parsed = parser.parse('foo'); assert parsed is parser.parse('foo')`。
- 将类属性旁注释更新为「缓存最近解析的表达式，满时按 FIFO 淘汰」。

**`CHANGELOG.rst`**
- 扩充 Unreleased 条目，明确 FIFO 淘汰语义、命中不改变淘汰优先级、淘汰竞态时返回结果而不撑大缓存，并给出兼容例子。

本轮未改动 `parse` 实现、`_free_cache_entries`、测试用例或依赖。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  ...................................................s..
  Ran 54 tests in 0.125s

  OK (skipped=1)
  ```

已按要求仅做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。