# Rule review (attempt 0005)

Scope: local review of the current working-tree diff (documentation-only round) plus a
dependency check. Verdict: **PASS** — the change is confined to `README.md`, the
functional changes in `mapstructure.go` / `mapstructure_test.go` have been reverted to
baseline, no code behavior changed, no new dependency was introduced, and the documentation
covers the three required content items.

## 1. Files touched

`git diff --stat` (tracked files) shows exactly one modified file, insertions-only:

| file | change |
| --- | --- |
| `README.md` | +82 lines (struct→map documentation section) |

`git diff` for `mapstructure.go`, `mapstructure_test.go`, `go.mod`, `decode_hooks.go`, and
`error.go` is empty — these files are byte-identical to HEAD
(`7fc623588ea2fe751b2545640e1177931a7f40ef`), i.e. the earlier functional changes were
reverted. `git grep` finds no `structHasTaggedField` helper and no `case reflect.Ptr` inside
`decodeMapFromStruct`, confirming the pointer-expansion implementation was removed and the
struct→map function is back at baseline.

## 2. Pure-documentation / no behavior change (REQ-4)

- Only `README.md` is modified; no `.go` source or test file is modified.
- `mapstructure.go` (code logic), `mapstructure_test.go`, `decode_hooks.go`, `error.go`,
  and `go.mod` are all at baseline — no functional change, no new feature, no behavior
  change.
- `go.mod` has no `require` block and there is no `go.sum`; no new dependency introduced.
- Reverse decode (map→struct) is untouched because no code file changed at all.

## 3. Documentation content coverage (REQ-1/2/3)

The added README section covers each required item:

1. **`Decode from struct to map` new behavior** — the new section "Decoding Structs to
   Maps" states that a non-nil pointer to a struct with at least one exported field carrying
   a config tag is recursively converted into a nested map, whose keys come from the
   pointed-to struct's config tags (honoring tag / omitempty / squash / `-` rules, any
   nesting depth, and `DecoderConfig.TagName` with the `mapstructure` default).
2. **Non-nil pointer with `mapstructure` tag → Map example** — a complete example is given:
   type definitions (`Address`, `Person` with `mapstructure` tags), an input value
   (`Address: &Address{...}`, non-nil tagged pointer), the `Decode(input, &result)` call,
   and the resulting nested map output (`"address"` → `map[string]interface{}{"street": ...,
   "city": ...}`) with keys taken from the inner struct's tags.
3. **Three-way distinction** — the section explicitly distinguishes:
   - **nil pointer**: written as `nil`, never panics (including nil pointers inside
     `,squash`-flattened embedded structs);
   - **pointer with no corresponding config tag**: a pointer to a struct whose exported
     fields carry no config tag is written as-is (the pointer value), not expanded;
   - **time and other leaf types**: `*time.Time` and scalar pointers (`*int`, `*string`,
     `*bool`) are preserved as the original pointer value, never dereferenced or expanded.

The closing paragraph restates the rule ("only a non-nil pointer to a config-tagged struct
is expanded") and the `,squash` + `TagName` notes, matching the documented contract.

## 4. Snapshots

Computed with `dev_sim snapshot ... --json` against the current working tree:

| scope | snapshot_id | generated_at (UTC) |
| --- | --- | --- |
| source (`mapstructure.go decode_hooks.go error.go go.mod`) | `fa6d62ac…413f80e3` | 2026-12-05T17:20:54Z |
| test (5 `*_test.go` files) | `b287cad0…fea9338` | 2026-12-05T17:20:54Z |
| review (`.`, exclude `artifacts`) | `a4d95687…44fe9131` | 2026-12-05T17:20:54Z |

The current `source_snapshot` equals the baseline source snapshot (the reverted
`mapstructure.go` etc. match HEAD), and `mapstructure_test.go` is at baseline, consistent
with a documentation-only round.

## Verdict

Documentation-only change, no code behavior change, no new dependency, and the required
content items are all covered. PASS.
