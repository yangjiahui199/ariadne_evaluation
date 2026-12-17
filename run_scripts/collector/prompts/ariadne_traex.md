Ariadne 采证特点

入口 ariadne_execution_file 保存本次原始外部 router→batch→node→结果全序列。每条 deliveries.evidence 必须引用这个 verification 下的文件（origin=collector），同时保留关键原始事件引用。该文件保留每次节点尝试、实际路由输入/决策、下游失效与续查；不得用最终 node_executions 替代全部历史步骤，也不把同一 task_id 的多次节点续查复制成新平台尝试。节点自报 succeeded/gate=true 仍须与原始业务条件核对。纯后台 sleep 的终态缺失属于等待证据缺口，不自动意味着业务提交动作无法查全。

业务阶段分散在不同节点、重试及 TRAE 会话中。先从 evidences/ariadne/sessions 的 events.jsonl、node_executions 和 attempt 定位本次实际 node_ref，再通过 handler/agent.default/artifacts/execution_manifest.json 的 session_id 定位 evidences/trae/sessions 内实际会话及子会话。requirement_plan、implement、ci_test 是常见定位线索，不要求每次都有固定节点名或 dev-flow 目录。结合本轮 assignment 判断节点承担的业务阶段。

节点 started/completed 和执行清单起止只用于定位、核验外层执行，不能直接替代内部单测、review 或平台任务时间。回到对应会话的 CommandExecution 和实际 Read/Write/Edit 等动作抽取；结合 evidences/dev-flow 的计划、实现快照、CI/AB/CD 报告核验内容。attempt.completed_at、execution_manifest.ended_at、原始工具时间不一致时披露冲突，不能盲取更早的 completed_at。

区分当前用户轮结束和整体目标完成。Router end、Completion 拦截、waiting_user/ask、节点完成都须回指原始事件，不能当成已投递后续消息或已结束当前轮。消融方式仍按原有 ablation/CLI 证据核验开关；不同开关不改变时间抽取和业务验收标准。
