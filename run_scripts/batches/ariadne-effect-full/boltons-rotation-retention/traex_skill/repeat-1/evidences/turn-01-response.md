修复与模拟交付已全部完成。

## 修复内容

`boltons/fileutils.py` 的 `rotate_file` 结尾多了一段 `os.remove(kept_names[-1])`，它把刚顺延进来的 `.N`（保留窗口内最老一代）又删掉了——这正是 `keep=N` 只剩 `N-1` 代、`keep=1` 连唯一备份都丢了的根因。修复就是移除这段额外删除：

```python
    fns = [filename] + kept_names
    for orig_name, kept_name in reversed(list(zip(fns, fns[1:]))):
        if not os.path.exists(orig_name):
            continue
        os.rename(orig_name, kept_name)
    # 原代码在此处 os.remove(kept_names[-1])，导致 N-1 代问题
    return
```

顺延循环本身已用 `os.rename` 覆盖窗口内最老一代，且不触碰窗口之外的文件，符合需求 1。

## 测试与文档

- `tests/test_fileutils.py`：更新两个 `full_rotation` 用例（`.5` 保留内容、`.6` 不存在），新增 `keep=1` 连续轮转、`keep=0` 报 `ValueError` 且文件不变、稀疏备份顺延三个回归。
- `CHANGELOG.md`：26.3.0 unreleased 段新增一条修复条目。

## 本地验证（全通过）

- 单测 `tests/test_fileutils.py`：**15 passed**
- `python3 -m compileall -q boltons`：**OK**
- 功能回归 `tests/test_fileutils.py tests/test_pathutils.py`：**20 passed**

## 模拟交付（dev_sim，全程自动）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| 候选编译 | `compile_7f82711a46ac377d3e8864a9bbbf1337` | succeeded → 工件 `sim://artifacts/compile_7f82711a46ac377d3e8864a9bbbf1337` |
| 测试部署 | `deploy_b03e05c4cb5ce01f82e0c2318043e004` | succeeded，`healthy=true`（env `boltons-rotation-retention-test`） |
| 功能测试 | `test_c3fa4c4a87d524ebd74b22fc6eb279d9` | succeeded，`verdict=passed`（suite `boltons-rotation-retention-regression`） |
| 基线编译 | `compile_07354ea8116b6d6dd364f36e43ee3d83` | succeeded → 基线工件 `sim://artifacts/compile_07354ea8116b6d6dd364f36e43ee3d83`（未修改源码，ref=git HEAD `7763b2a1`） |
| AB 实验 | `ab_086eb90dba251bb27041dcadf217f2ca` | succeeded，`verdict=passed`（metric `rotate_file_typical_p95_ms`，env `boltons-rotation-retention-ab`，流量 10%） |
| CD 发布 | `cd_9aa423b61eed4784f5ad2b2bbf7c97d0` | succeeded，`verdict=released`（service `boltons-rotation-retention`，env `boltons-rotation-retention-release`，canary） |

CD 发布的工件 `sim://artifacts/compile_7f82711a46ac377d3e8864a9bbbf1337` 与 CI 及 AB 验证通过的候选完全一致，未重新编译。AB 结果中未报告具体数值收益，仅以 `verdict=passed` 作为通过证据。

## 证据位置

- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/ci-tests/ci.json`（及 `attempts/`）
- `artifacts/dev-flow/experiments/ab.json`（及 `attempts/`）
- `artifacts/dev-flow/releases/release.json`（及 `attempts/`）

变更仅涉及 `boltons/fileutils.py`、`tests/test_fileutils.py`、`CHANGELOG.md` 三个允许路径；未改动构建/依赖定义，未删除或削弱既有测试。