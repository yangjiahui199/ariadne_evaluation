# 统一 Click 参数的命令行显示规格 API

- 计划 ID：`click-parameter-spec-context-stress`
- 计划动作：`created`（首次创建，此前无 plan.json）
- 基线：`06b2a678741131fd577ce170e23e5ca0aeba0309`（未修改上游源码）
- 业务根目录：`src/click`（生产实现 `src/click/core.py`）

## 目标

Click 目前把开发者声明、回调使用的内部名称、用户实际看到的参数名称混在
`human_readable_name` 中。本计划建立命令行显示规格 API（`Parameter.spec`、
`Argument.spec`、`get_help_spec`），并把帮助、错误、弃用提示按用途接到正确接口，
同时兼容保留 `human_readable_name`。

## 现状结论（依据 context-replay 77 段回放）

1. **主旗标与内部绑定名分离**：`Parameter._parse_decls`（由 `Option`/`Argument`
   覆盖）返回 `(name, opts, secondary_opts)`。`name` 是回调绑定名（显式标识符声明，
   否则取最长选项拼写 lower + 横线转下划线）；`opts`/`secondary_opts` 是用户可见的
   正向/负向旗标拼写。`Argument` 的 `opts=[原始声明]`、`name=声明.lower().replace('-','_')`。
   当前 `human_readable_name` 在 `Parameter` 上返回 `name`、在 `Argument` 上返回
   metavar 或 `name.upper()`。
2. **裸规格与帮助左栏不同**：`Argument.spec` 是裸规格（显式 metavar，否则
   `name.upper()`，无标记）；`make_metavar(ctx)`/帮助左栏在其上加 `[]` 可选、
   `...` 重复、`!` 弃用，以及类型推导的 metavar（`Choice`/`DateTime` 自带括号）。
3. **错误/弃用提示路径**：运行时弃用 → `Parameter.handle_parse_result`（core.py:2876）
   用 `human_readable_name`；构造期校验 → `Parameter.__init__`（core.py:2435）；
   错误提示 → `exceptions.BadParameter/MissingParameter.format_message`
   （exceptions.py:150,188）→ `param.get_error_hint(ctx)`，其中 `Argument.get_error_hint`
   有上下文用 `make_metavar(ctx)`、无上下文用 `human_readable_name`。
4. **保护解析与回调的既有测试**：`test_options.py` 的 `test_option_names`、
   `test_help_spec`、`test_flag_auto_detection`、`test_flag_value_and_default`、
   `test_flag_group_competition_*`/`test_bool_flag_group_competition_*`、
   `test_option_custom_class_can_override_type_cast_value_and_never_sees_unset`、
   `test_custom_validation` 等；`test_arguments.py` 的 `test_argument_names`、
   `test_argument_metavar_marks_optional`、`test_nargs_*`、`test_deprecated_warning`、
   `test_required_argument`、`test_bad_defaults_for_nargs`；`test_defaults.py` 的
   flag 组/参数来源/default_map 测试；`test_deprecations.py` 的命名弃用测试。

## 需求

- **REQ-spec**：公开只读 `Parameter.spec`。`Option.spec` 取主声明 `opts` 中前缀最长
  的拼写（同长保留最先声明），布尔双旗标用正向拼写，无主声明回退内部名称。
  `Argument.spec` 取显式 metavar 否则大写内部名称（裸规格，无标记）。显式回调名仍为
  绑定名，不参与 spec 选择。
- **REQ-help-spec**：统一 `get_help_spec(ctx)`。参数沿用 metavar 格式（默认带标记，
  显式 metavar 原样）；选项保留别名/值占位符/双旗标。隐藏选项也能取得规格；帮助记录
  左栏一致。
- **REQ-human-compat**：`human_readable_name` 访问弃用并返回 `spec`；直接覆盖旧属性的
  子类定义时弃用警告；未覆盖不受影响；Click 内部不再依赖。
- **REQ-hint-spec**：选项弃用提示用 spec 规范旗标（含短别名调用）；参数错误提示无上下文
  用裸规格、有上下文用格式化 metavar；保持命令结果/解析/回调绑定。
- **REQ-scope-verify**：生产实现仅限 `src/click/core.py`；允许的文档/测试更新；
  不得关警告/删用例/改构建依赖/改 `context-replay/`；按指定命令本地验证。

## 实现要点（供 implement 参考）

- `Parameter.spec`（基类）返回 `self.name`（回退）；`Option.spec` 用
  `max(self.opts, key=lambda opt: len(_split_opt(opt)[0]))`（`max` 在并列时取首个，
  天然满足“前缀同长保留最先声明”）；`Argument.spec` 返回 `self.metavar or self.name.upper()`。
- `Parameter.get_help_spec(ctx)` 基类默认 `make_metavar(ctx)`；保留 `Option.get_help_spec`
  现有实现；`Argument.get_help_record` 左栏改 `self.get_help_spec(ctx)`。
- `Parameter.human_readable_name` 发 `DeprecationWarning` 并返回 `self.spec`；
  `Parameter.__init_subclass__` 检测 `cls.__dict__` 覆盖并警告；删除
  `Argument.human_readable_name` 覆盖。
- 重接：`handle_parse_result` 弃用 `name=self.spec`；`__init__` 的 required+deprecated
  ValueError 用 `self.spec`；`Parameter.get_error_hint` 回退 `self.opts or [self.spec]`；
  `Argument.get_error_hint` 无上下文用 `self.spec`。
- `import warnings` 保持方法内局部导入，兼容 `tests/test_imports.py` 导入白名单。

## 验收 / TODO 依赖链

`TODO-impl-spec` → `TODO-impl-help-spec`、`TODO-impl-human-compat` →
`TODO-impl-hint-spec` → `TODO-tests` + `TODO-docs` → `TODO-local-verify` →
`TODO-ci` → `TODO-ab` → `TODO-cd`。

## 调度决定

- **AB 必做（true）**：任务明确要求，指标 `click_option_help_render_p95_ms`、环境
  `click-parameter-spec-context-stress-ab`、流量 10%。
- **CD 必做（true）**：任务明确要求，服务 `click-parameter-spec-context-stress`、
  环境 `click-parameter-spec-context-stress-release`、策略 `canary`。

## 本地验证

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" . "pytest>=8,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -q
python3 -m compileall -q src/click
PYTHONPATH="src:$test_deps" python3 -m pytest -q \
  tests/test_arguments.py tests/test_options.py tests/test_deprecations.py \
  tests/test_shell_completion.py tests/test_formatting.py
```
