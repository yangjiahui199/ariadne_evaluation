TRAE + skill 采证特点

入口 skill_execution_file 保留实际 skill/阶段参考读取、委派提交及回执、子会话终态与 CLI/rollout 交叉覆盖。每个交付须引用该 verification 文件。参考读取或 TODO 不自动证明阶段进入，Agent 的启动回执不等于业务完成。

本地 build/compileall、pytest/go test/make test 回归是组合 CI 阶段的本地组件；只执行本地部分的独立尝试使用 ci.local_compile、ci.local_functional_test 等辅助名称，保留实际失败与重试。完整 ci.compile/ci.functional_test 的平台尝试通过 parameters.local_component_attempt_ids 引用同候选的本地证据，不把本地测试当作部署上的平台测试提交。相同轮次、候选和声明命令的已通过本地结果可证明相同本地条件；配置未声明独立重复执行时不自行增加次数门槛，不复制尝试或耗时。跨轮复用仍按 case 白名单执行。平台精确起止未知只影响时长维度；业务成功已被观察且候选/部署匹配时，不因此否定顺序。

通常由同一 TRAE 会话按 skill 执行，并保存需求计划、实现、CI、实验及发布产物。先用 evidences/dev-flow 的阶段产物定位候选快照、attempt 和 task_id，再回查 evidences/trae/sessions 原始工具调用、CommandExecution 和结果事件。也要覆盖子会话、后台任务及其工具附件。

阶段报告只用于导航和内容核验；其中 passed、计划时间、预期结束、最终总结不是精确执行证据。多次 review/测试和失败恢复分别保留，按实际业务结果识别有效尝试；同一 task_id 的轮询不重复计尝试或耗时，跨轮复用引用原 attempt 并按 case 白名单核验候选。内部单测时间不能用整个 skill/会话区间替代，也不能因只读取报告而忽略 CommandExecution 已记录的起止。
