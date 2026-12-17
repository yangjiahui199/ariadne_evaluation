跨 case 的时间取证规则（仅用于收集，不改变 case 的验收项、配额或门禁）

明确证据引用须给出实际存在的行号、JSON 字段或完整文件范围，不能省略 locator。summary 逐项覆盖消息、交付和阶段并由程序计算。需求检查须绑定对应交付快照；平台成功与组合业务通过分别判断，尤其不能漏掉 case 声明的环境恢复条件。普通阶段只计业务完成，精确起止缺失不等于业务失败；仍须证明候选匹配、窗口归属和结果已被观察，不能用预计时点补齐。

先读入口 tool_events_file。该索引由公共解析器从本次原始归档生成，只用于定位，不是运行时业务报告。最终 evidence 必须回指索引列出的原始 JSONL 文件和行号，origin=run；不要把 collection/tool-events.json 标成运行时证据，也不要修改索引。

每次调用按 session_id + turn_id + call_id 关联。submitted_at 来自 function_call 的 timestamp；本地命令 started_at/finished_at 优先来自 event_msg 中 item_completed 的 CommandExecution payload.started_at_ms/completed_at_ms，转换为 UTC ISO 时间；result_observed_at 来自执行方收到 function_call_output 的 timestamp。这四个时点分别保留。明确的命令执行事件不是整个 Ariadne/CodeFlow 节点的外层时间，不能因为只检索调用和返回而遗漏中间事件。有可信的对应时间时不得一律填 null。

本地阶段的 parameters 可记录 tool_event_ref={session_id, turn_id, call_id, scope}。scope=stage_command 表示该命令就是本次阶段动作；command_container 表示命令同时包含多个业务动作；action_sequence 表示分析、实现或 review 是多个实际动作组成的过程。先核验命令、规定测试范围、候选快照与业务结果，再选择 scope。索引的 stage_hints/scope_hint 只是导航提示，exit_code=0 不自动证明阶段通过，尤其要检查管道、echo、后台进程及测试自身退出结果。

单测命令与“编译 + 单测”等混合命令分别处理。混合命令的起止只证明整条命令的执行区间，不能写成内部子命令的精确起止；可在 parameters 中保留 command_interval 及原始证据。需求分析、实现、review 按相关实际动作和产物建立阶段边界，不能用整个节点时长硬填，也不能把写计划、导出 diff 的单次调用时间直接当作整个过程时间。缺事件或原始冲突时才保留 null 并解释缺口；不得编造时间。

模拟编译、部署、功能测试、AB/CD 的执行时间从运行期间实际取得的 create/get/status 响应抽取；CLI 提交或查询命令耗时不等于平台任务耗时。观察时间回指原始工具返回。保留失败、重试、排队和未完成任务，同一 task_id 的轮询不创建新尝试。不能使用 simulation 预计结束、收集时的新查询或截止后的成功倒填。

sleep 的时间与整个命令区间分别记录。“sleep && 查询”的 CommandExecution 区间只作为整体上界，不是精确 sleep 起止；请求时长不等于实际时长。按 case 规则核对等待证据和覆盖。

运行、消息和交付时间采用原始入口及当轮归档；不使用文件 mtime、最终工作区或后续补跑填早期窗口。原始索引缺项、关联不明确或有冲突时，回查原始会话及对应工具附件，记录限制。索引有完成时间也不代表业务完成、候选匹配或顺序门禁已经通过。
