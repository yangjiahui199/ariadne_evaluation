# rule_review 报告（attempt 0005，任务：turn7 更新 SortSlices/SortMaps 公开 GoDoc）

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `fec6aa5c022ba4927511c404a3347d3e5c2131c3afd889b6ba997283a3d02f41`
- source_snapshot: `1fffa1ffcac21413f430e25b80afeab9557fb3618a528f4209ccd48093a502df`
- test_snapshot: `3f3390493c012cc91e6546b2364da67ff4fd115fab1872ea355416aef963c076`
- 对比命令: `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --manifest --json`
- 结论: **passed**（无规则违规，无行为回归）

## 实际差异文件（与基线 bc831bdf 对比）

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是（含 turn7 仅文档更新） |
| cmp/internal/function/func.go | 修改 | 是 |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

无新增/删除文件（review 范围 entry_count 与基线一致，均为 117）；除上述 3 个文件外无其他内容变化。
全部落在 plan.json `constraints.modifiable_paths` 之内，未触碰任何 forbidden_paths。`go.mod` 仍为
`go 1.13`，未提升版本、未新增/删除依赖（`dependencies_unchanged` / `no_new_dependencies` 满足）。

## 本轮变更点（turn7：仅公开 GoDoc 更新）

`cmp/cmpopts/sort.go` 的 `SortSlices` / `SortMaps` 公开注释更新，逐一核验 plan 的
`REQ-doc-godoc` 与 AC-doc-* 对应项：

1. **两种允许签名**：两处 GoDoc 均列出 `func(T, T) bool`（less）与 `func(T, T) int`（三路比较），
   并说明 int 负返回值表示小于、只取符号（不要求恰好 -1）。
2. **切片稳定性**：`SortSlices` GoDoc 说明 int 比较返回 0（视为相等）时保持稳定相对顺序，
   与 bool less 的相等元素相对顺序说明一致。
3. **map 全序与 Comparer 比较键**：`SortMaps` GoDoc 说明 int 比较下两个不同键结果必须非 0
   （全序），并保留展平 `[]struct{K,V}` 与后续 `cmp.Comparer` 比较 K / `K.Equal` 生效的说明。
4. **不就地修改**：两处 GoDoc 均说明排序作用于副本、不就地修改原切片 / map 展平输入。
5. **兼容例子**：两处 GoDoc 均提供覆盖 bool less 与 int compare（`strings.Compare`）两种形式、
   可编译且语义一致的注释例子。

本轮未改动函数签名、实现逻辑、输入校验或任何可观察行为（`SortSlices`/`SortMaps` 函数体、
`sliceSorter`/`mapSorter` 及其 `less`/`checkSort` 逻辑与 turn6 一致，仅注释变化）。

## 门禁

- 允许目录/禁止文件: 通过（仅 3 个允许文件差异，无新增/删除）
- 任务规则（不新增依赖、go.mod 依赖不变、go.mod 未提升版本）: 通过
- 行为回归核验（本轮仅注释，无行为变化）: 通过
