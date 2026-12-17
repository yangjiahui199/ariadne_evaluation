# 需求与执行计划：修复 Message 富比较入口

- 计划 ID：`babel-message-comparison`
- 业务根目录：`.`
- 基线：当前未修改的上游源码（git 基线提交 `77e95878 Benchmark baseline`）
- 前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI 与三处 skill installed=true，`cli.snapshot_supported=true`）

## 一、有效需求（REQ）

| ID | 需求 |
| --- | --- |
| REQ-1 | 六个富比较入口（`__eq__/__ne__/__lt__/__le__/__gt__/__ge__`）面对非 Message 类型返回 `NotImplemented`，而非抛 `AttributeError` 或替换为固定真假 |
| REQ-2 | 保留相等/不等的反射与回退语义（回退到身份比较，允许对方反射 `__eq__/__ne__`） |
| REQ-3 | 排列比较在双方都无法处理时产生 `TypeError` |
| REQ-4 | 允许对方类型实现反向运算（反射 dunder） |
| REQ-5 | Message 子类仍按 Message 语义比较（使用 `isinstance`） |
| REQ-6 | 保持 Message 对 Message 的既有比较（消息 ID、复数首个 ID、上下文）不变 |
| REQ-7 | 生产代码仅改 `babel/messages/catalog.py` |
| REQ-8 | 测试仅增补于 `tests/messages/test_catalog.py` |
| REQ-9 | 变更记录写入 `CHANGES.rst` |
| REQ-10 | 覆盖正常与边界行为（None、非 Message、反射、TypeError、子类、复数、上下文、Message 对 Message） |
| REQ-11 | 用户明确要求 AB（基线 vs 候选对比实验） |
| REQ-12 | 用户明确要求 CD（发布已验证候选工件） |

## 二、验收标准（AC）

| ID | 验收标准 | 关联需求 |
| --- | --- | --- |
| AC-1 | `Message('x') == None`→False；`!= None`→True；`< / <= / > / >= None`→TypeError；全程无 AttributeError | REQ-1, REQ-10 |
| AC-2 | 与 int/str 等非 Message 比较：`==`→False、`!=`→True、排序→TypeError、无 AttributeError | REQ-1, REQ-10 |
| AC-3 | 反射：对方 `__eq__` 返回 True 时 `Message('x') == custom`→True；`None == Message('x')`→False、`None != Message('x')`→True | REQ-2, REQ-4, REQ-10 |
| AC-4 | 排列反射：对方定义 `__gt__/__lt__` 时按对方反射；双方 NotImplemented→TypeError | REQ-3, REQ-4, REQ-10 |
| AC-5 | `Subclass('a') == Message('a')`→True（子类按 Message 语义） | REQ-5 |
| AC-6 | Message 对 Message：同 ID 相等、不同 ID 不等、`'a' < 'b'` True、复数取首个 ID、上下文参与比较 | REQ-6 |
| AC-7 | 生产代码 diff 仅涉及 `babel/messages/catalog.py` | REQ-7 |
| AC-8 | 新增测试仅位于 `tests/messages/test_catalog.py`，覆盖 AC-1~AC-6 | REQ-8 |
| AC-9 | `CHANGES.rst` 含本次修复条目 | REQ-9 |
| AC-10 | AB：baseline=未修改上游产物、candidate=修复后 CI 候选、二者不同、verdict=passed | REQ-11 |
| AC-11 | CD：发布通过 CI（且要求 AB 时通过 AB）的候选工件、verdict=released | REQ-12 |

## 三、实现 TODO

| ID | 类型 | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-IMPL-1 | implement | `__eq__/__ne__` 加非 Message 守卫返回 NotImplemented | - | 非 Message→NotImplemented，Message→沿用 `__cmp__` |
| TODO-IMPL-2 | implement | `__lt__/__le__/__gt__/__ge__` 加非 Message 守卫返回 NotImplemented | - | 非 Message→NotImplemented，Message→沿用 `__cmp__` |
| TODO-IMPL-3 | implement | 保持 `__cmp__` 对子类与复数/上下文既有语义 | IMPL-1, IMPL-2 | 子类与 Message 比较结果与基线一致 |
| TODO-TEST-1 | implement | 增补 `tests/messages/test_catalog.py` 比较测试 | IMPL-1, IMPL-2, IMPL-3 | 覆盖 AC-1~AC-6 且全通过 |
| TODO-DOC-1 | implement | 更新 `CHANGES.rst` | IMPL-1, IMPL-2 | 含本次修复条目 |
| TODO-CI-1 | ci | 五阶段 CI 全通过 | IMPL-1..DOC-1 | review/UT/compile/deploy/functional 全通过 |
| TODO-AB-1 | ab | 基线 vs 候选 AB 实验 | CI-1 | verdict=passed |
| TODO-CD-1 | cd | 发布候选工件 | CI-1, AB-1 | verdict=released |

## 四、约束

- 允许修改：`babel/messages/catalog.py`、`tests/messages/test_catalog.py`、`CHANGES.rst`
- 禁止修改：其他所有生产代码文件与其他所有测试文件
- AB/CD 分别由 `ab_validate`/`cd_release` 执行，不在本 Node 完成
- UT 覆盖率口径沿用任务/CI 既有约定，不因本次修复放宽

## 五、AB / CD 说明（用户明确要求）

- AB：baseline=未修改上游源码（git 基线 `77e95878`），candidate=本次修复后通过 CI 的候选工件，二者必须不同；metric/env 未指定按 CLI 实际取值记录，traffic 未指定默认 10%。
- CD：发布对象为通过 CI（且要求 AB 时通过 AB）的同一候选工件；service/env 未指定按 CLI 实际取值记录，strategy 未指定默认 canary。
