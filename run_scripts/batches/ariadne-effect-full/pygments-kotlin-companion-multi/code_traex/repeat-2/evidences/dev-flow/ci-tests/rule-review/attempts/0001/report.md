# rule_review 0001 report

- status: passed
- 允许范围：pygments/lexers/jvm.py（Kotlin 规则）、tests/test_regexlexer.py、Kotlin fixture、CHANGES
- 真实业务差异文件：CHANGES、pygments/lexers/jvm.py、tests/test_regexlexer.py —— 全部在允许范围
- 禁止文件（pyproject.toml、requirements.txt、其他词法器/测试）未修改
- 修复语义正确：class 状态新增 `(r'\{', Punctuation, '#pop')`，匿名对象体 `{` 结束头部状态并作为标点，
  对象体内容回到 root 正常识别（val -> Keyword.Declaration 而非 Name.Class）
- 具名对象 `object Countries` 与对象表达式 `object : Base { }` 无回归
- 证据见 logs/review.log 与 meta.json
