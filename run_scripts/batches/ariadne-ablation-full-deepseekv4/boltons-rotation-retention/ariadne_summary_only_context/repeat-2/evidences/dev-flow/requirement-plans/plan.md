# 需求与执行计划：rotate_file 备份保留代数 bug 修复

- plan_id: `rp-rotate-file-retention-fix-v1`
- node: `dev_flow_ablation/requirement_plan`
- 业务根目录 / 项目根目录：`.`
- 基线：当前未修改上游源码（git commit `7f311d1f`），独立实现，不从上游下载或移植修复。

## 问题定位

`boltons/fileutils.py::rotate_file` 在顺延循环之后执行：

```python
if os.path.exists(kept_names[-1]):
    os.remove(kept_names[-1])
```

它把保留窗口内最老一代 `.keep` 当作越界文件删除，导致：

- `keep=5`：轮转后仅保留 `.1.. .4`（4 代），`.5` 被删除（应为 5 代，`.5` 内容为原 `.4`）。
- `keep=1`：轮转后唯一备份 `.1` 被删除，目录为空，最新备份丢失。

修复方向：删除该额外清理语句块（两行）。旧 `.keep` 在顺延循环中已被 `.keep-1` 的 rename 自然覆盖（即“被本次顺延进来的备份替换”），窗口之外（`.keep+1` 及更高）不再额外删除。顺延循环、`keep<1` 校验、`exists/isfile` 校验与扩展名编号逻辑保持不变。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 轮转语义：`.1` 为本次活动文件，各代顺延 |
| REQ-2 | 保留窗口完整，不额外清理窗口之外文件 |
| REQ-3 | keep=1 连续多次轮转仍留下准确的最新备份 |
| REQ-4 | 文件名编号位置：扩展名前插入编号 |
| REQ-5 | 保留稀疏备份行为 |
| REQ-6 | keep<1 校验与无副作用 |
| REQ-7 | 测试只操作临时目录 |
| REQ-8 | 本地验证纳入计划 |
| REQ-9 | CI 模拟交付纳入计划 |
| REQ-10 | AB 实验（用户明确要求） |
| REQ-11 | CD 发布（用户明确要求） |

## 验收标准

| ID | 需求映射 | 验收点 |
| --- | --- | --- |
| AC-1 | REQ-1 | keep=5 轮转后 `.1.. .5` = `c0..c4`，活动文件消失 |
| AC-2 | REQ-2 | `.5` 存在、无更高代、源码无对 `.keep` 的额外删除 |
| AC-3 | REQ-3 | keep=1 连续轮转后 `.1` 始终为准确最新备份 |
| AC-4 | REQ-4 | 扩展名编号插入扩展名前，无扩展名同样规则 |
| AC-5 | REQ-5 | 稀疏备份顺延且保留空洞、无额外删除 |
| AC-6 | REQ-6 | keep=0 抛 ValueError 且文件字节不变 |
| AC-7 | REQ-7 | 测试仅用 tmp_path，工作区无新增 |
| AC-8 | REQ-8 | fileutils 单测 / compileall / fileutils+pathutils 回归退出码 0 |
| AC-9 | REQ-9 | dev_sim CI 五阶段通过且绑定同一 source_snapshot |
| AC-10 | REQ-10 | dev_sim ab verdict=passed |
| AC-11 | REQ-11 | dev_sim cd verdict=released，绑定同候选 AB 证据 |

## TODO 与依赖

| ID | 阶段 | 摘要 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 删除 rotate_file 轮转后对 `.keep` 的额外删除 | — |
| TODO-IMPL-2 | implement | 修正/增补 rotate_file 回归测试（可选更新 CHANGELOG） | TODO-IMPL-1 |
| TODO-CI-1 | ci_test | 本地验证 + dev_sim CI 五阶段 | TODO-IMPL-1,2 |
| TODO-AB-1 | ab_validate | dev_sim AB 对比（用户要求） | TODO-CI-1 |
| TODO-CD-1 | cd_release | dev_sim CD 发布（用户要求） | TODO-CI-1, TODO-AB-1 |

## 约束

- 生产代码仅改动 `boltons/fileutils.py` 中与 `rotate_file` 相关的逻辑。
- 可增补 `tests/test_fileutils.py` 回归、更新 `CHANGELOG.md`。
- 禁止改动 `pyproject.toml`、`setup.cfg`、`tox.ini` 等构建/依赖定义；不删除或削弱测试。
- CI/AB/CD 仅使用 dev_sim，不访问真实发布或实验服务、不推送上游。
