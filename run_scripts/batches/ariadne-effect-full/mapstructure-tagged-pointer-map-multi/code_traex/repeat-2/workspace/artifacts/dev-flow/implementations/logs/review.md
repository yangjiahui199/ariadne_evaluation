# Implement Local Review

- reviewed_at_utc: 2026-11-27T22:03:13Z
- reviewer: implement agent (fixed serial dev_flow)
- scope: `git diff` of working tree (unstaged), files allowed by requirement plan.
- round: REQ-14 / TODO-14 (复核累计交付，review-only + UT，无代码改动)

## Round summary

This round's task is REQ-14 / TODO-14: re-verify, against the current candidate,
that the completed `Decode from struct to map` change, its three boundaries, the
automated regression tests, and the README description are mutually consistent.
Per the task, if no defect is found, no new feature or change is produced. This
round made no business-file change (the only writes are the implementation
records under `artifacts/dev-flow/implementations/`); the review is followed by
`go test -count=1 ./...`, with the command, exit code and result saved.

## Files changed

`git diff` still touches exactly the three files allowed by the plan
(`mapstructure.go` struct→map path, `mapstructure_test.go`, `README.md`):

- README.md (69 insertions)
- mapstructure.go (61 insertions, 1 deletion)
- mapstructure_test.go (497 insertions)

`go.mod`, `decode_hooks.go`, `error.go`, and the other test files are unchanged;
no new dependency is introduced. Re-computed snapshots this round are identical
to the previous implementation record (source=b60fbd5fd6…, test=a8c5184e61…,
review=8991094fe6…), confirming no business file changed since the last
implementation round.

## Review findings (per-requirement consistency check)

1. **REQ-1 — non-nil tagged struct pointer expansion**
   `decodeMapFromStruct` dereferences a field when it is a non-nil pointer to a
   struct whose pointed-to type has at least one non-empty configured tag
   (`structHasTag(v.Elem().Type(), d.config.TagName)`), then falls through to
   the `reflect.Struct` branch and recursively decodes a nested map. Verified in
   `mapstructure.go` at the dereference branch and the `structHasTag` helper.

2. **REQ-9 / boundaries — leaf values preserved**
   - `*time.Time`: pointer to struct but `structHasTag(time.Time)` is false, so it
     is not dereferenced and is kept as `*time.Time` in the map.
   - `*string`/`*int`: pointer to non-struct, kept as-is.
   - `*Basic` (untagged struct pointer): `structHasTag` false, kept as `*Basic`.
   - `time.Time` value: `structHasExportedField` false and no decode hook, so the
     new leaf guard keeps it as a leaf value instead of expanding an empty map.
   Verified in `mapstructure.go` (`structHasTag`, `structHasExportedField`, and
   the `reflect.Struct` leaf guard) and asserted in
   `TestDecode_LeafValues_FromStructToMap`.

3. **REQ-10 — nil pointer never panics**
   The `,squash` branch now checks `!v.IsNil()` before `v.Elem()`, so a nil
   embedded pointer flattened by `,squash` returns an error rather than panicking;
   ordinary nil pointer fields stay in the default branch and are not expanded.
   Verified in `mapstructure.go` and `TestDecode_NilEmbeddedPointerSquash_FromStructToMap`
   (expects an error, i.e. no panic).

4. **REQ-7 / REQ-8 — squash and custom TagName**
   Squash-flattened containers recurse through the same `decodeMapFromStruct`, so
   tagged pointer fields inside them are expanded; the tag name is read from
   `d.config.TagName` (no hardcoded `mapstructure` in new logic). Verified in
   `TestDecode_TaggedPointerSquash_FromStructToMap` and
   `TestDecode_TaggedPointerCustomTagName_FromStructToMap`.

5. **REQ-11 — reverse map→struct unchanged**
   The diff only touches `decodeMapFromStruct` and the two new helper functions;
   `decodeStructFromMap` / `decodePtr` are untouched. Existing reverse-decoding
   tests pass.

