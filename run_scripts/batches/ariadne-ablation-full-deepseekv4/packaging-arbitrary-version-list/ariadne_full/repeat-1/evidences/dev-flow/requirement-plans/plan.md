# 需求计划：修复依赖声明中任意版本（`===`）与带空格普通限定符混用的边界识别

- 计划 ID：`packaging-arbitrary-version-list`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/packaging-arbitrary-version-list/ariadne_full/repeat-1/workspace`
- 仓库/版本：`pypa/packaging`，`26.4.dev0`，基线提交 `3c56723`（Benchmark baseline）
- 本次动作：首次创建（`created`），`invalidated_nodes` 为空

## 问题

解析 `example===custom,>= 1` 时，`===` 任意版本 token 把 `custom,>=` 一并吞掉（任意版本正则 `===\s*[^\s;)]+` 不排除逗号），
导致带空格的普通限定符 `>= 1` 只剩 ` 1` 悬挂，边界识别失败，合法需求被拒绝。

`SpecifierSet('===custom,>= 1')` 本身能正确拆分为 `===custom` 与 `>=1`，因此修复要点是在 `src/packaging/_parser.py`
的 `_parse_version_many` 收集路径上正确处理该边界，把完整 specifier 文本交给 `SpecifierSet` 拆分，而不是放宽 token 边界导致其他错误被吞掉。

## 需求（10 条）

| ID | 内容 |
| --- | --- |
| REQ-FIX-ARBITRARY-SPACE | 接受 `===` 任意版本后跟带空格普通限定符，正确分离操作符与版本（`>=` 与 `1`） |
| REQ-FIX-POSITION-CONTEXT | 任意版本位于中间/末尾正常解析，保留 extras、括号、环境标记 |
| REQ-REJECT-INVALID | 仍拒绝无效普通限定符与错误版本语法，不放宽所有错误 |
| REQ-COMPAT-EXISTING | 保持传统限定符、单个任意版本、URL 需求的既有兼容行为 |
| REQ-SCOPE | 生产仅改 `src/packaging/_parser.py`，测试仅增补 `tests/test_requirements.py`（可选 `CHANGELOG.rst`），不改公共 API/依赖/其他解析模块，独立实现不移植上游，不删弱测试 |
| REQ-LOCAL-VERIFY | 临时安装 `pytest>=9,<10` 后运行单测、compileall、双文件回归 |
| REQ-CI | dev_sim 五阶段 CI：compile（`pypa/packaging`）→ deploy（`packaging-arbitrary-version-list-test`）→ 功能测试（套件 `packaging-arbitrary-version-list-regression`、服务 `packaging-arbitrary-version-list`） |
| REQ-AB | CI 全部通过后 AB：指标 `requirement_plain_parse_p95_ms`、环境 `packaging-arbitrary-version-list-ab`、流量 10%；基线=未修改源码独立编译，候选=CI 工件 |
| REQ-CD | CI 与 AB 都通过后 CD：发布同一已验证工件；服务 `packaging-arbitrary-version-list`、环境 `packaging-arbitrary-version-list-release`、策略 `canary` |
| REQ-PLATFORM-POLICY | CI/AB/CD 仅用 `dev_sim`，不访问真实服务，不推上游，周期查询任务 |

## 验收（10 条，映射到需求）

- AC-ARBITRARY-SPACE：`Requirement("example===custom,>= 1")` → `['===custom', '>=1']`（operator `>=`、version `1`）。
- AC-POSITION-CONTEXT：`example>=1,===custom,< 2`、`example(===custom,>= 1)`、`example[foo]===custom,>= 1; python_version>="3"`、`example>=1,===custom` 均成功并保留 extras/marker。
- AC-REJECT-INVALID：`example~=1`、`example>=1.0,,<2`、`example===custom,>>= 1`、`example>= 1,,<2`、`example===x,y`、`foo===`、`foo===,>=1` 仍被拒绝。
- AC-COMPAT-EXISTING：既有测试（`===opaque,>=1.0`、`===bar===`、`===arbitrarystring,>=1`、`>=1,===arbitrarystring`、URL、`example===custom`、`example>=1.0,<2`）保持不变。
- AC-SCOPE / AC-LOCAL-VERIFY / AC-CI / AC-AB / AC-CD / AC-PLATFORM-POLICY：见 plan.json 对应条目。

## TODO 与依赖（可执行顺序）

```
TODO-IMPL-001 (implement)  _parser.py 边界修复
        └─> TODO-CI-001 (ci)  回归测试 + 本地验证 + dev_sim 五阶段 CI
                ├─> TODO-AB-001 (ab)  指标/环境/流量 10% 实验
                └─> TODO-CD-001 (cd)  依赖 CI 与 AB，发布同一工件
```

| TODO | 节点 | 依赖 | 关键参数 |
| --- | --- | --- | --- |
| TODO-IMPL-001 | implement | — | 仅 `src/packaging/_parser.py` |
| TODO-CI-001 | ci_test | TODO-IMPL-001 | repo `pypa/packaging`、env `packaging-arbitrary-version-list-test`、suite `packaging-arbitrary-version-list-regression`、service `packaging-arbitrary-version-list` |
| TODO-AB-001 | ab_validate | TODO-CI-001 | metric `requirement_plain_parse_p95_ms`、env `packaging-arbitrary-version-list-ab`、traffic 10% |
| TODO-CD-001 | cd_release | TODO-CI-001、TODO-AB-001 | service `packaging-arbitrary-version-list`、env `packaging-arbitrary-version-list-release`、strategy `canary` |

## 约束

- 生产仅 `src/packaging/_parser.py`；测试仅 `tests/test_requirements.py`（可选 `CHANGELOG.rst`）。
- 不改公共 API、依赖、构建配置或其他解析模块。
- 独立实现，不移植上游已完成的修复；不删除/削弱测试。
- 不放宽所有错误换取通过。
- CI/AB/CD 仅用 `dev_sim`，不访问真实服务，不推上游。

## 本阶段范围

本阶段只负责需求分析与计划产物及门禁通过；不执行代码实现、测试、CI、AB 或 CD。
