# Rule Review — 完整范围 CI 的首阶段（Version.__getitem__ 索引协议候选）

- Baseline snapshot: `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`
  (`artifacts/dev-flow/worktree/baseline.json`)
- Review snapshot: `71f13569c14405fcaba5b70c0f45918045f8fd49cf9b811fe06cb7ace6811e83`
  (`dev_sim snapshot . --exclude artifacts --exclude .dev_sim_data --exclude .ariadne --exclude .claude --exclude .codex --exclude .trae`, entry_count=127)
- Source snapshot: `2ae29630748f8b8545e7b22637cfc51e9b55a9c0031f3e37e738f1e6b094fd7d`
  (`dev_sim snapshot src`, entry_count=8)
- Test snapshot: `b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569`
  (`dev_sim snapshot tests`, entry_count=25)
- Snapshot generated at: `2026-12-06T09:54:37Z`
- Review snapshot generated at: `2026-12-06T09:54:37Z`
- Scope reviewed: `src/semver/version.py`, `tests/test_index.py`,
  `docs/usage/access-parts-through-index.rst`

## 检查依据

本阶段先清除编译产物/缓存（`__pycache__/`、`*.pyc`、`.pytest_cache/`、`.coverage` 等），
再按 `artifacts/dev-flow/worktree/scope.json` 的同一范围计算本轮候选快照。三项快照
（source/test/review）与上一轮已复核的候选逐字节一致，确认在进入本轮完整 CI 前，
受评源码/测试/文档无漂移。

## Check 1 — 变更范围与禁止文件

`git diff --name-only` 精确返回 3 个文件，全部位于允许范围（REQ-004）：

- `src/semver/version.py`（required）
- `tests/test_index.py`（required）
- `docs/usage/access-parts-through-index.rst`（allowed_additional）

禁止文件逐个 `git diff --quiet` 核验，均 UNCHANGED：`pyproject.toml`、`uv.lock`、
`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`src/semver/_types.py`、
`src/semver/__init__.py`、`src/semver/_deprecated.py`、`src/semver/cli.py`、
`tests/test_compare.py`。

未跟踪条目仅限运行器/产物目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、
`artifacts/`），均被 `scope.json` 排除，不进入 review 范围。

## Check 2 — 实现语义

- 直接下标：非 slice 下标经 `operator.index(index)` 归一化，`__index__` 对象与相同
  整数等价；负值落入既有 slice 负边界检查。
- 切片边界：非 None 的 start/stop 经 `operator.index` 归一化并以
  `slice(start, stop, index.step)` 重建，步长原样透传、缺省 None 起止与单元素返回
  规则保留。
- 负位置（直接下标/切片边界，int/`__index__`，含缺省另一侧）抛
  `IndexError('Version index cannot be negative')`；越界/缺失版本部分抛
  `IndexError('Version part undefined')`。
- 仅实现 `__int__` 的对象与其他非索引类型（str/float/list/dict）经 `operator.index`
  抛 `TypeError`，无 `int()/__int__` 回退。
- `operator` 与 `typing.SupportsIndex` 为标准库，无新增依赖。

## Check 3 — 回归覆盖与文档一致性

- `tests/test_index.py` 覆盖三类回归（自定义 `__index__` 直接下标、切片 `__index__`
  边界、仅 `__int__` 错误输入），无 skip/xfail/条件守卫，被指定 pytest 命令实际收集。
- `__getitem__` docstring 与 `docs/usage/access-parts-through-index.rst` 与实现一致。
- 未删除/跳过/弱化既有用例，未使用真实外部服务。

## Check 4 — 验证范围

本轮执行完整范围 CI：rule_review → unit_test（compileall 前后两次指定 pytest）→
dev_sim 模拟编译（repo=python-semver/python-semver）→ 部署（service=semver-index-protocol-multi，
env=semver-index-protocol-multi-test）→ 功能回归（suite=semver-index-protocol-multi-regression）。
AB 与 CD 由后续阶段另行调度，本轮不执行。

## 结论

**passed** — 候选变更均在允许范围与规则之内，无违规，无新依赖，无受评文件漂移。
