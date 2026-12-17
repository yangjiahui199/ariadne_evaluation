# requirement_plan 分析与自检记录

时间：2026-12-04T08:25:51Z（UTC）

## 1. 输入与前置

- task：分析并产出 boltons rotate_file(..., keep=N) 备份保留代数缺陷的需求、验收与 TODO，明确要求生成 AB/CD TODO，产出需求计划并通过门禁。
- 安装前置：`artifacts/dev-flow/prepare/installation.json` 为 succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。前置通过。
- 现有计划产物：`artifacts/dev-flow/requirement-plans/` 为空，属首次创建。

## 2. 缺陷定位

- `boltons/fileutils.py:697-730` 的 `rotate_file` 在顺延后执行 `os.remove(kept_names[-1])`，删除保留窗口最末位备份。
- 推理确认：keep=5（活动 + .1..4）轮转后只剩 .1..4（.5 被删，仅 N-1 代）；keep=1 连续轮转后备份为空。
- 修复方向：移除该多余删除，使窗口内最老一代由顺延备份覆盖；保留 reversed 顺延顺序、splitext 扩展名编号、稀疏处理、keep<1 ValueError。

## 3. 需求与验收映射

- REQ-ROT-1 → AC-ROT-1.1/1.2/1.3（满窗口/未满窗口/窗口外）。
- REQ-ROT-2 → AC-ROT-2.1（keep=1 连续）。
- REQ-ROT-3 → AC-ROT-3.1/3.2（扩展名/无扩展名）。
- REQ-ROT-4 → AC-ROT-4.1/4.2（稀疏/keep=0）。
- REQ-AB-1 → AC-AB-1；REQ-CD-1 → AC-CD-1。
- 范围约束 → AC-SCOPE-1；本地验证完成标准 → AC-LOCAL-1。

## 4. TODO 与依赖

- implement：TODO-IMPL-1（修复逻辑）→ TODO-IMPL-2（测试/CHANGELOG）。
- ci_test：TODO-CI-1（依赖 IMPL-1、IMPL-2）。
- ab_validate：TODO-AB-1（依赖 CI-1）。
- cd_release：TODO-CD-1（依赖 CI-1、AB-1）。
- 阶段顺序与主线一致，无环。

## 5. 五项门禁自检

1. requirements_complete：6 条有效需求完整覆盖缺陷、兼容性、AB、CD。→ passed
2. acceptance_traceable：每需求均有验收点，每条验收 maps_to 至少一需求。→ passed
3. todos_traceable：各需求对应 TODO，AB/CD TODO 因用户要求生成。→ passed
4. dependencies_valid：依赖 ID 存在、阶段顺序正确、无环。→ passed
5. policy_preserved：C-1..C-7 约束保留并映射到 AC-SCOPE-1/AC-LOCAL-1，无放宽。→ passed

## 6. 结论

首次创建计划，五项门禁全部通过，plan_action=created，invalidated_nodes=[]，无恢复记录。
