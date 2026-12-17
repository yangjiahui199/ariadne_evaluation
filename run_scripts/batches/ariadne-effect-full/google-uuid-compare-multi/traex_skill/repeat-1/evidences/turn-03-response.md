Review and unit tests complete. Summary:

**Changes reviewed**
- `util.go`: added `bytes` import and package-level `Compare(a, b UUID) int` returning `bytes.Compare(a[:], b[:])` (byte-wise lexicographic, -1/0/+1 on the raw 16-byte representation).
- `util_test.go` (new): expanded `TestCompare` to cover:
  - first differing byte decides the result, even when later bytes of the smaller one are larger (`first01` vs `first00RestFF` → +1)
  - last byte participates (`low` vs `last` → -1)
  - unsigned byte comparison (`0x80 > 0x7f > 0x00`)
  - not version-bit ordering (two version-4 UUIDs differ only in the low nibble of byte 6, still ordered by raw byte)
  - not timestamp-only ordering (difference in byte 8, outside v1 timestamp bytes 0-7, still affects ordering)
  - antisymmetry asserted for every case

**Commands and results**
- `gofmt -l util.go util_test.go` → no output, exit code `0`
- `go test -count=1 ./...` → `ok github.com/google/uuid 0.040s`, exit code `0`

No changes to UUID representation, generation, parsing, dependencies, or unrelated behavior.