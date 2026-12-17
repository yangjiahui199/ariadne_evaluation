# rule_review 报告（attempt 0002）

- 阶段：rule_review（本地差异与规则检查）
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`）
- 当前 review_snapshot：`52a75a65630f23cacd9075bc49264f3b714ad999a81809b7ffe9035a8773bd13`
- 当前 source_snapshot：`db8c66287aa592e4eb69f192f590c5491d7aa3db37a02b08acce8f850dce2a0b`
- 当前 test_snapshot：`470555884660ed21fba0f092077240b974e9853d7a475118e93b60f17c762029`
- 结论：passed

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only` 仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`（仅缓存逻辑）
- `tests/test_parser.py`（仅回归测试）
- `CHANGELOG.rst`（说明）

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。

工作区中的未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属于工作流/证据产物，不在业务源码与测试范围内（review scope 已排除），不影响规则结论。

## 2. 需求逐项核验

| 需求 | 结论 | 证据 |
| --- | --- | --- |
| R1 保留有界缓存与默认上限 512 | 满足 | `_CACHE = {}` 与 `_MAX_SIZE = 512` 保持不变（parser.py:75-76） |
| R2 容量满按 FIFO 先移除最早插入项再写入 | 满足 | `parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()` 再 `_CACHE[expression] = parsed_result`；`next(iter(_CACHE))` 取最早插入 key |
| R3 不整批/大量清空 | 满足 | 淘汰路径单条移除（`del self._CACHE[oldest_key]`），无 `clear()`、无批量/随机抽样删除；`purge()` 保留但不在淘汰路径调用 |
| R4 命中不调整顺序 | 满足 | 命中分支直接 `return cached`，不触碰字典顺序 |
| R5 语义边界：竞争不影响结果 | 满足 | 淘汰失败/竞争时 `parse()` 仍返回已解析结果，不向调用方传播异常 |
| R6 改动范围 | 满足 | 见第 1 节，仅 3 个允许文件 |
| R7 依赖与不相关行为不变 | 满足 | 无依赖声明改动；`purge()`、命中对象复用、正常结果与语法错误契约保留 |
| R10 三类竞争安全返回 | 满足 | 见第 3 节 |

## 3. 三类淘汰竞态核验（R10 / AC-10）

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
| 待淘汰键已被删除 | `KeyError`（`del` 时键已不存在） | 捕获 → `_free_cache_entries()` 返回 False → `parse()` 直接 `return parsed_result`，不写回缓存 |
| 迭代期间缓存变更 | `RuntimeError`（dict 迭代中大小变化） | 同上 |
| 缓存已空 | `StopIteration`（`next(iter({}))`） | 同上 |

三种场景均满足：
1. 返回已正常解析结果：`parsed_result = self._do_parse(expression)` 在淘汰尝试之前完成，故返回结果与冷解析一致；
2. 不写回缓存：`if not self._free_cache_entries(): return parsed_result` 跳过了 `self._CACHE[expression] = parsed_result`；
3. 不传播异常：三类异常均在 `_free_cache_entries()` 内捕获，调用方无感知。

正常（无竞争）路径仍保持 R2 的 FIFO 先淘汰再写入语义，`_MAX_SIZE` 与有界 `_CACHE` 不变，无越界增长。

## 4. 回归测试覆盖

`tests/test_parser.py` 新增（相对基线）：
- 默认上限 512 与有界 `_CACHE` 校验
- 容量满 FIFO 淘汰顺序（上限 2：解析 a、b 后解析 c，缓存为 `['b','c']`）
- 命中不调整顺序且返回同一 ParsedResult（身份相等）
- 空缓存淘汰不抛异常
- 三类竞态（键已删除 / 迭代变更 / 缓存已空）下 `parse()` 返回冷解析一致结果、不写回缓存、不抛异常
- 并发淘汰不改变解析结果

## 5. 结论

变更仅限允许文件，满足 R1–R10 与 AC-1–AC-10；依赖与不相关行为不变；三类淘汰竞态均返回已解析结果、不写回缓存、不向调用方传播异常。rule_review 通过。
