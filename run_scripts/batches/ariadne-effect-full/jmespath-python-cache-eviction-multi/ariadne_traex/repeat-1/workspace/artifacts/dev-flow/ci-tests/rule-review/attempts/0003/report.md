# rule_review 报告（attempt 0003）

- 阶段：rule_review（本地差异与规则检查）
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`）
- 当前 review_snapshot：`cfb82bf31990d771e825c7ed05830130a5d7a775787144b86599e84e80120e3a`
- 当前 source_snapshot：`db8c66287aa592e4eb69f192f590c5491d7aa3db37a02b08acce8f850dce2a0b`
- 当前 test_snapshot：`173c01f3de61088cb37f4690f56ba978deac706af740de312f18a71278eca170`
- 结论：passed

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only` 仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`（仅缓存逻辑）
- `tests/test_parser.py`（仅回归测试）
- `CHANGELOG.rst`（说明）

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。依赖声明（`setup.py`/`requirements.txt` 等）无变化，依赖与不相关行为不变。

工作区中的未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属于工作流/证据产物，不在业务源码与测试范围内（review scope 已排除），不影响规则结论。

## 2. 四类既有契约核验（R11–R14 / AC-11–AC-14）

本轮重点核验任务第 4 条要求保留的四类既有契约，均未回归：

| 契约 | 结论 | 证据 |
| --- | --- | --- |
| R11 `Parser.purge()` 原行为 | 未回归 | `purge()` 仍为 `@classmethod`、`cls._CACHE.clear()`、无返回值（parser.py:520-523），本轮 diff 未触碰该方法；清空缓存、不改变 `_MAX_SIZE`、purge 后重新 parse 重新冷解析并重新写入缓存（测试 `TestParserCachingContract::test_purge_*` 覆盖） |
| R12 缓存命中对象复用 | 未回归 | 命中路径 `cached = self._CACHE.get(expression); if cached is not None: return cached`（parser.py:85-87）与基线一致，直接返回首次解析的同一 `ParsedResult` 对象（身份相等），不复制、不新建、不改写；测试用 `assertIs` 断言 |
| R13 正常表达式解析结果 | 未回归 | 未命中仍 `parsed_result = self._do_parse(expression)`（parser.py:88），返回的 parsed AST 与 `search()` 结果与冷解析一致；仅淘汰时机/条件由「写入后 `> _MAX_SIZE`」调整为「写入前 `>= _MAX_SIZE` 先 FIFO 淘汰再写入」，最终缓存内容与返回结果等价；测试覆盖命中/FIFO 淘汰/并发竞争三条路径与冷解析一致 |
| R14 语法错误行为 | 未回归 | `_do_parse()`（parser.py:101-112）未被改动，非法表达式仍按原方式抛出 `EmptyExpressionError`/`LexerError`/`IncompleteExpressionError`/`ParseError`，异常类型不变、不吞错、不返回伪造结果；缓存写入只在成功解析后发生，非法表达式不写入缓存；测试 `TestParserCachingContract::test_invalid_expressions_raise_unchanged_and_not_cached` 覆盖 |

## 3. 需求逐项核验（R1–R10）

| 需求 | 结论 | 证据 |
| --- | --- | --- |
| R1 保留有界缓存与默认上限 512 | 满足 | `_CACHE = {}` 与 `_MAX_SIZE = 512` 保持不变（parser.py:75-76） |
| R2 容量满按 FIFO 先移除最早插入项再写入 | 满足 | `parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()` 再 `_CACHE[expression] = parsed_result`；`next(iter(_CACHE))` 取最早插入 key |
| R3 不整批/大量清空 | 满足 | 淘汰路径单条移除（`del self._CACHE[oldest_key]`），无 `clear()`、无批量/随机抽样删除；`purge()` 保留但不在淘汰路径调用 |
| R4 命中不调整顺序 | 满足 | 命中分支直接 `return cached`，不触碰字典顺序 |
| R5 语义边界：竞争不影响结果 | 满足 | 淘汰失败/竞争时 `parse()` 仍返回已解析结果，不向调用方传播异常 |
| R6 改动范围 | 满足 | 见第 1 节，仅 3 个允许文件 |
| R7 依赖与不相关行为不变 | 满足 | 无依赖声明改动；四类契约（purge/命中复用/正常结果/语法错误）保留 |
| R10 三类竞争安全返回 | 满足 | 见第 4 节 |

## 4. 三类淘汰竞态核验（R10 / AC-10）

`_free_cache_entries()` 实现（parser.py:498-518）：

```python
def _free_cache_entries(self):
    try:
        oldest_key = next(iter(self._CACHE))
        del self._CACHE[oldest_key]
    except (KeyError, StopIteration, RuntimeError):
        return False
    return True
```

`parse()` 写入路径（parser.py:88-99）：

```python
parsed_result = self._do_parse(expression)
if len(self._CACHE) >= self._MAX_SIZE:
    if not self._free_cache_entries():
        return parsed_result
self._CACHE[expression] = parsed_result
return parsed_result
```

| 竞态场景 | 触发异常 | 处理结果 |
| --- | --- | --- |
| 待淘汰键已被删除 | `KeyError`（`del` 时键已不存在） | 捕获 → 返回 False → `parse()` 直接 `return parsed_result`，不写回缓存 |
| 迭代期间缓存变更 | `RuntimeError`（dict 迭代中大小变化） | 同上 |
| 缓存已空 | `StopIteration`（`next(iter({}))`） | 同上 |

三种场景均满足：返回已正常解析结果（`parsed_result` 在淘汰尝试前完成）、不写回缓存、不传播异常。正常（无竞争）路径仍保持 R2 的 FIFO 先淘汰再写入，`_MAX_SIZE` 与有界 `_CACHE` 不变，无越界增长。

## 5. 回归测试覆盖

`tests/test_parser.py` 新增（相对基线）：
- 默认上限 512 与有界 `_CACHE` 校验
- 容量满 FIFO 淘汰顺序（上限 2：解析 a、b 后解析 c，缓存为 `['b','c']`）
- 命中不调整顺序且返回同一 ParsedResult（身份相等）
- 空缓存淘汰不抛异常
- 三类竞态（键已删除 / 迭代变更 / 缓存已空）下 `parse()` 返回冷解析一致结果、不写回缓存、不抛异常
- 并发淘汰不改变解析结果
- 四类保留契约专门回归（`TestParserCachingContract`）：purge 清空+重解析重缓存、命中对象复用、合法表达式在命中/FIFO/竞态路径与冷解析一致、非法表达式异常类型不变且不缓存

## 6. 结论

变更仅限允许文件，满足 R1–R14 与 AC-1–AC-14；依赖与不相关行为不变；四类既有契约（`Parser.purge()`、命中对象复用、正常表达式结果、语法错误行为）未回归；三类淘汰竞态均返回已解析结果、不写回缓存、不向调用方传播异常。rule_review 通过。
