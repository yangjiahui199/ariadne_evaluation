# Rule Review：非法值边界与负位置（`__index__` 下标/切片起止 + TypeError/IndexError 边界）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T13:00:11Z

## 结论

通过。实际变更与目标一致，改动仅落在允许文件内，依赖与不相关行为未变。

## 变更范围核对（A5 / R4）

实际工作区变更（`git status --porcelain` + `git diff`）如下：

| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | 修改 | 允许（`allowed_edit.production`） |
| `tests/test_index.py` | 修改 | 允许（`allowed_edit.tests`） |
| `docs/usage/access-parts-through-index.rst` | 修改 | 允许（`allowed_edit.docs`） |
| `changelog.d/+index-protocol.feature.rst` | 新增 | 允许（`allowed_edit.changelog`） |

未修改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码（`src/semver` 下除 `version.py` 外）、其他测试文件或任何不相关行为。`git diff --name-only` 仅显示上述三处修改；`changelog.d/+index-protocol.feature.rst` 为新增文件。工作区内 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为框架/工作流产物（review 范围已排除），非候选业务变更。

## 实现与目标核对（R1/R2/R3/R6/R7/R8 → A1/A2/A3/A4/A7/A8/A9）

`src/semver/version.py` 的 `Version.__getitem__`：

- **R1（直接下标 `__index__`）**：`import operator`；`isinstance(index, int)` 后新增 `elif not isinstance(index, slice)`，用 `operator.index(index)` 调用 `__index__` 归一化为 `int`，再转 `slice(index, index + 1)`。`int`/`bool`（`bool` 是 `int` 子类）走原 int 分支，`slice` 走原路径。✓
- **R6（切片 start/stop `__index__`）**：`start, stop, step = index.start, index.stop, index.step`；`start`/`stop` 非 `None` 时分别 `operator.index(...)` 归一化为 `int`，`step` 原样保留；重建 `slice(start, stop, step)` 后用于 `self.to_tuple()[index]`。`None` 缺省起止、`step`（含负 step）、单元素返回标量规则均未改变。✓
- **R2（负索引限制不变）**：归一化后的 `start`/`stop` 再做 `(start is not None and start < 0) or (stop is not None and stop < 0)` 检查，抛 `IndexError("Version index cannot be negative")`；`__index__` 返回负整数的直接下标转成 `slice(n, n+1)` 命中该检查，切片 start/stop 为 `__index__` 对象且返回负整数同样命中；负 step 仍允许（step 不参与负数检查）。✓
- **R7（`__int__`-only 对象抛 TypeError）**：`operator.index` 只调用 `__index__`，对仅实现 `__int__`（无 `__index__`）的对象直接拒绝并抛 `TypeError`，不把 `__int__()` 结果当作索引。直接下标与切片 start/stop 均如此。✓
- **R8（str/float 等非索引类型抛 TypeError）**：str、float、`None`（用作直接下标）等既无 `__index__` 也非 `int`/`slice` 的类型经 `operator.index` 抛 `TypeError`；`bool` 仍视作 `int`（走 int 分支），`None` 仅作为切片 start/stop 缺省合法。✓
- **R3（既有行为不变）**：int/slice/bool 下标、越界（`IndexError("Version part undefined")`，即缺失版本部分仍按既有规则拒绝）、None 缺省起止、step 语义与单元素返回规则未改。✓

## 测试覆盖核对（A1/A2/A3/A7/A8/A9）

`tests/test_index.py` 新增纯 Python `_IndexLike`（`__index__`）、`_IntOnly`（仅 `__int__`）辅助类（无 numpy 等新依赖）及测试：

- 直接下标 `_IndexLike(0..4)` 与对应整数下标结果一致（A1）；`_IndexLike(-1/-2)` 抛 `Version index cannot be negative`（A2）；`_IndexLike(3/4/5)` 抛 `Version part undefined`（A3）。
- 切片 start/stop 为 `__index__` 对象时与等价整数 `slice` 一致，覆盖正范围、混合 int/`__index__`、None 缺省起止、正/负 step、单元素标量（A7）；负 start/stop 抛 `Version index cannot be negative`（A2）。
- `_IntOnly` 用作直接下标与切片 start/stop 抛 `TypeError`（A8）；str/float/`None` 等非索引类型用作直接下标与切片 start/stop（非 `None`）抛 `TypeError`，`bool` 下标仍视作 int、`None` 仅作切片缺省（A9）。

## 行为核验（本地真实执行）

除静态阅读差异外，另以 `PYTHONPATH=src` 直接执行断言脚本核验：`__index__` 直接下标与切片起止等价、`_IntOnly`/str/float/`None` 抛 `TypeError`、负直接下标与负切片起止抛 `IndexError("Version index cannot be negative")`、缺失版本部分抛 `IndexError("Version part undefined")`、`bool` 视作 int、负 step 保留——全部通过。

## 非阻塞观察（信息性）

- `__getitem__` 签名仍标注 `index: Union[int, slice]`，未把 `SupportsIndex` 纳入类型标注；实际运行接受实现 `__index__` 的对象。需求未要求修改类型标注，故不阻塞；docstring 已同步说明 `__index__` 下标/切片起止支持并新增 `:raises TypeError:` 说明。

## 快照

- `source_snapshot`：`e9f6d6c838b028073a913049876e0b0b84dfa02b871b111bae39d8f72b2f66cf`
- `test_snapshot`：`4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`
- `review_snapshot`：`09134472d9cd8ee7fbaf5574463a91fd8a93885e3de8736938d23ca19efcb15e`
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03` 经 `git archive HEAD` 后按 review 范围计算）
- 基线：git HEAD `59ce8b03`
