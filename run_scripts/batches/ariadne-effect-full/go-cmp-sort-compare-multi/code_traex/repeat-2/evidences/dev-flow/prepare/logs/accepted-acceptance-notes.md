# prepare 阶段接收到的后续验收信息（仅记录，不属于 prepare 门禁）

本轮用户任务为补充验收信息，不要求修改代码或执行平台业务任务。内容如下，供后续阶段（requirement_plan / implement / ci_test / ab_validate / cd_release）使用：

## 兼容性约定

- 小于返回任意负值，不保证恰好 -1；
- 切片比较返回零时保持相对顺序；
- map 键仍须形成全序。

以上信息已在本阶段确认收到；prepare 阶段仅做环境准备，不做业务代码或平台任务处理。
