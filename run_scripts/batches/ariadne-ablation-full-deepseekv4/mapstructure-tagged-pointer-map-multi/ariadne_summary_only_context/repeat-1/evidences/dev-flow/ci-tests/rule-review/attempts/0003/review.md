# Rule review (attempt 0003)

Scope: local review of the working-tree diff of `mapstructure.go`, `mapstructure_test.go`
and `README.md`, plus a dependency check against `go.mod`. Verdict: **PASS** — no rule
violations found for the requested scope.

## 1. Files touched

`git diff --stat` shows exactly three tracked files modified (407 insertions, 0 deletions):

| file | change |
| --- | --- |
| `mapstructure.go` | +38 lines (struct→map pointer expansion + one reflect helper) |
| `mapstructure_test.go` | +345 lines (test types + 8 new test funcs, `"time"` stdlib import) |
| `README.md` | +24 lines (documentation of struct→map pointer behavior) |

No other tracked files changed. `go.mod` is untouched (`module github.com/mitchellh/mapstructure`,
`go 1.14`, no `require` block, no `go.sum`). **No new dependency introduced.**

## 2. mapstructure.go — what changed

Two hunks, both in the struct→map direction:

1. In `decodeMapFromStruct` (line ~943): before the `switch v.Kind()` dispatch, a guarded
   dereference is added:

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
   `decodeStructFromMap` (line ~1455). It iterates exported fields (`f.PkgPath == ""`) and
   returns true on the first non-empty `f.Tag.Get(tagName)`. Pure `reflect`, no new imports.

## 3. Scope confirmation (the four claims in the task)

- **Leaf preservation — time types**: `*time.Time` is a pointer to a struct, but `time.Time`
  has no exported field carrying a config tag, so `structHasTaggedField` returns false and
  the value is written as-is by the `default` branch (verified by `TestDecode_TimePointerPreserved`).
- **Leaf preservation — scalar pointers**: `*int`/`*string`/`*bool` fail `v.Elem().Kind() ==
  reflect.Struct`, so they are written as-is (verified by `TestDecode_ScalarPointersPreserved`).
- **Leaf preservation — untagged leaf structs**: a `*UntaggedInner` with no config tags
  returns false from `structHasTaggedField`, so it stays a pointer value
  (verified by `TestDecode_TaggedPointerStructToMap_NilAndUntagged`).
- **Nil pointer never panics**: the `!v.IsNil()` guard short-circuits before any `Elem()`/
  dereference; a nil pointer falls through to the `default` branch and is written as nil.
  Verified for both a tagged field and inside a `,squash`-flattened container
  (`TestDecode_TaggedPointerStructToMap_NilAndUntagged`, `TestDecode_NilPointerInSquashContainer`).

## 4. Reverse decode (map→struct) untouched

The only diff hunk whose context header mentions `decodeStructFromMap` is the addition of the
new helper *after* that function's closing brace; `decodeStructFromMap`'s body is not modified.
No change to any `decode*FromMap` logic. **map→struct reverse decoding rules are unchanged.**

## 5. Dependency check

`go.mod` has no `require`/`replace` directives and no `go.sum` exists; the test file adds only
the standard-library `"time"` import. **No new dependency.**

## 6. Minor observations (non-blocking, within scope)

- `structHasTaggedField` treats any non-empty tag value (including `mapstructure:"-"`) as a
  "config tag". A pointer to a struct whose only tagged field is `-` would therefore be
  expanded into a (possibly empty) nested map instead of being preserved as a pointer. This
  matches the documented contract ("at least one field with a config tag") and does not affect
  the map→struct direction, panic safety, or dependencies.
- The helper only inspects *direct* exported fields (it does not recurse into anonymous/embedded
  fields). Pointers to structs that are only transitively tagged (tags solely on nested embedded
  structs) are not expanded. This matches the new tests and the README wording.

## Verdict

The changes are confined to the struct→map leaf-preservation behavior (time types, scalar
pointers, untagged leaf structs) and nil-pointer safety; they do not alter map→struct decoding
and introduce no dependencies. PASS.
