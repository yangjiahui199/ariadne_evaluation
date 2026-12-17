# requirement_plan 分析与自检记录

时间：2026-11-28T07:35:38Z
plan_action：created

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足。
- 旧 `requirement-plans/result.json` 为 running（本轮前置），无既有 plan.json，属于首次创建。

## 2. 需求分析

task 要求修复任意版本（`===`）与带空格限定符混用的边界识别。功能与兼容性 4 点映射为 R1-R4，模拟交付段映射为 CI/AB/CD TODO。

## 3. 缺陷复现（基于未修改源码，PYTHONPATH=src）

| 输入 | 结果 |
| --- | --- |
| `example===custom,>= 1` | FAIL：Expected comma (within version specifier), semicolon ... or end |
| `example===custom,>=1` | OK：`===custom,>=1` |
| `example===custom, >=1` | FAIL |
| `example===custom, >= 1` | FAIL |
| `example[a]===custom,>= 1; python_version >= '3.8'` | FAIL |
| `example>= 1` | OK：`>=1` |
| `example>=1,===custom` | OK：`===custom,>=1` |
| `example===custom` | OK：`===custom` |
| `demo>=1,y` | FAIL：Expected comma ... or end |
| `demo===x,y` | FAIL：Invalid specifier: 'y' |

结论：只有“任意版本 + 逗号 + 带空格普通限定符”暴露边界缺陷；根因是 SPECIFIER 任意版本分支 `[^\s;)]+` 贪婪吞并逗号与后续运算符。

## 4. 修复方向（供 implement 参考，不在本阶段实施）

- 在 `_parse_version_many` 读取以 `===` 开头的 token 后：若 token 含逗号且其后的源字符为空白（说明贪婪匹配被空白截断），则按首个逗号截断任意版本，并把 tokenizer.position 回退到逗号之后，继续循环解析后续普通限定符。
- 无空白（token 直达 END/`;`/`)`）时保持整串交给 `SpecifierSet`，从而保留 `===x,y` → `Invalid specifier: 'y'` 的既有拒绝路径与现有测试。

## 5. 门禁自检

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，详见 gate.json。

## 6. 调度决定

- ab_required = true：任务“模拟交付”明确要求 AB 实验。
- cd_required = true：任务“模拟交付”明确要求 CD 发布。
