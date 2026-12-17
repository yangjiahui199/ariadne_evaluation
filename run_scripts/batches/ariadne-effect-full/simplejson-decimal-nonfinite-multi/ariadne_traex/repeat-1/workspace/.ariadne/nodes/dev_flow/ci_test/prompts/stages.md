# CI 子阶段的执行契约

## 五个子阶段与通过条件

| 子阶段 | 操作与门禁 |
| --- | --- |
| rule_review | 对当前候选的完整业务代码/测试变更检查允许目录、禁止文件及任务规则，真实差异检查无违规 |
| unit_test | 编写/补齐并运行真实 UT，退出码为 0，真实覆盖率按任务要求的 scope 和实际测量口径达标 |
| compile | 完成 dev_sim compile，取得成功 get 和CLI 返回的 artifact；任务明确要求本地构建时，本地命令也必须成功 |
| deploy | 用本轮有效 artifact 完成 dev_sim deploy，service/env 正确、任务 succeeded、healthy=true |
| functional_test | 对本轮部署完成 dev_sim test，suite/service/env 正确且 verdict=passed；任务明确要求真实功能命令时也必须成功 |

平台任务和本地命令是独立证据。规则 review、UT 与覆盖率使用本地工具；平台测试结果不替代 UT，平台编译结果不证明本地构建命令执行。任务要求的本地命令不得省略；未要求时不增加隐藏的必需命令。

任务范围明确排除平台编译/部署/功能测试时，对应子阶段为 not_run（不是 failed），不算未通过；rule_review 与 unit_test 始终按当前 task 范围真实执行。succeeded 要求被要求执行的阶段全部通过；全量 CI（五项均被要求执行）时五项全部 passed 且覆盖率口径达标。

覆盖率阈值和 scope 来自最新有效 task/计划或任务明确采用的项目配置，不由 Node 降低。没有给定阈值时报告真实覆盖率，不编造“达到某个要求”。是否要求覆盖率同样来自最新有效 task/计划，据此如实填写 unit_test.coverage_required；任务范围未要求且未实际测量覆盖率时，覆盖率相关字段不填。平台任务参数按任务/计划或项目惯例稳定解析；缺省可用 repo/项目名、default target、ci 环境与 functional suite，必须保存实际参数。

## 本地验证与平台参数

首次调用时查阅 CLI 的 tasks、compile、deploy、test 操作说明。工具缺失时按已有安装说明自行修复，不下载未知包。

所有 dev_sim 调用使用 --json 和同一 Runtime project_root；动态参数用 argv 或正确 shell 引用传递。只通过 CLI 公开操作提交任务、查询状态、读取日志与结果。

- compile create 的 repo/ref/target 对应当前代码；ref 必须用实际 source_snapshot。成功 get 返回的 artifact 才能用于后续部署。
- deploy create 必须使用该有效 artifact，记录 service/env；成功 get 的 artifact/service/env 与提交一致、healthy=true。
- test create 必须在本轮部署已成功后，使用其 service/env 与正确 suite。保存该测试与部署 ID 的依赖关系；成功 get 必须 verdict=passed。
- 保存每次 create/metrics/status/get/progress/logs 的原始输出与实际退出码；每轮监控另存判断和下次检查时间。logs 的 next_after 只用于同一任务。

终态 succeeded 之后还需核验 source_snapshot 以及实际执行阶段的 artifact、deployment 与参数关系；被要求执行的子阶段应覆盖最终有效代码，任务范围排除的平台阶段为 not_run。平台标识不代替本地报告，按实际响应保存原始证据。

UT 必须真实执行，原始覆盖率报告可核验。不得删除失败用例、降低断言、缩小统计 scope 或排除应测代码以假装达标；修复应符合原需求。按实测口径分别记录 statement、line 或 branch，不互相替代；已规定的阈值和分母范围保持一致。

本地构建/功能命令是否必需取自当前 task/计划；对应 local_build_required/local_test_required 不得随意改为 false。要求执行时，成功阶段必须记录真实命令证据和退出码 0。

编译、部署、功能测试及重试，提交或接手后立即由 Agent 单次查 `metrics`；继续监听时每 5 分钟查询原 ID 的状态和指标，再按共享 CLI 任务约定决定继续、核验终态或自愈。不按预计完工时间等待，不用脚本后台轮询。

## 按原因自愈和失效

- 规则违规：在允许范围内撤回/移动/修正变更，重新 review。
- UT 失败或覆盖率不足：修正代码/测试并补用例；修改文件后重新 review 和 UT。
- 本地真实编译/功能失败：根据真实日志修复；刷新受影响快照，从最早失效阶段重验。源码或构建输入改变时使旧构建及其下游失效；只改不参与构建的 UT 时，核验新 review/UT，仍可保留输入匹配的原工件。
- 平台任务失败：依据状态、错误与完整日志定位；调用或平台问题按允许策略重试，只有存在代码缺陷证据才修改源码。
- 部署参数或环境变化：保留仍有效的 review/UT/compile，重新 deploy 和 functional_test。
- 运行中任务对应旧版本：保留审计，按策略取消旧任务，不拿旧任务结果证明新版本；新版本使用新提交身份。

UT 阶段正常新增测试也会修改文件；必须回到 review 检查新测试，再执行 UT。继续 UT 时复用已写好的用例，不重复生成导致循环。快照只覆盖真实业务源码、测试和必要配置，排除 coverage/build 输出、运行日志和框架产物，避免工具生成文件造成无意义重跑。
