# requirement_plan 分析与门禁自检日志

时间：2026-12-05（首次创建）

## 1. 现状核验

- 已有产物：`artifacts/dev-flow/` 下仅有 `prepare/`，无 `requirement-plans/`，故为「首次创建」（plan_action=created）。
- prepare 前置：`installation.json` conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true —— 满足主线前置，无需返回 prepare_required。

## 2. 需求分析（现场运行证据，Python 3.11.2）

内置 range（目标语义）：
- `len(range(0, sys.maxsize+1, 1))` → OverflowError: Python int too large to convert to C ssize_t
- `hash(range(0, sys.maxsize+1, 1))` → 正常返回
- `range(0, sys.maxsize+1, 1) == 同参数` → True
- `{range(...): 1}` → 可用作字典键

当前 numeric_range（缺陷）：
- `len(numeric_range(0, N, 1))` → OverflowError（既有语义，需保留）
- `hash(...)` / `==` / 字典键 → 均 OverflowError（缺陷，需修复）

根因定位：`__eq__`（more.py:2379, 2380）与 `__hash__`（more.py:2414）调用 `len(self)`，而 `__len__` 返回任意精度 `self._len`，CPython 内置 `len()` 转 Py_ssize_t 时抛 OverflowError。

修复验证（模拟替换为 `self._len`）：
- `self._len` 为任意精度 int 且缓存（`numeric_range(0, N, 1)._len == N` 为 True）。
- 用 `self._len` 重写的 `__eq__`/`__hash__`：`==` 为 True，`hash == hash(range(0, N, 1))` 为 True，反向 `hash == hash(range(N, 0, -1))` 为 True。
- 哈希算法三态与内置 range 完全一致（`hash((0,None,None))==hash(range(0,0))`、单元素 `hash((1,start,None))`、多元素 `hash((len,start,step))`）。

## 3. 五项门禁自检

1. requirements_complete = passed：R1-R8 完整覆盖 task 全部要素。
2. acceptance_traceable = passed：A1-A9 均带 requirement_ids。
3. todos_traceable = passed：T1-T6 均带 requirement_ids/acceptance_ids/depends_on/done_criteria，且区分 implement/ci_test 阶段。
4. dependencies_valid = passed：T4←T1,T2,T3；T6←T1-T5；上游 prepare 已通过，无环。
5. policy_preserved = passed：AB/CD 未生成（用户未要求实验/发布）；变更范围受限；len() 语义与不遍历约束保留。

## 4. 结论

conclusion=succeeded，plan_action=created，invalidated_nodes=[]（首次创建无后续证据失效）。
