# rule_review — 变更范围与规则检查

- 结论：passed
- 生成时间：2026-12-05T21:30:32Z
- 基线 review_snapshot：`e761783c9f643412fa3112466cfa2c6094c2a6f52ca6161bd4ff016be7289be8`（entry_count=37）
- 当前 review_snapshot：`040940154f8aed79d0a9ac4ec0d3d0a0e743ef3f67a1888ead2944c2d477bc31`（entry_count=37）

## 允许目录与禁止文件

- 允许修改目录：`more_itertools/`、`tests/`
- 禁止文件：`.git/`、`.ariadne/`、`.trae/`、`.codex/`、`.claude/`、`artifacts/`、`docs/`、`requirements/`、`pyproject.toml`、`setup.cfg`、`setup.py`、`tox.ini`、`MANIFEST.in`、`Makefile`、`LICENSE`、`README.rst`
- 受保护路径：`.git/`、`.ariadne/`、`.trae/`、`.codex/`、`.claude/`、`artifacts/`

## 实际差异

`git diff --name-only`（working tree vs HEAD c44dc792）：

```text
more_itertools/more.py
more_itertools/more.pyi
tests/test_more.py
```

`git status --porcelain` 另显示未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`，均为受保护/禁止路径且已被 review scope 排除，不属于业务改动。

## 逐文件核验

| 文件 | 目录 | 是否允许 | 变更内容 |
| --- | --- | --- | --- |
| more_itertools/more.py | more_itertools/ | 是 | split_into 增加 keyword-only `strict` 参数、惰性严格语义与 docstring |
| more_itertools/more.pyi | more_itertools/ | 是 | split_into 类型声明增加 `*, strict: bool = ...` |
| tests/test_more.py | tests/ | 是 | SplitIntoTests 新增 strict 回归测试，保留既有测试 |

基线/当前内容哈希（sha256）：

| 文件 | 基线（HEAD） | 当前 |
| --- | --- | --- |
| more_itertools/more.py | 162286435953bca58f7bc5dee49dd31503f5d9eab8ca3cd7838b141f979c1e89 | 8be85f924e30e3541664c5507d41911e54aee0d92f0710c261ea4352ec1a375d |
| more_itertools/more.pyi | 1d567512bc8d882018eff2fb77f350b3db0653afa1bb8f42e2e03ee712e1b054 | 86132b2a0fdf7d1844dbb61951a4f2135c97bbc04e0d6610923e53326fc97169 |
| tests/test_more.py | dbc4a45e58207c9bb39498006708c9022dbb6146d4bc8e86e70d250f365a145c | 4b311ae67831c4773be27f13be36f0dadadaa0d917c4dd66f47bb1d72c0e10b1 |

## 结论

全部业务改动仅位于允许目录 `more_itertools/` 与 `tests/`，未触碰任何禁止文件或受保护路径；差异内容仅涉及 split_into 的实现、docstring、类型声明与新增回归测试。规则检查无违规，rule_review 通过。
