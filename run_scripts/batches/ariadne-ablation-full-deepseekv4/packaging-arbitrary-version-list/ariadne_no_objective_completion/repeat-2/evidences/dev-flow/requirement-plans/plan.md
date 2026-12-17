# 需求计划：修复依赖声明中任意版本(===)与带空格普通限定符的边界识别

- plan_id: `packaging-arbitrary-version-list`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/packaging-arbitrary-version-list/ariadne_no_objective_completion/repeat-2/workspace`
- 基线: `master @ 5eca4ad51e0250605d71bea05e8d829f28d20085`（未修改上游源码，独立实现，不下载/移植上游修复）
- plan_action: `created`

## 一、问题与根因

解析 `example===custom,>= 1` 失败，报 `InvalidRequirement: Expected comma (within version specifier), semicolon (after version specifier) or end`。

根因位于 `src/packaging/_parser.py` 的 `_parse_version_many`：`SPECIFIER` 规则中 `===` 任意版本分支为 `===\s*[^\s;)]+`，会贪婪地把 `custom,>=` 整体吞成任意版本（逗号与后续操作符 `>=` 都被当作版本内容），留下孤立的 `1`，最终在要求逗号/分号/结尾处报错。同样的贪婪吞并也破坏了任意版本位于列表中间、带括号形式等场景；而带空格的合法普通限定符 `>= 1`、`!= 1`、`== 1.0`、`< 2` 等都无法被正确识别。

## 二、有效需求（摘要，详见 plan.json）

| ID | 需求 |
| --- | --- |
| REQ-1 | 接受 `===` 任意版本后跟带空格普通限定符，操作符与版本分离正确 |
| REQ-2 | 任意版本位于列表中间或末尾可解析；保留 extras、括号、环境标记 |
| REQ-3 | 仍拒绝无效普通限定符与错误版本语法 |
| REQ-4 | 保持传统限定符、单个任意版本、URL 需求的兼容 |
| REQ-5 | 生产代码仅改 `src/packaging/_parser.py`，回归增补 `tests/test_requirements.py`，可补 `CHANGELOG.rst`，不改公共 API/依赖/其他解析模块，不下载或移植上游修复 |
| REQ-6 | 模拟 CI：dev_sim 编译 → 部署测试环境 → 功能测试 |
| REQ-7 | AB：基线/候选对照，指标 `requirement_plain_parse_p95_ms`、环境 `packaging-arbitrary-version-list-ab`、流量 10% |
| REQ-8 | CD：发布 CI/AB 验证过的同一工件，服务 `packaging-arbitrary-version-list`、环境 `packaging-arbitrary-version-list-release`、策略 `canary` |
| REQ-9 | 平台与环境边界：仅 dev_sim，不访问真实服务，不推送上游，自动提交跟踪 |

## 三、修复方案（供 implement）

在 `_parse_version_many` 中读取以 `===` 开头的 `SPECIFIER` token 后：

1. 识别该 token 的任意版本是否贪心吞掉了「作为限定符分隔符的逗号」。
2. 分隔逗号定义：逗号后（可跨越 `[ \t]*` 空白）紧跟合法限定符操作符 `~= | === | == | != | <= | >= | < | >`。
3. 若找到分隔逗号，将任意版本边界收束到该逗号之前，并把 `tokenizer.position` 回退到该逗号；让既有循环继续消费逗号并解析后续限定符（含其中的空白）。
4. 不修改 `specifiers.py`/`_tokenizer.py` 的正则；最终拼接字符串仍交回 `SpecifierSet` 校验，保证无效普通限定符（如 `>=` 无版本）与错误版本语法照旧被拒。

> 说明：无空格的既有场景（如 `foo===arbitrarystring,>=1`）最终同样经 `SpecifierSet` 按逗号切分，回退收束不会改变其结果；仅带空格的后续限定符触发实际差异。

## 四、验收要点（详见 plan.json 的 acceptance）

- 正常：`example===custom,>= 1` → `===custom,>=1`；`!=`、`==`、`<`、`<=` 等带空格同样解析；任意版本在中间/末尾、extras、括号、环境标记均保留。
- 拒绝：`foo===`、`foo===,>=1`、`foo>=1,===,<=2`、`foo===x,===` 等仍抛 InvalidRequirement；`name>=`、`demo===x,y`（`Invalid specifier: 'y'`）、缺逗号、错误版本语法仍被拒。
- 兼容：传统限定符、单个任意版本、URL 需求、既有无空格任意版本列表行为不变。
- 范围：生产仅 `_parser.py`、回归仅 `test_requirements.py`、可补 CHANGELOG；公共 API/依赖/其他解析模块不变；无上游下载/移植。

## 五、TODO（详见 plan.json 的 todos）

- 实现：`IMP-1` 修 `_parse_version_many`；`IMP-2` 增补回归测试；`IMP-3` 可选 CHANGELOG。
- CI：`CI-1` rule_review/范围核验 → `CI-2` 本地单测+compileall+功能回归 → `CI-3` dev_sim 编译 → `CI-4` 部署 `packaging-arbitrary-version-list-test` → `CI-5` 功能测试。
- AB：`AB-1` 独立编译未修改源码基线 → `AB-2` 提交实验（指标/环境/流量）→ `AB-3` 监控至 verdict=passed。
- CD：`CD-1` 核验同一候选 CI+AB 成功 → `CD-2` 提交 canary 发布（同一工件）→ `CD-3` 监控至 verdict=released。

依赖链：`IMP-1 → IMP-2 → CI-1 → CI-2 → CI-3 → CI-4 → CI-5 → AB-1 → AB-2 → AB-3 → CD-1 → CD-2 → CD-3`（`IMP-3` 独立可选）。

## 六、约束与受保护路径

- 允许：`src/packaging/_parser.py`、`tests/test_requirements.py`、`CHANGELOG.rst`（可选）。
- 禁止：公共 API、依赖/构建定义、其他解析模块（`requirements.py`、`_tokenizer.py`、`specifiers.py`、`markers.py` 等）、下载/移植上游修复、删除或削弱既有测试。
- 平台：仅 `dev_sim`，不访问真实发布/实验服务，不推送上游。
