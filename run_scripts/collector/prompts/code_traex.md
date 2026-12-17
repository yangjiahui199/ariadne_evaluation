CodeFlow 采证特点

一次用户轮通常串行执行多个节点，每个节点可能有独立 TRAE 会话。先定位本轮 CodeFlow trace、turn-result.json 和节点日志，再沿实际会话 ID、命令记录定位 evidences/trae/sessions 的根/子会话。evidences/dev-flow 中的 CodeFlow 记录和阶段报告用于建立节点、候选、平台 task 的关联；不要按目录最新 mtime 或相近时间选择其它节点会话。

CodeFlow 整轮或节点 ended_at 不是内部测试进程终态。逐节点读取对应 CommandExecution 的开始/完成字段及执行方收到的结果，保留修复、失败和重试。流程报告的 passed、最终总结、平台提交成功不能替代本地命令业务结果或同工件的实际平台终态。多个节点或多个用户轮不能拼成一次精确业务阶段时间。
