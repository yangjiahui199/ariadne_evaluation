# 本地 review（implement，切片 start/stop __index__ 更新）

## 1. 变更范围核对

review 快照对 baseline 的差异：

- added: `changelog.d/503.bugfix.rst`（允许：changelog.d/ 下 bugfix newsfragment）
- changed: `src/semver/version.py`、`tests/test_index.py`（允许：唯一生产/测试改动点）
- removed: 无

未触碰受保护文件（pyproject.toml、uv.lock、setup.cfg、tox.ini、.pytest.ini、MANIFEST.in、src/semver 下其他文件、tests 下其他文件）。依赖与构建配置未改。详见 `logs/review-snapshot-diff.json` 与 `../source.json#review_diff`。

## 2. 需求-代码对应

- REQ-8：`Version.__getitem__` 的 slice 分支对非 None 的 `index.start`/`index.stop` 用 `operator.index(...)` 规范化为 int，并以原 `index.step` 重建 `slice`，再沿用既有负索引检查与切片取值。`Version(...)[s:e:step]` 中 s/e 为实现 `__index__` 的对象时，行为与对应整数切片完全一致。
- REQ-9：step 原样传递不规范化；缺省起止（start/end 为 None）保持不变；单元素返回规则不变（过滤 None 后仅剩 1 个元素仍返回标量）；负索引限制不变（规范化后 start/stop < 0 仍抛 `IndexError: Version index cannot be negative`）。
- REQ-10：`tests/test_index.py` 新增切片 start/stop `__index__` 等价用例、None 缺省、负 step、单元素标量返回及负 start/stop 负索引用例；既有 int/slice/负索引用例全部保留。
- REQ-11：`changelog.d/503.bugfix.rst` 补充切片 start/stop 支持 `__index__` 的说明；`docs/usage/access-parts-through-index.rst` 无需改动（该文档以整数/切片描述下标语义，`__index__` 对象等价于同整数，语义未变）。
- REQ-1..REQ-4（上一轮已实现）保持不变。

## 3. 负索引限制未放宽

- 直接负整数 / `__index__` 负整数：抛 `IndexError: Version index cannot be negative`（既有与新增用例通过）。
- 负 slice：既有负 slice 用例与新增 `slice(Index(-2), 2)`、`slice(0, Index(-2))` 用例均通过。

## 4. 隔离 pytest 与指定 UT

命令（隔离依赖 + 指定 UT）：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- 实际 test_deps 目录：`/tmp/tmp.iZLDKsTeEK`
- pip install 退出码：0（pytest 9.2.0，满足 >=8,<10）
- pytest 退出码：0
- 结果：`151 passed in 0.34s`（test_index 与 test_compare 全量通过）

命令、退出码与结果已保存：`logs/pip-install.log`、`logs/pytest.log`、`logs/test_deps.path`。

## 5. 文档更新结论（REQ-11/AC-11.2）

`docs/usage/access-parts-through-index.rst` 仅以整数下标与 slice 描述访问语义，并说明负索引抛 IndexError。切片 start/stop 支持 `__index__` 对象后，该对象等价于其返回的整数，文档描述的语义与示例均无需变更；故不做文档改动，仅更新 `changelog.d/503.bugfix.rst` 记录行为变更。

## 6. 结论

仅 review 与 UT，未执行模拟编译、部署、功能测试、AB/CD。改动与需求一一对应，切片 start/stop `__index__` 规范化与对应整数切片一致，step/缺省起止/单元素规则/负索引限制均未回归。

---

# 本地 review（implement，文档-only：__getitem__ docstring / 索引文档，REQ-17 / TODO-IMP-9）

## 1. 变更范围核对（本轮）

本轮仅做说明性改动，未新增功能、未改功能逻辑、未改测试、未改 changelog newsfragment 或依赖：

- changed: `src/semver/version.py`（仅 `Version.__getitem__` docstring）
- changed: `docs/usage/access-parts-through-index.rst`（补充 `__index__` / 切片边界 / 负位置拒绝 / `__int__` vs `__index__` 说明与示例）

`tests/test_index.py`、`changelog.d/503.bugfix.rst`、`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`MANIFEST.in` 本轮均未改动。函数体（`operator.index` 归一化、切片重建、负索引检查、缺失部分拒绝）保持不变。

## 2. 需求-文档对应

- REQ-17 / AC-17.1：docstring 与索引文档说明实现 `__index__` 的下标对象与普通整数等价（`self[Index(i)]` 与 `self[i]` 返回一致），并给出 `ver[Index(1)]`、`ver[Index(3)]` 等示例。
- AC-17.2：docstring 与索引文档说明切片 `start`/`stop` 同样支持 `__index__` 对象，并保留 `step` 透传、缺省起止（省略/None）与单元素返回语义（`slice(Index(1), Index(2))` 返回标量 `3`）。
- AC-17.3：docstring 与索引文档说明负直接下标与负切片边界仍被拒绝（`Version index cannot be negative`），并给出 `ver[Index(-1)]` / `ver[Index(-2)]` 抛 `IndexError` 的示例。
- 补充 `__int__` 仅能把对象转数值、不等于 `__index__` 可用作下标：仅实现 `__int__`（未实现 `__index__`）的 `IntOnly` 用于下标时抛 `TypeError`，并给出示例。

## 3. 示例可运行性验证

docstring 与 RST 中的兼容示例均已按实际实现核对（`Index` / `IntOnly` 类、直接下标、切片、负位置、TypeError），RST 全部 20 个 doctest 示例在注入 `Version`/`semver` 命名空间后通过；docstring 示例同样通过。

## 4. 隔离 pytest 与指定 UT

- 实际 test_deps 目录：`/tmp/tmp.pKybRdRipt`（pytest 9.2.0，满足 >=8,<10）
- 命令：`PYTHONPATH="src:/tmp/tmp.pKybRdRipt" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：0
- 结果：`161 passed`（test_index 与 test_compare 全量通过，行为未回归）

命令、退出码与结果已保存：`logs/command.txt`、`logs/exit_code.txt`、`logs/pytest.log`、`logs/test_deps.path`。

## 5. 结论

仅 review 与 UT，未执行模拟编译、部署、功能测试、AB/CD。本轮为文档-only 变更，diff 仅落在允许的文档位置（`Version.__getitem__` docstring 与 `docs/usage/access-parts-through-index.rst`），功能行为与 161 项测试均未回归。
