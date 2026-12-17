本轮完成。已在 `tests/test_regexlexer.py` 新增可被指定命令发现并运行的回归测试，覆盖匿名、命名 companion 及其后同一源文件的 Kotlin 声明。

## 新增回归

`test_kotlin_companion_object_state_regression`，用同一份源文件覆盖三类场景：

```kotlin
class Foo {
    companion object { fun make() {} }   // 匿名
}

class Bar {
    companion object Named { fun build() {} }  // 命名
}

class Baz { val x = 1 }                 // 后续声明
```

断言（未放松、未跳过旧用例、无外部服务）：
- `''.join(values) == code` —— 源文本不丢失；
- 无任何 `Error` token；
- 匿名 companion：`{` → `Punctuation`、`fun` → `Keyword.Declaration`、`make` → `Name.Function`（且 `make` 非 `Name.Class`）；
- 命名 companion：`Named` → `Name.Class`、`build` → `Name.Function`；
- 后续声明：`Foo`/`Bar`/`Baz` 均 → `Name.Class`。

## 回归有效性 review

用模拟的旧（buggy）`class` 状态做只读复核：旧状态下匿名 companion 的 `make` 被标为 `Name`（非 `Name.Function`）、`{` 产生 `Error` token，因此上述断言（无 `Error`、`make`→`Name.Function`）在旧基线会失败——回归非空断言，能实际发现该缺陷。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: collected 9 items，9 passed in 0.10s
退出码: 0
```

本轮结束。