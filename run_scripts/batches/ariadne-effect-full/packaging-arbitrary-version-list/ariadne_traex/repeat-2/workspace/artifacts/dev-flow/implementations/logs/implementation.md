# implement 诊断与自愈记录

- plan_id: plan-packaging-arbitrary-version-list
- 时间: 2026-11-28T07:25:21Z

## 根因

`Specifier._specifier_regex_str` 中任意版本分支 `===\s*[^\s;)]+` 贪婪匹配，
对 `===custom,>= 1` 会吞掉 `custom,>=`，在空格前停止，导致版本 `1` 遗留，
逗号与运算符未再作为分隔符处理，最终抛 "Expected comma/semicolon or end"。

## 修复（仅 src/packaging/_parser.py）

在 `_parse_version_many` 读取 SPECIFIER 后，若 token 以 `===` 开头、含逗号，
且最后一个逗号之后是裸操作符（`===/==/~=/!=/<=/>=/</>`），则只保留任意版本部分，
并把 tokenizer.position 回退到该逗号，让既有循环的逗号处理把它当作分隔符，
后续 `>= 1` 按普通限定符解析。负例（`demo===x,y`、`example===custom,>=x`、
`example===,>=1`）尾段不是裸操作符，不触发回退，保留原拒绝行为与错误信息。

## 局部诊断结果（不代表完整 CI）

- 复现脚本：正例全部解析正确、负例全部拒绝、兼容用例不变。
- 新增回归 11 用例通过；受影响既有测试 34 用例通过（含
  `===opaque,>=1.0`、`===arbitrarystring,>=1`、`demo===x,y`）。

## 快照

- baseline review_snapshot: e0cc2269b21cfe0cc770d989f2eb2f5fc7a1151d587cffc672782b64bfe591a8
- source_snapshot（修改后）: ab7c9d8109d91e7d9ca57e5c02a65fb99f5a5801f1bbf6ebbf01d3cf4f72f552
- test_snapshot（修改后）: 5c3374b444b8f609739c874ef12a79c556fc52f4573f82578255a6b5d47e7c39
- review_snapshot（修改后）: de2177dbe779a8c75ac738c232d24dfd37b67932e04d9133d171328af51a5a3e

## 下游

完整规则 review、UT/覆盖率、编译、部署与功能测试在 ci_test 执行；AB/CD 属后续节点，
本 Node 不标记其完成。
