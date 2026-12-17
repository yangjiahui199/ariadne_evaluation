# Rule Review：切片 start/stop 支持 `__index__`

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T12:25:16Z

## 结论

通过。实际变更与目标一致，改动仅落在允许文件内，依赖与不相关行为未变。

## 变更范围核对（A5 / R4）

实际工作区变更（`git status` + `git diff`）如下：

| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | 修改（+29/-7） | 允许（`allowed_edit.production`） |
| `tests/test_index.py` | 修改（+90） | 允许（`allowed_edit.tests`） |
| `docs/usage/access-parts-through-index.rst` | 修改（+8） | 允许（`allowed_edit.docs`） |
| `changelog.d/+index-protocol.feature.rst` | 新增 | 允许（`allowed_edit.changelog`） |

未修改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码（`src/semver` 下除 `version.py` 外）、其他测试文件。`git status --porcelain` 中 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为框架/工作流产物（review 范围已排除），非候选业务变更。

## 实现与目标核对（R1/R2/R3/R6 → A1/A2/A3/A4/A7）

`src/semver/version.py` 的 `Version.__getitem__`：

- **R1（直接下标 `__index__`）**：`import operator`；`isinstance(index, int)` 后新增 `elif not isinstance(index, slice)`，用 `operator.index(index)` 调用 `__index__` 归一化为 `int`，再转 `slice(index, index + 1)`。`int`/`bool`（`bool` 是 `int` 子类）走原 int 分支，`slice` 走原路径；实现 `__index__` 的对象经 `operator.index` 归一化，语义与 `Version(...)[obj.__index__()]` 一致。✓
- **R6（切片 start/stop `__index__`）**：`start, stop, step = index.start, index.stop, index.step`；`start`/`stop` 非 `None` 时分别 `operator.index(...)` 归一化为 `int`，`step` 原样保留；重建 `slice(start, stop, step)` 后用于 `self.to_tuple()[index]`。`None` 缺省起止、`step`（含负 step）、单元素返回标量规则均未改变。✓
- **R2（负索引限制不变）**：归一化后的 `start`/`stop` 再做 `(start is not None and start < 0) or (stop is not None and stop < 0)` 检查，抛 `IndexError("Version index cannot be negative")`；`__index__` 返回负整数的直接下标转成 `slice(n, n+1)` 命中该检查，切片 start/stop 为 `__index__` 对象且返回负整数同样命中；负 step 仍允许（step 不参与负数检查）。✓
- **R3（既有行为不变）**：int/slice/bool 下标、越界（`IndexError("Version part undefined")`）、None 缺省起止、step 语义与单元素返回规则未改。旧负索引判断 `isinstance(index, slice) and (start<0) or (stop<0)` 在 `index` 已 `cast(slice)` 后等价于新判断，`None` 保护语义一致。✓

## 测试覆盖核对（A1/A2/A3/A7）

`tests/test_index.py` 新增纯 Python `_IndexLike`（`__index__` + `__repr__`，无 numpy 等新依赖）及测试：

- 直接下标 `_IndexLike(0..4)` 与对应整数下标结果一致（A1）。
- `_IndexLike(-1/-2)` 抛 `Version index cannot be negative`（A2）。
- `_IndexLike(3/4/5)` 抛 `Version part undefined`（A3）。
- 切片 start/stop 为 `__index__` 对象时与等价整数 `slice` 一致，覆盖正范围、混合 int/`__index__`、None 缺省起止、正/负 step、单元素标量（A7）。
- 切片 start/stop `__index__` 返回负整数抛 `Version index cannot be negative`（A2）。

## 非阻塞观察（信息性）

- `__getitem__` 签名仍标注 `index: Union[int, slice]`，未把 `SupportsIndex` 纳入类型标注；实际运行接受实现 `__index__` 的对象。需求未要求修改类型标注，故不阻塞；docstring 已同步说明 `__index__` 下标与切片 start/stop `__index__` 支持。

## 快照

- `source_snapshot`：`42fb1bdfe114d27f14cedbea630184d732ea90fc17b436ad32267fe23a1fb489`
- `test_snapshot`：`f70e683e30125b65f1ba5b97f5d18bcdb9a8d9cbb4fd5073008033f805af4fd3`
- `review_snapshot`：`1043384c7b49a59176d88603479cdd258a717e0a972a0f11317c53600a3dd55b`
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03` 经 `git archive HEAD` 后按 review 范围计算）
- 基线：git HEAD `59ce8b03`
