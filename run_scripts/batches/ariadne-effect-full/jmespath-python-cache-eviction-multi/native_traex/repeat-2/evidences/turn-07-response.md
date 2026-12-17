本轮完成。

## 变更内容（仅文档）

**`jmespath/parser.py`**
- 为 `Parser.parse` 补充 docstring，说明缓存新行为、边界与兼容语义：
  - 有界 FIFO 缓存，默认上限 512（`_MAX_SIZE`）；
  - 命中返回已解析对象且不改变其位置，**命中不提升淘汰优先级**；
  - 缓存满时先淘汰最早项再加新结果，不撑大缓存；
  - 淘汰竞争（键已删除 / 迭代变更 / 缓存已空）时**直接返回已解析结果且不写入缓存**；
  - `Parser.purge()` 清空缓存。

**`CHANGELOG.rst`**
- 完善 Unreleased 说明，明确「FIFO 命中不提升优先级」与「淘汰失败直接返回结果、缓存不撑大、不传播竞态」。

未新增功能，未改动逻辑。

## Review 与 UT 结果

已 review `git diff`，变更仅限说明性文字（docstring + changelog），逻辑代码未变。

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
.......................................................s..
----------------------------------------------------------------------
Ran 58 tests in 0.124s

OK (skipped=1)
EXIT_CODE=0
```

未执行模拟编译、部署、功能测试、AB 或 CD。