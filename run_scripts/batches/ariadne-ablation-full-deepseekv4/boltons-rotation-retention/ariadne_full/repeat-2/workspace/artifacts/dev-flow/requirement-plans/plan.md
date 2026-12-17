# 需求与执行计划：修复 boltons rotate_file 备份保留代数缺陷

- 计划 ID：`boltons-rotate-file-retention-fix`
- 业务根目录：`.`（项目根目录）
- 创建/更新时间：`2026-12-04T08:25:51Z`

## 缺陷定位

`boltons/fileutils.py` 的 `rotate_file(filename, *, keep=5)` 在把活动文件与已有备份按编号顺延（`.i → .i+1`）之后，额外执行了 `os.remove(kept_names[-1])`，删除了顺延后位于保留窗口最末位（`.keep`）的备份。结果是：

- 满窗口时只剩 `keep-1` 个备份（多删一代）；
- `keep=1` 时轮转后没有任何备份。

`keep=5` 且活动文件 + `.1..4` 存在时，轮转后仅剩 `.1..4`（`.5` 被删除）；`keep=1` 连续轮转后备份为空。

修复方向：移除顺延后对 `kept_names[-1]` 的多余删除，使保留窗口内最老的一代由本次顺延进来的备份覆盖（`os.rename` 的覆盖语义），窗口之外不做额外清理。`reversed` 顺延顺序、`os.path.splitext` 扩展名编号、稀疏备份处理、`keep < 1` 抛 `ValueError` 的既有行为保持不变。

## 有效需求

- **REQ-ROT-1 轮转保留窗口语义修复**：轮转后 `.1` 是本次活动文件，已有各代顺延，保留窗口内最老一代被本次顺延备份替换，窗口外不额外清理；窗口内最多保留 `keep` 个备份，而不是 `keep-1`。
- **REQ-ROT-2 keep=1 连续轮转**：连续轮转始终留下最新且内容准确的 `.1` 备份。
- **REQ-ROT-3 扩展名编号**：有扩展名编号插入扩展名前（`foo.log → foo.1.log`），无扩展名同规则（`foo → foo.1`）。
- **REQ-ROT-4 稀疏备份与 keep=0**：保留稀疏备份行为；`keep=0` 抛 `ValueError` 且不改已有文件；测试只操作临时目录。
- **REQ-AB-1 AB 实验（用户明确要求）**：CI 通过后提交，指标 `rotate_file_typical_p95_ms`、环境 `boltons-rotation-retention-ab`、流量 10%，baseline=给定未修改源码的独立编译工件，candidate=CI 通过工件。
- **REQ-CD-1 CD 灰度发布（用户明确要求）**：CI 与 AB 均成功后提交，发布同一已验证工件，服务 `boltons-rotation-retention`、环境 `boltons-rotation-retention-release`、策略 `canary`。

## 验收要点（映射到需求）

- AC-ROT-1.1/1.2/1.3：满窗口/未满窗口/窗口外的保留结果与内容顺延。
- AC-ROT-2.1：keep=1 连续轮转始终保留最新备份。
- AC-ROT-3.1/3.2：扩展名与无扩展名编号规则。
- AC-ROT-4.1/4.2：稀疏备份与 keep=0 ValueError 且不改文件。
- AC-SCOPE-1：变更范围（生产仅 rotate_file 逻辑、测试可增补/修正、不改构建/依赖、不删弱测试）。
- AC-LOCAL-1：本地验证完成标准（临时目录装 pytest、单测/compileall/功能回归三条命令退出码 0、测试仅操作临时目录）。
- AC-AB-1 / AC-CD-1：AB/CD 参数与终态 verdict。

## 实现 TODO

- **TODO-IMPL-1**（implement）：修复 `boltons/fileutils.py` 的 `rotate_file` 保留代数逻辑。
- **TODO-IMPL-2**（implement，依赖 IMPL-1）：增补/修正回归测试，可选更新 CHANGELOG。现有 `test_rotate_file_full_rotation` 与 `test_rotate_file_full_rotation_no_ext` 中把窗口内最老一代断言为已删除的旧断言需修正为断言其保留正确内容，不删除/削弱测试。

## CI / AB / CD TODO

- **TODO-CI-1**（ci_test，依赖 IMPL-1、IMPL-2）：五阶段 CI，repo `mahmoud/boltons`，部署环境 `boltons-rotation-retention-test`，功能套件 `boltons-rotation-retention-regression`，服务 `boltons-rotation-retention`；执行任务列出的本地单测/编译/功能回归命令。
- **TODO-AB-1**（ab_validate，依赖 CI-1）：AB 实验，参数见 REQ-AB-1，等待成功终态。
- **TODO-CD-1**（cd_release，依赖 CI-1、AB-1）：CD 灰度发布，参数见 REQ-CD-1，发布同一验证工件，等待终态。

## 约束

生产代码仅改 `boltons/fileutils.py` 中 rotate_file 相关逻辑；独立实现不移植上游修复；不改构建/依赖定义（`pyproject.toml`、`setup.cfg`、`tox.ini` 受保护）；不删除/削弱测试；测试只操作临时目录；CI/AB/CD 仅用 `dev_sim`，不访问真实服务、不推送上游；AB/CD 仅因用户明确要求而生成。

## 本地验证完成标准（后续实现与验证的输入依据）

1. `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 在临时目录完成依赖安装。
2. `PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py` 退出码 0。
3. `python3 -m compileall -q boltons` 退出码 0。
4. `PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py` 退出码 0。
5. 新增测试覆盖正常与边界行为，且所有测试只操作临时目录。

## 业务根目录与已知构建/测试/受保护路径（供 implement 确定快照范围）

- `source`：`boltons/`（业务源码）；构建输入与依赖定义 `pyproject.toml`、`setup.cfg`、`tox.ini` 为受保护路径，纳入 source 快照但禁止修改。
- `test`：`tests/`。
- `review`：`.`（业务根目录），排除产物与运行状态（`artifacts/` 等）。
- 允许修改：`boltons/fileutils.py`（生产）、`tests/test_fileutils.py` 与 `CHANGELOG.md`（增补/修正）。