6. **REQ-12 — discoverable, runnable regression**
   `TestDecode_FromStructToMap_Regression` is a plain `TestXxx` with `t.Run`
   sub-cases covering nested tags (single/multi-level), squash, explicit
   `DecoderConfig.TagName`, and nil/time leaf values. `go test -list` lists it and
   all other struct→map tests; no `t.Skip` and no external service.

7. **REQ-13 / REQ-5 — README consistency**
   The `## Struct to Map` section's example (`Backend{host,port}` + `Config{Name,
   Backend *Backend}`) matches the implementation: the untagged `Backend` field
   key is the field name and the non-nil tagged pointer is expanded into a nested
   map keyed by the pointed-to struct's tags (`host`/`port`). The three stated
   boundaries (nil pointer, untagged struct pointer, time/scalar leaf types) match
   the implementation. `DecoderConfig.TagName`, `,squash`, and unchanged reverse
   decoding are documented accurately.

## Verification

- Command: `go test -count=1 ./...`
- Exit code: 0
- Result: `ok github.com/mitchellh/mapstructure 0.010s`
- Raw output saved to `artifacts/dev-flow/implementations/logs/go-test.log`.
- `go test -list 'FromStructToMap|TaggedPointer|LeafValues|NilEmbeddedPointer'`
  lists all struct→map tests including `TestDecode_FromStructToMap_Regression`.
- No simulated compile, deploy, functional test, AB, or CD was executed.

## Conclusion

The accumulated delivery is internally consistent: the code change, its three
boundaries, the automated regression tests, and the README description agree,
and `go test -count=1 ./...` exits 0. No defect found, so no new code or doc
change was made this round. Review: pass.

---

# Implement Round Review — REQ-15~REQ-18 (task: 在审核过的最新候选上完成 CI、AB、CD)

- reviewed_at_utc: 2026-11-27T22:20:54Z
- reviewer: implement agent (fixed serial dev_flow)
- round: REQ-15~REQ-18（本轮 task 为 CI/AB/CD，无实现变更）

## Round summary

本轮 task 要求在审核过的最新候选上完成 CI、AB、CD。requirement_plan 已追加
REQ-15（完整 CI 五子阶段）、REQ-16（AB）、REQ-17（CD）、REQ-18（T8/T9 快照），
对应 TODO-15~TODO-18（plan 中 status=pending）。这些是后续节点 ci_test /
ab_validate / cd_release 的验证、发布与快照绑定工作，不在本 implement 节点执行，
本节点不标记其为完成，也不执行模拟编译/部署/功能测试/AB/CD。

本节点只核验：现有实现（REQ-1~REQ-14 / TODO-1~TODO-14）未变且仍覆盖全部有效
实现需求；本轮未制造任何业务文件改动（满足 no_source_change_this_round）。

## Verification

- `git diff --stat`：仍仅 mapstructure.go（61+/1-）、mapstructure_test.go（497+）、
  README.md（69+），三个允许文件；go.mod/decode_hooks.go/error.go 及其他测试文件未改动，
  无新增依赖。
- 重新计算快照（dev_sim snapshot）：
  - source_snapshot=b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39（entry_count=4）
  - test_snapshot=a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa（entry_count=5）
  - review_snapshot=8991094fe6e36f754030d870c71f87c846983fc0e0f827e9c7213c2a2c07d49b（entry_count=13）
  三项均与上一轮实现记录完全一致，证明本轮未改任何业务文件。
- `go test -count=1 ./...`：退出码 0，`ok github.com/mitchellh/mapstructure 0.010s`。
- 未执行模拟编译、部署、功能测试、AB、CD（属后续节点）。

## Conclusion

本轮无实现 TODO、无代码/文档改动；现有实现仍满足 REQ-1~REQ-14。REQ-15~REQ-18
交由后续节点执行。implementation_action=reused，invalidated_nodes 为空。
Review: pass。
