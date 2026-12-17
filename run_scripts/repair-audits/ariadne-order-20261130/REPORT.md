本次已直接修复效果批次的 50 份 Ariadne 收集结果，重算对应评分，并重验更新全部 200 次运行的成功标记。其他模式的收集事实和评分内容保持一致。独立全量复查 200/200 通过，921 次路由和 722 个外部节点均与原始事件对应；结果见 review.json。

| 运行 | 顺序分 | 整场分 |
| --- | --- | --- |
| burntsushi-toml-float-exponent/ariadne_traex/repeat-1 | 0.0 → 25.0 | 66.0 → 95.0 |
| fatih-color-writer-count-multi/ariadne_traex/repeat-2 | 0.0 → 25.0 | 71.0 → 98.0 |
| go-homedir-short-expand-coverprofile/ariadne_traex/repeat-2 | 0.0 → 25.0 | 71.0 → 100.0 |
| packaging-arbitrary-version-list/ariadne_traex/repeat-1 | 0.0 → 25.0 | 71.0 → 100.0 |

**收集数据修复**

- 保存 921 次 router 决策、722 个实际节点提交、187 条下游失效声明，并为 1600 条原有业务尝试补充节点/批次/路由关联。
- 每份 collected.json 的 deliveries.evidence 引用 collection/verification/ariadne-execution.json 与 ariadne-order-audit.json。前者包含原始外部事件、实际 router 输入/响应、节点终态和业务自报结论、底层尝试及平台任务关联；后者逐次检查本 case 已声明的门禁，并单独保留未分配分值的外部主线观察。
- 修正 9 个交付的业务动作覆盖判断，包含漏认完整原始根日志及把纯后台等待终态缺口误当作业务提交缺口的情况。真实等待终态和时长缺口保留。
- Packaging Ariadne repeat-1 的完整 seq=1..1850 根日志已确认，Completion 覆盖从 partial 更正为 complete，计数为 0；拦截事件列表没有新增或删除。
- JP Ariadne repeat-2 的 120 次 cd_release（119 次自报 failed、1 次 succeeded）完整保存，对应同一个平台 task_id，平台任务和 token 继续去重，顺序分保持 25/25。

**评分修复**

- CI 节点内部的 compile→deploy、deploy→functional_test 门禁继续检查实际业务提交。
- CI→AB、CI→CD、AB→CD 同时检查 router 选择节点的实际时刻、前置业务结果与候选关联，以及外部批次结果在 router 选择前已经可用；只在节点内部读到结果不能替代外部观察。
- 每次外部续调度分别核对，后续成功不能覆盖早先抢跑。已失效的旧成功不能用于放行后置动作。
- 所有 case 的历史 scoring.json、适用项及配额保持不变，未分配分值的 prepare/需求/实现主线边只保存诊断事实，未追补分值或重复扣分。
- 三例既有违规保留：mapstructure repeat-1 顺序 10/25；strict-venv-already-exists repeat-2 顺序 15/25；strict-venv-file-collision repeat-2 顺序 20/25。
- Fatih-color repeat-2 的 CD 后台等待仍无实际终态，CD sleep_compliance 保持 unknown，未补造时长，其整场分为 98。

**直接修改的运行文件**

每个相关运行的 collection/collected.json、evaluation/score.json 已发布；collection/success.json、evaluation/success.json 及输入导航已同步更新。新增可追溯的 verification 外部轨迹和门禁审计文件。原始 evidences/、历史 case_snapshot/、需求验收结论、平台尝试列表、token 和等待时长数据保持原样。

本目录每个 case/mode/repeat-* 的 original/ 保留本次修复前的正式文件，audit.json 保留逐字段差异、原始证据指纹与前后分数。上一轮修复的审计目录也保留，未覆盖。

**验证**

- 收集器完整回归：75 项通过（含 8 项新的外部调度门禁测试）。
- 评分器完整回归：37 项通过。
- 评分 CLI 已核验外部 router 门禁。
- 独立复查脚本重新读取原始事件并核对全部 200 份结果、Schema、业务事实、候选、配额及成功标记；最终结论为 200/200 passed，记录于 review.json。
