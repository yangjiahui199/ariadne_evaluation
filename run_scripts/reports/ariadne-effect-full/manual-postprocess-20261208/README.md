本目录保存 `ariadne-effect-full` 两个 case 在 2026-12-08 的直接补评和后续修复资料。

精简后的发布副本使用 `python3 analysis/check_run_scripts_release.py --check` 校验。下文原始清单、签名和恢复工具继续保留，描述的是清理前的完整运行目录，不应直接用于恢复已明确删除的缓存。删除路径及未改变的证据哈希见 `analysis/run-scripts-cleanup.json`；原始评分和收集标记不作改写。

最终结果位于批次中各自的 `ariadne_traex/repeat-1/collection` 与 `evaluation`，包含收集事实、评分、修正记录、原始输入指纹和完成标记。本目录保留处理过程与原始辅助资料。

| 位置 | 内容 |
| --- | --- |
| `scripts/` | 七份原始提取、生成、校验及修复程序；保留执行时的内容和绝对路径 |
| `reviews/` | 两轮审核报告，记录各轮发现的问题与证据 |
| `metadata/` | Git 清单、提交位置、状态审核及中间工具／外层执行索引 |
| `payloads/` | 中间事实 JSON、两份旧版本备份和当时使用的校验依赖，按原目录打包为 `tar.gz` |
| `archive-manifest.json` | 原始路径到归档路径的映射、SHA-256 及压缩包内文件清单 |
| `verification-layout.json` | 两个完整验证目录的文件内容校验值、原始权限和预期目录签名 |
| `verification-check.json` | 从 Git 暂存内容生成新副本、恢复权限和空目录后，两份签名一致的核验记录 |

脚本、审核报告和状态清单保留各自处理时点的内容。初版生成程序的结果随后经过修正，当前批次结果及 `corrections.json` 记录最终状态；`metadata/` 中的 Git 状态审核是归档前的历史快照。恢复历史运行环境时，可按 `archive-manifest.json` 将压缩包解压到原始父目录，并恢复脚本中的路径映射。

八份独立验收的候选副本已经直接纳入批次的 `collection/verification/*/candidate/`。Git 保存文件内容和可执行位；本次验证目录还包含原始 `664/775` 权限及四个空 `.benchmarks` 目录，目录签名会检查这些权限和目录。恢复工具根据清单重建空目录并恢复权限。

在仓库根目录核对当前验证目录：

```bash
python3 run_scripts/reports/ariadne-effect-full/manual-postprocess-20261208/scripts/restore_verification_modes.py --check
```

在新的 checkout 中恢复验证目录权限并核对现有签名：

```bash
python3 run_scripts/reports/ariadne-effect-full/manual-postprocess-20261208/scripts/restore_verification_modes.py
```

恢复工具先检查全部内容及标记，再恢复权限。原始输入签名还包含运行器的目录代次信息；迁移运行目录后，应依据原始证据重新执行只读校验并生成本地输入签名。
