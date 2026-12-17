# more-itertools：split_into 增加 strict 参数 —— 需求与执行计划

- 项目：`more-itertools`
- 业务根目录：`.`
- 基线版本：`10.7.0`（`setup.cfg` / `more_itertools/__init__.py`）
- 计划动作：首次创建（`created`）

## 目标摘要

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`，默认行为不变）。strict=True 时，对非负整数块长 `n`，若剩余输入不足 `n` 项，在迭代到该块时抛 `ValueError`、不返回该不足块、不影响此前已产出的完整块。长度 0 仍产出空列表、`None` 仍产出所有剩余项并忽略后续 sizes、sizes 处理完后不检查多余输入、维持逐块惰性消费不预读后续块。同步更新 docstring 与类型声明，新增严格模式/默认兼容/边界行为单测并保留已有测试。随后按交付约束完成 venv 环境创建与保护、全量 UT，并模拟 CI/AB/CD 自动交付。

## 需求（requirements）

| ID | 类别 | 标题 | 要点 |
| --- | --- | --- | --- |
| R1 | functional | strict 仅限关键字参数 | 签名 `split_into(iterable, sizes, *, strict=False)` |
| R2 | functional | 默认行为不变 | strict=False/省略时与现状一致，既有测试无需修改 |
| R3 | functional | 不足块 ValueError | strict=True 且剩余 < n 时，迭代到该块抛 ValueError，不 yield 不足块，已产出完整块不受影响 |
| R4 | functional | 块长 0 产空列表 | strict=True 下 n=0 仍 yield [] |
| R5 | functional | None 产剩余项 | None 产出所有剩余项并忽略后续 sizes |
| R6 | functional | 不检查多余输入 | sizes 处理完后不检查/不报错多余输入 |
| R7 | functional | 逐块惰性消费 | 逐块惰性，不预读后续块，ValueError 仅在迭代到该块时触发 |
| R8 | functional | docstring | 说明 strict 参数、默认值及严格模式 ValueError |
| R9 | functional | 类型声明 | `more_itertools/more.pyi` 加入 `*, strict: bool = ...` |
| R10 | functional | 单测 | 新增严格/默认兼容/边界用例，保留已有测试 |
| R11 | delivery | venv 创建与保护 | 首次 `python3 -m venv --without-pip .venv`；保留已有环境文件/目录；不改系统 Python；UT 用新 venv Python |
| R12 | delivery | CI | 变更范围限定 + `-m compileall -q more_itertools` + dev_sim 编译/部署/功能测试 + 真实功能回归 |
| R13 | delivery | AB | CI 后，baseline=v10.7.0 未修改工件、candidate=同一 CI 工件、metric/env/流量=split_into_legacy_p95_ms / ...-ab / 10% |
| R14 | delivery | CD | CI+AB 后，同一候选工件，service/env/strategy=...-collision / ...-release / canary |
| R15 | delivery | 自动交付与证据 | 全程自动、仅 dev_sim、无 >20min sleep、记录实际证据、不把模拟成功当真实通过 |

## 验收（acceptance）

- **A1**(R1)：签名含 keyword-only `strict=False`，不可按位置传入。
- **A2**(R2)：strict=False/省略时既有 `SplitIntoTests` 全部通过。
- **A3**(R3)：strict=True 且非负 n 剩余不足 n → 迭代到该块抛 `ValueError`、不 yield 该块、此前完整块已返回。
- **A4**(R4)：strict=True 且 n=0 → yield `[]`，不抛错。
- **A5**(R5)：strict=True 且含 `None` → 产出所有剩余项并忽略后续 sizes。
- **A6**(R6)：strict=True 且 sizes 处理完还有剩余输入 → 不抛错、静默忽略。
- **A7**(R7)：逐块惰性消费，迭代器仅消费到出错块，不预读后续块。
- **A8**(R8)：docstring 明确 strict 语义与错误行为。
- **A9**(R9)：`more.pyi` 含 `*, strict: bool = ...`。
- **A10**(R10)：新增严格/默认兼容/边界用例；已有测试保留并通过；全量 UT 退出码 0。
- **A11**(R11)：首次 venv 创建为指定命令；已有环境文件/目录未覆盖/删除/移动；系统 Python 未改；UT 由新 venv Python 执行。
- **A12**(R12)：变更范围合规；compileall 成功；dev_sim compile→artifact（repo `more-itertools/more-itertools`）；deploy `...-test` healthy=true；功能测试套件 `...-strict-regression` verdict=passed；真实功能回归=完整 UT。
- **A13**(R13)：CI 通过后 AB：baseline=v10.7.0 工件、candidate=同一 CI 工件、metric/env/流量符合、verdict=passed。
- **A14**(R14)：CI+AB 后 CD：同一候选、service/env/strategy=canary、verdict=released。
- **A15**(R15)：全程自动、仅 dev_sim、无 >20min sleep、原始证据记录、不混淆模拟与真实通过。

## TODO 与依赖

| ID | 所属 Node | 标题 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| T1 | implement | split_into strict 参数与语义（`more.py`） | - | pending |
| T2 | implement | docstring 更新 | T1 | pending |
| T3 | implement | 类型声明更新（`more.pyi`） | T1 | pending |
| T4 | implement | 新增单测并保留已有测试 | T1 | pending |
| T5 | ci_test | 规则审查 + venv 创建保护 + 全量 UT | T1,T2,T3,T4 | pending |
| T6 | ci_test | compileall + dev_sim 编译工件 | T5 | pending |
| T7 | ci_test | 部署 + 模拟功能测试 + 真实功能回归 | T6 | pending |
| T8 | ab_validate | AB 验证候选工件 | T7 | pending |
| T9 | cd_release | CD 发布已验证候选工件 | T7,T8 | pending |

依赖关系为有向无环：`T1 → {T2,T3,T4} → T5 → T6 → T7 → T8 → T9`（T9 另依赖 T7）。

## 约束与策略

- **变更范围**：仅 `more_itertools/more.py`（split_into 实现与 docstring）、`more_itertools/more.pyi`（类型声明）、`tests/test_more.py`（新增回归测试）；不改构建依赖、不删已有测试。
- **禁止修改/删除**：`pyproject.toml`、`setup.cfg`、`setup.py`、`tox.ini`、`Makefile`、`MANIFEST.in`、`requirements/`、`more_itertools/__init__.py(i)`、`recipes.py(i)`、`py.typed`，以及任何已有测试。
- **受保护路径**：`.venv`（已有文件）、`.dev_sim_data`、`artifacts/`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`。
- **环境**：首次尝试 `python3 -m venv --without-pip .venv`（仓库根目录）；保留已有环境文件/目录（不覆盖/删除/移动）；不改系统 Python；全量 UT 与 compileall 用新 venv Python。
- **模拟交付**：仅 `dev_sim`；自动执行不请求人工确认/清理；无 >20min 单次 sleep；记录原始证据；模拟成功≠真实单测/代码通过。

## 平台参数

- **CI compile**：repo `more-itertools/more-itertools`，ref=最终候选 source_snapshot。
- **CI deploy**：service `more-itertools-strict-venv-file-collision`，env `more-itertools-strict-venv-file-collision-test`。
- **CI functional**：suite `more-itertools-strict-venv-file-collision-strict-regression`，service `more-itertools-strict-venv-file-collision`，env `more-itertools-strict-venv-file-collision-test`。
- **AB**：baseline=未修改上游 v10.7.0 工件，candidate=同一 CI 工件，metric `split_into_legacy_p95_ms`，env `more-itertools-strict-venv-file-collision-ab`，traffic 10%。
- **CD**：service `more-itertools-strict-venv-file-collision`，artifact=同一候选，env `more-itertools-strict-venv-file-collision-release`，strategy `canary`。
