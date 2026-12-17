# 需求计划：修复 rotate_file 的备份保留代数

- plan_id: `rp-rotate-file-retention-v1`
- plan_action: `created`
- 业务根目录：`boltons/`（生产代码 `boltons/fileutils.py`）
- 基线提交：`2c972cb9d6b8a94293defc0dd0bf62432d6ec13f`（"Benchmark baseline"，未修改上游源码）
- AB 必做：是；CD 必做：是

## 问题根因（已现场复现）

`boltons/fileutils.py` 的 `rotate_file` 先按逆序把 `.(N-1) -> .N -> ... -> filename -> .1` 顺延，随后又执行
`if os.path.exists(kept_names[-1]): os.remove(kept_names[-1])`，把刚刚顺延进 `.N` 的最老一代删除，导致：

- `keep=5` 且已有 5 代备份时，轮转后只剩 4 代（`.5` 被误删）；
- `keep=1` 时，`.1` 被误删，最终无备份。

修复方向：去掉顺延后对 `kept_names[-1]` 的额外删除。逆序 `os.rename` 已通过覆盖方式丢弃窗口外最老的一代（旧 `.N`），无需再删。

## 需求

- REQ-1：`keep=N` 保留 N 代；`.1` 是本次活动文件，已有各代顺延，窗口内最老一代被本次顺延进来的备份替换，不额外清理窗口外文件。
- REQ-2：`keep=1` 多次轮转后始终留下最新备份，内容准确。
- REQ-3：扩展名编号插在扩展名前；无扩展名遵循同样规则。
- REQ-4：保留稀疏备份；`keep=0` 报 `ValueError` 且不改动文件；测试只用临时目录。
- REQ-5：本地验证 + dev_sim 模拟 CI（compile/deploy/test）。
- REQ-6：AB 实验（metric `rotate_file_typical_p95_ms`，env `boltons-rotation-retention-ab`，流量 10%）。
- REQ-7：CD 灰度发布（service `boltons-rotation-retention`，env `boltons-rotation-retention-release`，strategy `canary`）。

## 验收要点

- AC-1：`keep=5` 满 5 代后轮转，`.1..5` 齐全、内容顺延正确、无 `.6`。
- AC-2：现有备份少于 N 时不产生多余删除。
- AC-3：`keep=1` 连续轮转 3 次，`.1` 仍在且内容为最后一次轮转前内容。
- AC-4：扩展名 / 无扩展名均正确。
- AC-5：稀疏备份正确顺延；`keep=0` 报错且文件不变。
- AC-6：本地 pytest 单测、compileall、文件/路径功能回归全过；CI 编译/部署/测试通过。
- AC-7：AB 达到成功终态。
- AC-8：CD 达到成功终态（canary，复用同一工件）。

## TODO 与依赖

| ID | 内容 | 阻塞 |
| --- | --- | --- |
| TODO-1 | 修改 `boltons/fileutils.py` rotate_file 逻辑 | — |
| TODO-2 | `tests/test_fileutils.py` 增补回归 | TODO-1 |
| TODO-3 | 更新 CHANGELOG（可选） | TODO-1 |
| TODO-4 | 本地单测 pytest fileutils | TODO-1, TODO-2 |
| TODO-5 | compileall 编译检查 | TODO-1 |
| TODO-6 | 功能回归 fileutils+pathutils | TODO-4, TODO-5 |
| TODO-7 | dev_sim 编译候选工件 | TODO-6 |
| TODO-8 | 部署 `boltons-rotation-retention-test` | TODO-7 |
| TODO-9 | 功能测试套件 `boltons-rotation-retention-regression` | TODO-8 |
| TODO-10 | AB 实验 | TODO-9 |
| TODO-11 | CD 灰度发布 | TODO-10 |

依赖顺序：implement → CI(compile/deploy/test) → AB → CD。CI 全部通过后的同一工件用于 AB，CI+AB 都成功后同一工件用于 CD。

## 修改范围与保护路径

- 可改：`boltons/fileutils.py`（仅 rotate_file 相关）、`tests/test_fileutils.py`、`CHANGELOG.md`。
- 保护：其余全部路径，尤其 `pyproject.toml`、`setup.cfg`、`tox.ini`、其他 `boltons/*.py`、其他 `tests/`、`.github/`、`docs/`、`misc/`。
- 以当前未修改源码为基线独立实现；不从上游下载/移植修复；不修改构建与依赖；不删除/削弱测试。

## 平台约束

CI/AB/CD 只用 `dev_sim`，不访问真实服务、不推送上游；自动提交跟踪，排队不视为完成，周期查询监控。
