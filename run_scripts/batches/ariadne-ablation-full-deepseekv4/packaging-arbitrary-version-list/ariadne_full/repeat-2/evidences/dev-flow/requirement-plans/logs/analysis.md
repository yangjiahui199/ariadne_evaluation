# 需求分析与根因记录

计划 ID：`packaging-arbitrary-version-list`
时间：2026-12-06T00:00:00Z

## 1. 前置核对

`artifacts/dev-flow/prepare/installation.json` 结论 `succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill（codex/claude-code/traex）`installed=true`。准备前置完整，不返回 prepare_required。

## 2. 现状（无已有计划）

`artifacts/dev-flow/requirement-plans/` 目录在本次调用前不存在，属「首次创建」：初始化固定主计划 `plan.json`。

## 3. 缺陷复现（实际运行，未修改代码）

使用 `PYTHONPATH=src` 运行当前源码，得到：

- `example===custom,>= 1` → `InvalidRequirement: Expected comma (within version specifier), semicolon (after version specifier) or end`（目标缺陷）
- `example===custom,>=1.0` → OK，specifier `===custom,>=1.0`
- `example>= 1,===custom` → OK（=== 在末尾）
- `example>=1,===custom,<2` → OK（=== 在中间）
- `example===custom` → OK；`example===custom ; python_version >= "3"` → OK
- `example[foo]===custom,>= 1` → 失败（extras + 缺陷）
- `example(===custom,>= 1)` → 失败（括号 + 缺陷）
- `example===x,y` → `Invalid specifier: 'y'`（正确拒绝，须保持）
- `example===,>=1` → `Invalid specifier: '==='`（正确拒绝）
- `example>=1,===` / `example===x,===` / `example===x,===,>=1` → 正确拒绝（=== 空版本）
- `example>=1.0,<2.0`、URL、传统组合 → OK

## 4. 根因

`src/packaging/specifiers.py` 的 `Specifier._specifier_regex_str` 中 `===` 分支：

```
===
\s*
[^\s;)]+
```

`[^\s;)]+` 允许逗号，因此对 `===custom,>= 1`，SPECIFIER 正则贪婪匹配出 `===custom,>=`（`>=` 后的空格使匹配在此停止），随后 `_parse_version_many` 看到下一字符是 `1` 而非逗号，`_parse_requirement_marker` 报「Expected comma … or end」。即：任意版本的边界未在「后随合法普通限定符」的逗号处截止。

修复方向（供 implement 参考，不代替实现判断）：在 `src/packaging/_parser.py` 内，使 `===` 任意版本在限定符列表中于逗号分隔符处正确截止，让后随 `>= 1` 等带空格普通限定符被独立切分并解析；同时保持 `===x,y` 经 SpecifierSet 拆分后仍报 `Invalid specifier: 'y'` 的既有拒绝语义，以及 `===bar===`、单个任意版本、传统限定符、URL 的兼容行为。修复不得改动 specifiers.py/_tokenizer.py/requirements.py 等受保护模块。

## 5. 行为契约（已并入 plan.json 验收）

- SpecifierSet 拆分结果：`SpecifierSet("===custom,>= 1")` → str `'===custom,>=1'`，len=2，元素 `===`/`custom` 与 `>=`/`1`。
- `SpecifierSet("===bar===")` → 单个 `===`/`bar===`。
- `SpecifierSet(">=1,===custom,<2")` → str `'<2,===custom,>=1'`，len=3。
