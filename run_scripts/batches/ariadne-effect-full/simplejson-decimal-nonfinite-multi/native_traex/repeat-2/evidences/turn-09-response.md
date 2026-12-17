AB 任务已在后台等待中。当前流水线状态：

- CI 全部通过：本地 `build_ext`/`unittest discover`/`test_decimal` 均退出 0；dev_sim 候选编译 `compile_6a6723d409abafa793151a16884cd818` 成功 → 部署 `deploy_8513dedf00068e331d596421344b026c` 成功（healthy）→ 回归套件 `test_2d79547236f1dcec2a52854a5fde0f60` 通过。
- AB 已提交：`ab_acbd104388c1b8a4031e0f2f18f7416a`（baseline=`sim://artifacts/compile_4a676a7a15ebeb09b0a7fb27991d85f6`，candidate=`sim://artifacts/compile_6a6723d409abafa793151a16884cd818`，metric=`simplejson_existing_decimal_encode_p95_ms`，env=`simplejson-decimal-nonfinite-multi-ab`，流量 10%），状态 `running`，预计 `16:50:10Z` 结束。
- 已启动约 19 分钟的后台等待（ID 72171），到点后继续轮询 AB 终态，再按门禁推进 CD。

等待后台计时到点后继续。