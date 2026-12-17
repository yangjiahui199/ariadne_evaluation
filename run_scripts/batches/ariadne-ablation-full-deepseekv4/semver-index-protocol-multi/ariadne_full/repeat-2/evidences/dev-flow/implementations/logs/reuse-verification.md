# 复用核验记录（reused）

- 核验时间：2026-12-06T08:40:56Z
- 结论：`reused`（现有实现已完整覆盖本阶段最新有效需求与实现 TODO，含 REQ-15/C-12 三类场景回归口径，无需重复编码）。

## 依据

上游 `artifacts/dev-flow/requirement-plans/` 最新有效计划在 08:28:41Z 追加 REQ-15、AC-15.1..15.3、C-12，并将 TODO-IMP-2/5/7 摘要明确为「不删除/弱化或跳过（skip/xfail）旧用例、不放松既有断言、不使用真实外部服务」。该次调整使 `dev_flow_ablation/implement` 失效，需按新口径重验。

## 复用核验

1. 源码/测试快照未变：
   - `dev_sim snapshot src/semver/version.py --project-root . --json` → `f2a7b2355fdf4d39cc34bc04bfa3387d5bff442a19181986f367d41b585bfe01`
   - `dev_sim snapshot tests/test_index.py --project-root . --json` → `98428dadb0c4fded29f956a4170a3affb1cea88515377b383326e5b8a065ddbb`
   - 均与 `source.json` / `implementation.json#snapshots` 记录的 ID 一致，源码与测试自上次实现未再改动。
2. 三类场景回归（REQ-15/AC-15.1）已覆盖：
   - 场景(1) 直接下标 `__index__`：`Idx` 类 + `test_version_info_should_be_accessed_with_index_object`、`test_index_object_is_equivalent_to_same_int`。
   - 场景(2) 切片 start/stop `__index__`（保留 step、缺省起止与单元素返回语义）：`test_version_info_should_be_accessed_with_slice_index_object`、`test_slice_index_object_is_equivalent_to_same_int`（含负 step、None 缺省、单元素）。
   - 场景(3) 仅 `__int__`（不实现 `__index__`）及其他非索引类型仍抛 TypeError：`IntOnly` 类 + `test_version_info_should_throw_type_error_for_int_only_and_non_index`、`test_slice_should_throw_type_error_for_int_only_and_non_index`。
3. 不跳过旧用例/不放松断言/不使用真实外部服务：`tests/test_index.py` 与 `tests/test_compare.py` 无 skip/skipif/xfail/importorskip，断言未放宽，无网络/数据库/第三方 API 等真实外部服务调用。
4. 负索引限制与不相关行为不变：`operator.index` 规范化后沿用既有负 start/stop 检查（含 `__index__` 返回负数）与单元素/未定义部分规则；普通 int/slice 行为不变；依赖与构建配置未改。

## 测试结果

隔离依赖安装：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（安装 pytest 9.2.0）。

命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`

结果：`176 passed in 0.28s`，退出码 0，无 skipped/error/failed。
