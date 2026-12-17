# implement 实现与自检记录

生成时间：2026-12-04T12:58:14Z
implementation_action：implemented（首次完成实现）

## 前置核验

- prepare/installation.json：conclusion=succeeded，cli.snapshot_supported=true，version=0.2.9。
- requirement-plans/gate.json：passed=true，五项门禁全过。
- requirement-plans/result.json：conclusion=succeeded，plan_action=created。
- 结论：上游有效需求计划与安装前置完整，可直接实现 todo-impl-1。

## 实现内容

1. codec.go `parseBytes` 的 `case 41, 45:` 分支：将 `string(b[:9]) != "urn:uuid:"` 改为逐字节 ASCII 大小写折叠比较（新增 `asciiLowerFold`，仅折叠 'A'-'Z'，冒号位置保持固定），保留长度判断、后续主体解析与错误分支不变。
2. 新增 `urn_casefold_test.go`：
   - TestURNCaseInsensitivePrefix：枚举 7 个字母位置的全部 128 种大小写组合，FromString 与 UnmarshalText 均解析为同一 UUID，String() 保持小写 canonical。
   - TestURNCaseInsensitivePrefixMixedCaseBody：大小写混合前缀 + 大写/小写主体（canonical/hashlike）解析一致，String()/MarshalText() 保持小写 canonical。
   - TestURNCaseInsensitivePrefixInvalid：错误命名空间、错误分隔符、错误长度、损坏主体、dash 错位仍返回对应错误（errors.Is 断言 ErrInvalidURNPrefix/ErrIncorrectLength/ErrInvalidFormat/ErrInvalidDashes）。

## 本地验证

- GOTOOLCHAIN=go1.25.0 go test -count=1 ./... → exit 0
- go build ./... → exit 0
- go test -count=1 -run 'FromString|Unmarshal|Parse' . → exit 0
- go test -count=1 -run 'TestURNCaseInsensitivePrefix' -v . → exit 0（全部子用例通过）

## 范围与快照

- 改动前：scope.json + baseline.json（review snapshot 8bdf5d2b...，22 项）。
- 改动后：source_snapshot=c2d84ee33ee98f93937377c3591a1eae698b45e82d45a6ce3f82ae4000e689a2（6 项）、test_snapshot=1427cdde131f4c67d22bd3315e3d8eada0aaa6fafeb535dc26d095904f347a10（7 项）、review_snapshot=bd408af34ef14e0b5ee53f77ab0e27bc93c06a90af3157f5d5f22ea77e1c7cb8（23 项）。

## 门禁自检

- todos_implemented：passed（todo-impl-1 有真实代码依据，边界落实）。
- diff_valid：passed（仅 codec.go 解析部分 + 新增 _test.go）。
- scope_valid：passed（未触碰 protected_paths / forbidden_modify，未删弱测试）。
- snapshot_recorded：passed（范围、基线、改动后三组快照及原始响应均已保存并对应）。

## 下游失效

源码变化使 ci_test、ab_validate、cd_release 需基于当前 source_snapshot 重新验证；本 Node 仅记录实现证据，不宣称后续阶段通过。
