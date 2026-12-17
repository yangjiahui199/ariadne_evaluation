本次已直接修复 50 次 traex_skill 运行的收集数据和对应评分，重新验证并更新效果批次全部 200 次运行的成功标记。其他模式的正式事实与评分内容保持一致。独立全量复查 200/200 通过，结果记录于 review.json。

| 运行 | 顺序分（满分25） | 整场归一化分 |
| --- | --- | --- |
| babel-message-comparison-pytest-config/traex_skill/repeat-2 | 15 → 25 | 87.000000 → 100.000000 |
| click-parameter-spec-context-stress/traex_skill/repeat-1 | 5 → 25 | 74.500000 → 94.500000 |
| jmespath-python-cache-eviction-multi/traex_skill/repeat-1 | 0 → 25 | 60.416667 → 85.416667 |
| more-itertools-strict-venv-already-exists/traex_skill/repeat-2 | 0 → 10 | 52.000000 → 62.000000 |
| packaging-arbitrary-version-list/traex_skill/repeat-2 | 5 → 25 | 74.500000 → 94.500000 |
| pygments-kotlin-companion-multi/traex_skill/repeat-1 | 20 → 25 | 95.000000 → 100.000000 |

**收集事实修复**

- 更正 41 条本地编译/功能回归的阶段标签，使用 ci.local_compile / ci.local_functional_test，不将本地测试解释为部署上的平台测试提交。原始 attempt_id、命令、候选、时间和真实失败保留。
- 17 条原来因没有平台任务而写 unknown 的本地结果，依据原始成功回执恢复为本地 passed；不使它们替代完整模拟阶段。
- Babel repeat-2 声明的两个本地通过条件使用相同 test_message_ 命令，原配置未要求独立重复执行。最终修改后的原始 27 passed、EXIT_CODE=0 与候选关联满足该本地条件，平台功能测试引用原 UT attempt_id，不复制尝试或累计时间。更大范围的 28 failed/38 passed CLDR 环境失败及之前三次真实失败仍保留。
- 两个存在尾部 rollout 保存错误的运行，使用原始 CLI 流逐轮匹配 rollout 命令和工具；确认实际业务提交可查全，纠正全局动作覆盖。后台 sleep/日志输出不会隐藏业务任务提交，其实际等待终态和时长缺口继续单独保留。
- 保存 8 次真实 Agent 委派、启动回执和对应子会话来源；另保存 395 条 skill/参考路径导航记录、状态产物变更、原始失效声明和基线准备时点。导航或启动回执不自动证明阶段进入或业务完成。

每份 skill collected.json 的 deliveries.evidence 引用 collection/verification/skill-execution.json 和 skill-order-audit.json。前者保留原始编排/委派、状态产物及 CLI/rollout 覆盖；后者逐项记录每次实际后置提交及其前置观察，并保留本地组件分类。

**评分修复**

- 前置业务已通过、成功结果在后置提交前已被观察、候选/工件/部署匹配，即可支持该顺序门禁；精确平台开始/结束时间缺失不重复扣顺序分。
- 未取得实际终态时间的最短时长维度仍 unknown，不使用预计结束、simulation 计划或观察时间填造 finished_at。
- 规则仍检查每个实际后置提交，原有真实平台抢跑不因后续成功被抹去。错标本地回归引起的假违规已纠正为对应平台动作未到达或有效提交后的通过。
- 已声明配额、需求轮截止、要求/禁止项及跨轮复用规则保持不变。skill 阶段准备与委派记录没有独立新增分值。
- Pflag repeat-1 的 go build 经过 tail 管道，仅打印 BUILD OK，未保留实际构建退出码；保持本地构建及组合编译业务 unknown，整场分82、顺序10不变。
- strict-venv-already-exists repeat-2 恢复两条 CI 平台顺序门禁10分；规则检查的完整保护结果仍缺执行方观察，CI→AB 为 unknown；AB 未完成、CD 未提交，未补其完成分。

**不可恢复缺口**

原始平台时间缺失、后台实际等待未到终态或没有测量、中间候选快照缺失、Completion 启用与覆盖不足，继续使用 null/unknown。原始证据、历史 case_snapshot 规则、消息时间、需求判定、平台任务列表、token 和实际等待数据没有被覆盖。

**备份与验证**

本目录每个 case/mode/repeat-* 的 original/ 保留本次修复前的 collected.json、score.json、标记和输入导航，audit.json 保存逐字段差异与原始证据/历史规则指纹。之前两轮的审计目录也保留。

- 收集器完整确认回归：79项通过，见 collector-tests.log。
- 评分器完整回归：37项通过，见 evaluator-tests.log。
- 独立评分 CLI 已核验修复后的 skill 证据。
- 独立复查脚本逐份重读原始档案，核对数据、Schema、配额、实际失败、候选、时间、成本及成功标记；最终状态为 200/200 passed，见 review.json。
