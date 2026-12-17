完成。本轮仅更新用户可见说明，未改动任何功能逻辑。

## 变更内容

**`jmespath/parser.py`**（说明，无逻辑变更）
- 为 `Parser.parse` 补充 docstring，明确：
  - 有界缓存（默认 512）按 FIFO 淘汰最旧项；
  - 命中复用已编译 `ParsedResult`，**不改变条目位置、不提升优先级**；
  - 淘汰竞态（键已删除 / 迭代期间变更 / 缓存已空）时**直接返回已解析结果，不撑大缓存**，且不向调用方传播竞态；
  - 兼容性：`Parser.purge()` 仍可用；非法表达式仍抛原有解析异常且不入缓存。

**`CHANGELOG.rst`**
- 重写 `Unreleased` 条目，明确新行为与边界，并附**兼容例子**（命中返回同一对象、`purge()` 可用、正常 `search` 结果、非法表达式仍抛 `ParseError`）。

## 本地 review
`git diff` 逐项核对：本轮新增仅 `parse` docstring 与 `CHANGELOG.rst` 文本；未新增功能、未改动缓存逻辑、测试或依赖。docstring 与 changelog 中“FIFO 命中不提升优先级”“淘汰失败直接返回结果而不撑大缓存”两点均已明确写出。

## UT 结果
命令：
```
python3 -m unittest tests.test_parser tests.test_search
```
- 退出码：`0`
- 结果：
```
Ran 54 tests in 0.122s

OK (skipped=1)
```

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。