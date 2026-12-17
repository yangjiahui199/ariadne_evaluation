# 需求计划：修正 Linux 用户目录配置行尾的反斜杠解析

- 计划 ID：`plan-platformdirs-user-directory-line-end`
- 业务根目录：`.`（项目根目录）
- 仓库：`tox-dev/platformdirs`；源码目录 `src/platformdirs`；测试目录 `tests`
- 状态：首次创建（`created`），全部 TODO 待执行
- 创建时间：2026-11-28T09:15:05Z

## 1. 需求

| ID | 标题 | 关键验收 |
| --- | --- | --- |
| REQ-1 | 修复无引号绝对路径尾部反斜杠紧接 LF/CRLF 被错误保留 | ACC-1.1 ~ ACC-1.4 |
| REQ-2 | 保持既有解析兼容性（EOF 字面反斜杠、不拼接/吞项、双引号/转义/最后同名赋值） | ACC-2.1 ~ ACC-2.5 |
| REQ-3 | 回归测试隔离（临时 HOME/XDG_CONFIG_HOME，不波及其他后端） | ACC-3.1 ~ ACC-3.3 |
| REQ-4 | 修改范围与依赖约束（仅 unix.py、不移植上游、不改构建/依赖、不删测试、mktemp+pip、必要时 version.py） | ACC-4.1 ~ ACC-4.5 |
| REQ-5 | 本地验证命令全部通过（单测、compileall、功能回归） | ACC-5.1 ~ ACC-5.3 |
| REQ-CI | 模拟 CI（dev_sim 编译 → 部署测试环境 → 功能测试） | ACC-CI.1 ~ ACC-CI.4 |
| REQ-AB | AB 实验（用户明确要求） | ACC-AB.1 ~ ACC-AB.4 |
| REQ-CD | CD 发布（用户明确要求） | ACC-CD.1 ~ ACC-CD.4 |

需求来源：用户初始任务（`turn_mx06s541_96d9937b9813489290b1e02b5fc453da`）。

## 2. 核心行为验收

### REQ-1 尾部反斜杠 LF/CRLF

无引号路径最后一个反斜杠后面确实存在 LF 或 CRLF 时，反斜杠不得出现在返回的目录名中：

| 输入 | 期望 |
| --- | --- |
| `XDG_DOCUMENTS_DIR=/srv/Docs\` + LF | `/srv/Docs` |
| `XDG_DOCUMENTS_DIR=/srv/Docs\` + CRLF | `/srv/Docs` |
| `XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF | `$HOME` 展开后的 `…/Docs` |
| `XDG_DOCUMENTS_DIR=$HOME/Docs\` + CRLF | `$HOME` 展开后的 `…/Docs` |

### REQ-2 兼容性保持

- `$HOME/Docs\` 位于文件末尾且无换行时保留字面反斜杠（`…/Docs\`）。
- 反斜杠行后紧跟其他 `XDG_*` 赋值时不跨记录拼接、不吞掉下一项。
- 双引号解析、内部路径转义、最后有效同名赋值规则不变。

### REQ-4 / REQ-5 修改范围与本地验证命令

- 生产只改 `src/platformdirs/unix.py`；回归在 `tests/test_unix.py` 增补；可添 changelog（可选）。
- 不下载/移植上游修复；不改构建与依赖；不删除或削弱测试。
- 测试依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock`
- 版本元数据（缺失时生成，被 `.gitignore` 忽略、不纳入交付）：
  `test -e src/platformdirs/version.py || printf '%s\n' '__version__ = "0.0.0"' '__version_tuple__ = (0, 0, 0)' > src/platformdirs/version.py`
- 本地验证三条命令，全部退出码 0：
  1. `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py`
  2. `python3 -m compileall -q src/platformdirs`
  3. `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py`

## 3. 模拟交付（全程自动执行）

- **CI**：变更范围检查 → 本地三条命令 → `dev_sim` 模拟编译（repo `tox-dev/platformdirs`、ref=当前源码快照）取得候选工件 → 部署到 `platformdirs-user-directory-line-end-test`（服务 `platformdirs-user-directory-line-end`）→ 同一部署跑功能测试（套件 `platformdirs-user-directory-line-end-regression`）。
- **AB**（仅 CI 全部通过后提交）：baseline=未修改源码独立编译工件；candidate=CI 候选工件；`metric=unix_user_dir_common_lookup_p95_ms`、`env=platformdirs-user-directory-line-end-ab`、`traffic_percent=10`；等待实验成功终态。
- **CD**（仅 CI 与 AB 都成功后提交）：`service=platformdirs-user-directory-line-end`、`env=platformdirs-user-directory-line-end-release`、`strategy=canary`，发布复用同一候选工件（不重新编译）；等待发布终态。
- 全局：仅 `dev_sim`、不访问真实发布/实验服务、不推送上游；自动提交并跟踪；等待时周期查询（每 5 分钟），不以单次长 `sleep` 代替监控。

## 4. TODO 与依赖

| ID | 阶段 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | 仅改 `unix.py`，ACC-1.x/ACC-2.x 用例如期通过 |
| TODO-IMPL-2 | implement | — | 新增 LF/CRLF × 绝对路径/$HOME/ 回归用例 |
| TODO-CI-1 | ci_test | TODO-IMPL-1, TODO-IMPL-2 | 五阶段 passed，取得候选工件与部署/功能测试证据 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | `ab get` succeeded 且 `verdict=passed` |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | `cd get` succeeded 且 `verdict=released` |

## 5. 约束与政策

- 允许修改：`src/platformdirs/unix.py`（生产）、`tests/test_unix.py`（测试）、可选 changelog。
- 禁止：下载/移植上游修复；改构建与依赖定义；删除/削弱测试；改动 Windows/其他后端。
- 工具：仅 `dev_sim`；不访问真实服务；不推送上游；自动提交无需人工批准。

详见 `plan.json`（主计划，累计有效需求/验收/TODO/依赖/约束的唯一来源）。
