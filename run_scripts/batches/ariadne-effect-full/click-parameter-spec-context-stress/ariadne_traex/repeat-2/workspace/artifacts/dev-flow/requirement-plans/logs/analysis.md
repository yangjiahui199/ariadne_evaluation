# requirement_plan 分析与自检记录

## 读取回放

- 按 `context-replay/manifest.json` 顺序读取全部 77 段（`context-001.txt` .. `context-077.txt`），每段一次 `Read` 调用，正文完整返回，无截断。
- 原始正文累计 640,409 字节，与 manifest `source_bytes` 一致；无无法返回的片段。
- 读取记录落于 `source-files.json`（含每段 chunk_id / 源路径 / 行范围 / 字节数 / manifest sha256 / read_status）。

## 四条结论

1. 主旗标与内部绑定名分离：`Option._parse_decls` 拆出 `opts` / `secondary_opts` / `name`，标识符声明作显式绑定名，否则由最长前缀主旗标派生出绑定名。
2. 裸规格与帮助左栏差异：裸规格是消息用最小名称（无标记），帮助左栏是完整渲染列（别名/占位符/双旗标/标记）。
3. 错误/弃用路径：弃用走 `Parameter.handle_parse_result`，错误走 `exceptions.py` 的 `format_message` → `param.get_error_hint(ctx)`。
4. 既有测试保护解析与回调：`test_options.py` / `test_arguments.py` / `test_deprecations.py` 等（详见 plan.json analysis_conclusions）。

## 门禁自检与自愈

- 首轮自检 `todos_traceable` 失败：需求侧 `todos` 列表未与 TODO 侧 `requirement_ids` 双向一致（跨需求的 `todo-docs`/`todo-tests`/`todo-ci` 未回填到需求侧）。
- 自愈：把每个需求的 `todos` 列表补全为反向映射的完整集合。
- 复检：五项门禁全部 `passed`；`result.json` 通过 `jsonschema` 对 output.schema.json 校验；`input.json` 满足 input schema；`source-files.json` 完整性与字节数校验通过。

## 产出

- `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`、`logs/`。
- `plan_action=created`，`invalidated_nodes=[]`。
- 本阶段不修改生产源码、不执行本地测试、不启动 CI/AB/CD。
