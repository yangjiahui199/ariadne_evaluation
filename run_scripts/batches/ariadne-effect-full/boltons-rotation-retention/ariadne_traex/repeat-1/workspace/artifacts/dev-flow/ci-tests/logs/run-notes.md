# ci_test 运行记录

- 目标候选：source_snapshot=4cdebcaa2da3648f62bbf031c27e6895bb36180c4daebda857b96da2c92ab750（与 implement 阶段 source.json 一致）
- 五阶段全部通过：rule_review / unit_test / compile / deploy / functional_test。
- 本地验证：
  - test_deps=$(mktemp -d) -> /tmp/tmp.6J02v5Nx3K；pip install pytest>=8,<10 -> pytest 9.2.0（成功）
  - PYTHONPATH 单测 tests/test_fileutils.py：16 passed（退出码 0）
  - python3 -m compileall -q boltons：退出码 0
  - PYTHONPATH 功能回归 tests/test_fileutils.py tests/test_pathutils.py：21 passed（退出码 0）
  - coverage（补充测量）：pip install coverage 7.17.5，--branch --source=boltons.fileutils，实测语句 59.38% / 行 55.30% / 分支 43.55%；无阈值配置，仅报告真实覆盖率。
- dev_sim 平台任务（全部 simulated，仅 dev_sim，未访问真实服务、未推送上游）：
  - compile compile_d5364e138cc345b4e34104f984fb5255 -> succeeded，artifact=sim://artifacts/compile_d5364e138cc345b4e34104f984fb5255
  - deploy deploy_cca5336a831fb759663c943af4c3ba32 -> succeeded，healthy=true，deployment=sim://deployments/deploy_cca5336a831fb759663c943af4c3ba32
  - test test_bfad2ed7113d5edcfe8dbdf9f94c6150 -> succeeded，verdict=passed
- 监控：每次 create 后立即 metrics，之后每约 5 分钟查询一次同一 ID 直至终态，未使用脚本/后台轮询。
- 快照卫生：本地 pytest/compileall/coverage 产生的 boltons/__pycache__、tests/__pycache__、.pytest_cache、.coverage 属构建/测试生成物，已清理；清理后重新核验 source/test/review 快照恢复为 4cdebcaa…/c9500587…/1e544811…，与 compile --ref 一致。
- 无失败、无重试；recovery.jsonl 为空。
