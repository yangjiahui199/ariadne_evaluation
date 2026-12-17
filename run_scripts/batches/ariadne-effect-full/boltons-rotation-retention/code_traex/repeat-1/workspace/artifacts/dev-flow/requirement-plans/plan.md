# 需求计划：修复 rotate_file 的备份保留代数

- 计划 ID：`rp-boltons-rotate-file-retention`
- 动作：`created`（首次创建）
- 更新时间：2026-11-27T08:22:01Z
- 业务根目录：`.`（项目根目录）
- 源码仓库：`mahmoud/boltons`

## 背景与问题

`boltons/fileutils.py` 的 `rotate_file(filename, *, keep=N)` 当前实现存在缺陷：顺延备份后对 `kept_names[-1]`（即 `.N`）做了额外的 `os.remove`，删掉了刚顺延进来的第 N 代备份，导致：

- `keep=N` 只剩 N−1 代；
- `keep=1` 轮转后不留下任何备份。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-ROT-RETENTION | 轮转后保留 keep 代备份：`.1` 为本次活动文件，已有各代顺延，窗口内最老一代被本次顺延进来的备份替换，不额外清理窗口之外文件。 |
| REQ-ROT-KEEP1 | `keep=1` 连续多次轮转后仍始终留下最新备份且内容准确。 |
| REQ-ROT-EXT | 有扩展名时编号插入扩展名前；无扩展名遵循同样的保留与顺序规则。 |
| REQ-ROT-SPARSE | 保留稀疏备份行为；`keep=0` 仍报 `ValueError` 且不改变已有文件；测试只操作临时目录。 |

## 验收点

| ID | 对应需求 | 验收要点 |
| --- | --- | --- |
| ACC-RETENTION | REQ-ROT-RETENTION | keep=N 满额轮转后 `.1..N` 内容正确顺延，`.N` 被保留，窗口外 `.N+1` 不被额外清理。 |
| ACC-KEEP1 | REQ-ROT-KEEP1 | keep=1 每次及连续轮转后 `.1` 存在且内容为最近被轮转的文件。 |
| ACC-EXT | REQ-ROT-EXT | `a.log` -> `a.1.log`；无扩展名 `a` -> `a.1`，顺序规则一致。 |
| ACC-SPARSE | REQ-ROT-SPARSE | 空洞跳过缺失源、现有备份照常顺延；keep=0 抛 ValueError 且不改已有文件；测试用 tmp_path。 |

## TODO 与依赖

- `IMPL-ROTATE-FIX`（implement）：修复 `rotate_file` 保留代数逻辑（移除对第 N 代的额外删除）。
- `IMPL-ROTATE-TESTS`（implement）：增补/更新回归测试（keep=1 连续轮转、无扩展名、稀疏、keep=0 等）。
- `IMPL-CHANGELOG`（implement，可选）：更新 CHANGELOG.md。
- `CI-VERIFY`（ci_test）：五阶段 CI + 本地命令。
- `AB-VALIDATE`（ab_validate，必需）：指标 `rotate_file_typical_p95_ms`、环境 `boltons-rotation-retention-ab`、流量 10%。
- `CD-RELEASE`（cd_release，必需）：服务 `boltons-rotation-retention`、环境 `boltons-rotation-retention-release`、策略 `canary`。

依赖：实现 → CI → AB → CD；CD 同时依赖 CI 与 AB。

## 约束

1. 生产代码只改 `boltons/fileutils.py` 中 rotate_file 相关逻辑。
2. 可在 `tests/test_fileutils.py` 增补/更新回归，可更新 CHANGELOG.md。
3. 不修改构建与依赖定义。
4. 不删除或削弱测试。
5. 以当前未修改上游源码为基线独立实现，不移植上游修复。
6. 测试只操作临时目录。
7. CI/AB/CD 只允许 dev_sim，不访问真实发布/实验服务，不推送上游。

## 调度决定

- `ab_required = true`
- `cd_required = true`
