# Rule review (attempt 0004)

Scope: local review of the working-tree diff of `mapstructure.go`, `mapstructure_test.go`
and `README.md`, plus a dependency check against `go.mod`. Verdict: **PASS** — no rule
violations found, and the four regression scenarios requested by the assignment are all
covered by new tests that actually run and pass.

## 1. Files touched

`git diff --stat` shows exactly three tracked files modified, with **0 deletions**:

| file | change |
| --- | --- |
| `mapstructure.go` | +38 lines (struct→map pointer expansion + one reflect helper) |
| `mapstructure_test.go` | +345 lines (test types + 8 new test funcs, `"time"` stdlib import) |
| `README.md` | +24 lines (documentation of struct→map pointer behavior) |

No other tracked files changed. `go.mod` is untouched (`module github.com/mitchellh/mapstructure`,
`go 1.14`, no `require` block, no `go.sum`). **No new dependency introduced.**

## 2. mapstructure.go — what changed

Two hunks, both in the struct→map direction (`decodeMapFromStruct`):

1. A guarded dereference added before the `switch v.Kind()` dispatch:

   ```go
   if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct &&
       structHasTaggedField(v.Elem().Type(), d.config.TagName) {
       v = v.Elem()
   }
   ```

   This only fires for **non-nil pointers to structs that have at least one exported field
   carrying a non-empty config tag**. Such values are dereferenced and then recursively
   expanded into a nested map by the existing `case reflect.Struct` branch.

2. New helper `structHasTaggedField(t reflect.Type, tagName string) bool` added after
   `decodeStructFromMap`. It iterates exported fields (`f.PkgPath == ""`) and returns true
   on the first non-empty `f.Tag.Get(tagName)`. Pure `reflect`, no new imports.

## 3. Four-scenario coverage verification

| Scenario | Code path exercised | New test(s) |
| --- | --- | --- |
| 嵌套标签 (nested tags) | tagged pointer → nested map, single and multi level | `TestDecode_TaggedPointerStructToMap`, `TestDecode_TaggedPointerStructToMap_MultiLevel` |
| squash | tagged pointer inside a `,squash`-flattened embedded struct is expanded and merged | `TestDecode_TaggedPointerSquash_StructToMap` |
| 显式 TagName | `DecoderConfig.TagName = "custom"` drives both tag detection and nested keys | `TestDecode_TaggedPointerStructToMap_CustomTagName` |
| nil/时间类型叶子值 | nil pointers, `*time.Time`, and scalar pointers are preserved as leaves; nil never panics | `TestDecode_TaggedPointerStructToMap_NilAndUntagged`, `TestDecode_NilPointerInSquashContainer`, `TestDecode_TimePointerPreserved`, `TestDecode_ScalarPointersPreserved` |

Leaf-preservation reasoning (why the guard is correct):

- `*time.Time` is a pointer to a struct, but `time.Time` has only unexported fields, so
  `structHasTaggedField` returns false and the pointer is written as-is.
- `*int`/`*string`/`*bool` fail `v.Elem().Kind() == reflect.Struct`, so they stay leaf pointers.
- A `*UntaggedInner` with no config tags returns false, so it stays a pointer value.
- `!v.IsNil()` short-circuits before any `Elem()` dereference, so a nil pointer falls through
  to the `default` branch and is written as nil — including inside a `,squash` container.

## 4. No skipped old cases / no relaxed assertions / no external services

- The full suite command is `go test -count=1 ./...` with no `-run`/`-skip` filter and no
  `t.Skip` in the new tests; `-count=1` disables test caching. All existing tests ran and passed.
- The diff is insertions-only (407 insertions, 0 deletions): no existing test assertion was
  removed, weakened, or re-scoped.
- `go.mod` has no `require`/`replace` and no `go.sum`; the only new import is the stdlib
  `"time"`. No external service, network, or third-party dependency is used.

## 5. Reverse decode (map→struct) untouched

The only diff hunk whose context mentions `decodeStructFromMap` is the addition of the new
helper *after* that function's closing brace; `decodeStructFromMap`'s body is not modified.
No `decode*FromMap` logic changed. **map→struct reverse decoding rules are unchanged.**

## 6. Minor observations (non-blocking, within scope)

- `structHasTaggedField` treats any non-empty tag value (including `mapstructure:"-"`) as a
  "config tag". A pointer to a struct whose only tagged field is `-` would be expanded into a
  (possibly empty) nested map instead of being preserved as a pointer. This matches the
  documented contract and does not affect the map→struct direction, panic safety, or deps.
- The helper inspects only *direct* exported fields (it does not recurse into anonymous fields),
  so pointers to structs that are only transitively tagged are not expanded — consistent with
  the tests and README wording.

## Verdict

The changes are confined to the struct→map leaf-preservation behavior and add the four
requested regression scenarios; they do not alter map→struct decoding, skip no existing cases,
relax no existing assertions, and introduce no dependencies. PASS.
