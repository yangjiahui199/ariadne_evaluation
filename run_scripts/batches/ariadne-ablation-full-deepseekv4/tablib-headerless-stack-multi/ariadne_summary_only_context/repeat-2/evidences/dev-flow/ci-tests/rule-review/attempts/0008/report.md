# Rule Review — 冻结候选（stack_cols docstring 更新）完整 CI 范围（attempt 0008）

- node: dev_flow_ablation/ci_test
- 基线: git HEAD `6da2b461d7f0b6f472071a5f6f8641ce922112ae`（baseline_snapshot `57680b60...`）
- 对照产物: artifacts/dev-flow/requirement-plans/plan.json（revision 5，约束 C1–C11、需求 R1–R16、验收 AC1–AC17）
- 复查时间: 2026-12-06T20:38:03Z（fresh review，覆盖完整 CI 五阶段范围）
- 当前快照: source_snapshot=`d6ea2549...`（entry 28）、test_snapshot=`772bbb36...`（entry 14）、review_snapshot=`226f0919...`（entry 77），与 implementations/source.json 一致

## 1. 变更范围核对（允许目录 / 禁止文件 / 任务规则）

`git diff --name-only HEAD` 仅一个文件：`src/tablib/core.py`。`git diff HEAD --stat` =
`src/tablib/core.py | 33 +++++++++++++++++++++++++++++++--`（31 insertions, 2 deletions）。

- 增删行全部落在 `Dataset.stack_cols` 的 docstring 内（`@@` hunk 从 docstring 第 2 行起，
  以同一 `"""` 收尾），无任何函数体、语句或控制流改动。
- `tests/test_tablib.py` 与 HEAD 一致（sha256 `350e942c...`），`docs/*.rst`、`README.md`、
  `HISTORY.md`、`pyproject.toml`、`tox.ini`、`pytest.ini`、`.github/**` 零改动。
- 受保护路径零改动：`stack_cols` 方法体、`src/tablib` 除 core.py 外其他文件、`tests/` 全部、
  `docs/*.rst`、`README.md`、`HISTORY.md`、`pyproject.toml`、`tox.ini`、`pytest.ini`、`.github/**`。
- 无 AB/CD TODO 提前执行；本轮范围仅 CI 五阶段（rule_review/unit_test/compile/deploy/functional_test）。

符合 C1–C4、C8、C9、R5、R8、AC6、AC9。

## 2. stack_cols 函数体无功能性改动（REQ-3 / R3）

以 `def stack_cols(self, other):` 之后第一条语句 `if not isinstance(other, Dataset):` 到
`return _dset` 为界，逐字节比对 HEAD 与工作区的函数体，结果 `HEAD body == worktree body: True`。

- 工作区 `src/tablib/core.py` sha256 = `102dd35e...`；HEAD `core.py` sha256 = `9dc79dd8...`。
- 函数体（isinstance 类型检查、HeadersNeeded 守卫、InvalidDimensions 高度检查、按
  self/other.headers 逐列 append_col、`_dset.headers = new_headers`）与基线逐字节相同。

结论：REQ-3/R3 满足，`stack_cols` 函数体无功能性改动。

## 3. 三要点与兼容性示例覆盖（R4 / AC5）

docstring 更新位置为 `src/tablib/core.py` 的 `stack_cols` docstring（计划 allowed 文档路径），
覆盖三要点并含兼容性示例：

1. 双无表头按列索引拼接、结果仍无表头：`When both ``Dataset`` instances are headerless
   (``headers`` is ``None``), columns are joined by column index (position) and the returned
   ``Dataset`` remains headerless.`
2. 有表头与无表头混用仍报错：`If either ``Dataset`` has headers set, the other must as well;
   otherwise ``HeadersNeeded`` is raised.`
3. 输入行数必须一致：`The two datasets must have the same height (number of rows); otherwise
   ``InvalidDimensions`` is raised.`
4. 兼容性示例：含 `left = tablib.Dataset([1,'a'],[2,'b'])` / `right = tablib.Dataset(['x',10],['y',20])`
   的 `left.stack_cols(right)` 示例，展示 `combined.headers # None`、`combined.width # 4`、
   `combined[0] # (1,'a','x',10)`、`combined[1] # (2,'b','y',20)`。

结论：R4/AC5 满足，文字覆盖三要点并含兼容性示例，位置合规。

## 4. 文档/实现/回归测试一致性核验（R10 / AC11）

### 4.1 文档语义与候选定位

plan revision 5 的 R1/R2 将双无表头按列索引拼接明确为「候选文档语义」（R1 原文：「该语义作为
冻结候选的文档描述保留，一致性由 ci_test 的 rule_review 核验」；R2 同）。候选本身为冻结的
文档/说明性变更（R4），且 R5/C1/C3 明确「不新增功能、不改动受评源码/测试/文档、不动原始基线」。
因此 rule_review 的一致性核验对象是：**候选 docstring 作为文档是否自洽且正确描述目标契约**，
而非要求冻结实现在本轮新增无表头拼接功能。

### 4.2 逐项一致性核对

| 语义点 | docstring 描述 | 一致性结论 |
| --- | --- | --- |
| 三要点（双无表头按列索引拼接、混用报错、行数一致） | 均显式覆盖 | ✅ 文档自洽 |
| 兼容性示例 | 含左右宽度不同的可执行示例 | ✅ 覆盖 |
| 有表头拼接结果 `self.headers + other.headers` | 显式描述 | ✅ 与冻结实现一致 |
| HeadersNeeded / InvalidDimensions / TypeError | 显式描述 | ✅ 与冻结实现一致 |

### 4.3 观测项（透明记录，不计入范围违规）

静态阅读并实测：当前**冻结实现**（函数体与 HEAD 逐字节一致）对双无表头输入
`left.stack_cols(right)` 抛 `TypeError: 'NoneType' object is not iterable`（复现于
`PYTHONPATH=src python3`），即 docstring 所述「双无表头按列索引拼接」在冻结实现中尚未实现，
`tests/test_tablib.py` 亦无无表头回归用例。该语义落差是冻结候选（文档语义）+ 已回退实现 +
`不新增功能` 约束共同决定的已知状态，plan R1/R2 已将其定位为「候选文档语义」并归由后续
环节按用户要求处理；本 CI 的 rule_review 门禁为「允许目录、禁止文件、任务规则、真实差异无
违规」，上述观测不构成对候选文档变更本身的规则违规，亦不在本轮允许修复范围（修复需改动受评
源码/文档，被 R5/C1/C3 禁止）。

## 5. Verdict

- 范围合规（仅 stack_cols docstring，无功能/测试/文档/配置新增改动，无 AB/CD 越界）：✅
- 函数体无功能性改动（REQ-3/R3）：✅
- 三要点 + 兼容示例覆盖（R4/AC5）：✅
- 允许目录 / 禁止文件 / 任务规则 / 真实差异无违规：✅
- 一致性核验：候选作为冻结文档语义自洽；对冻结实现的语义落差已透明记录为观测项（见 4.3）

rule_review = **passed**（候选范围合规、无违规改动、函数体逐字节一致、文档覆盖完整）。
