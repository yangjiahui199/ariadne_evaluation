package gjson

import (
	"testing"
)

func resultsEqual(a, b Result) bool {
	return a.Type == b.Type && a.Raw == b.Raw && a.Str == b.Str &&
		a.Num == b.Num && a.Index == b.Index
}

func TestResultAllObjectOrder(t *testing.T) {
	json := `{"z":1,"a":2,"m":3}`
	r := Parse(json)
	var keys, vals []string
	for k, v := range r.All() {
		keys = append(keys, k.String())
		vals = append(vals, v.Raw)
	}
	if len(keys) != 3 || keys[0] != "z" || keys[1] != "a" || keys[2] != "m" {
		t.Fatalf("unexpected keys %v", keys)
	}
	if len(vals) != 3 || vals[0] != "1" || vals[1] != "2" || vals[2] != "3" {
		t.Fatalf("unexpected values %v", vals)
	}
}

func TestResultAllArrayIndexes(t *testing.T) {
	r := Parse(`["x","y","z"]`)
	var keys, vals []string
	for k, v := range r.All() {
		if k.Type != Number {
			t.Fatalf("expected numeric key, got %v", k.Type)
		}
		keys = append(keys, k.String())
		vals = append(vals, v.String())
	}
	if len(keys) != 3 || keys[0] != "0" || keys[1] != "1" || keys[2] != "2" {
		t.Fatalf("unexpected keys %v", keys)
	}
	if len(vals) != 3 || vals[0] != "x" || vals[1] != "y" || vals[2] != "z" {
		t.Fatalf("unexpected values %v", vals)
	}
}

func TestResultAllScalar(t *testing.T) {
	r := Result{Type: String, Str: "hello", Raw: `"hello"`}
	var count int
	for k, v := range r.All() {
		if k.Exists() {
			t.Fatalf("expected empty key for scalar, got %v", k)
		}
		if !resultsEqual(v, r) {
			t.Fatalf("expected value %v, got %v", r, v)
		}
		count++
	}
	if count != 1 {
		t.Fatalf("expected 1 iteration for scalar, got %d", count)
	}
}

func TestResultAllMissingEmpty(t *testing.T) {
	emptyJSONs := []string{`{}`, `[]`}
	for _, json := range emptyJSONs {
		r := Parse(json)
		for range r.All() {
			t.Fatalf("expected no iterations for %q", json)
		}
	}
	for range (Result{}).All() {
		t.Fatalf("expected no iterations for non-existent result")
	}
}

func TestResultAllNullParity(t *testing.T) {
	// A JSON null is not a missing value: ForEach yields it once, so the
	// iterators must match that behavior.
	r := Parse(`null`)
	var allCount, keysCount, valsCount int
	for k, v := range r.All() {
		if k.Exists() {
			t.Fatalf("expected empty key for null, got %v", k)
		}
		if !resultsEqual(v, r) {
			t.Fatalf("expected value %v, got %v", r, v)
		}
		allCount++
	}
	for range r.Keys() {
		keysCount++
	}
	for range r.Values() {
		valsCount++
	}
	if allCount != 1 || keysCount != 1 || valsCount != 1 {
		t.Fatalf("expected 1 iteration for null, got all=%d keys=%d vals=%d",
			allCount, keysCount, valsCount)
	}
}

func TestResultKeysValues(t *testing.T) {
	// Duplicate keys ensure no deduplication; original order must be kept.
	json := `{"b":1,"a":2,"b":3}`
	r := Parse(json)
	var keys, vals []string
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	for v := range r.Values() {
		vals = append(vals, v.Raw)
	}
	if len(keys) != 3 || keys[0] != "b" || keys[1] != "a" || keys[2] != "b" {
		t.Fatalf("unexpected keys %v", keys)
	}
	if len(vals) != 3 || vals[0] != "1" || vals[1] != "2" || vals[2] != "3" {
		t.Fatalf("unexpected values %v", vals)
	}

	// Array projection uses numeric indexes for keys.
	arr := Parse(`["x","y"]`)
	var arrKeys, arrVals []string
	for k := range arr.Keys() {
		arrKeys = append(arrKeys, k.String())
	}
	for v := range arr.Values() {
		arrVals = append(arrVals, v.String())
	}
	if len(arrKeys) != 2 || arrKeys[0] != "0" || arrKeys[1] != "1" {
		t.Fatalf("unexpected array keys %v", arrKeys)
	}
	if len(arrVals) != 2 || arrVals[0] != "x" || arrVals[1] != "y" {
		t.Fatalf("unexpected array values %v", arrVals)
	}
}

func TestResultAllEarlyStop(t *testing.T) {
	r := Parse(`[1,2,3,4,5]`)
	var count int
	for _, _ = range r.All() {
		count++
		break
	}
	if count != 1 {
		t.Fatalf("expected 1 iteration after break, got %d", count)
	}

	count = 0
	r.All()(func(_, _ Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("expected 1 iteration after yield false, got %d", count)
	}

	count = 0
	r.Keys()(func(Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("expected 1 key iteration after yield false, got %d", count)
	}

	count = 0
	r.Values()(func(Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("expected 1 value iteration after yield false, got %d", count)
	}
}

func TestResultIteratorsMatchForEach(t *testing.T) {
	json := `{"a":1,"b":[2,3],"c":{"d":4}}`
	r := Parse(json)

	var feKeys, feVals []string
	r.ForEach(func(k, v Result) bool {
		feKeys = append(feKeys, k.String())
		feVals = append(feVals, v.Raw)
		return true
	})

	var allKeys, allVals []string
	for k, v := range r.All() {
		allKeys = append(allKeys, k.String())
		allVals = append(allVals, v.Raw)
	}
	if len(feKeys) != len(allKeys) || len(feVals) != len(allVals) {
		t.Fatalf("All and ForEach produced different lengths")
	}
	for i := range feKeys {
		if feKeys[i] != allKeys[i] || feVals[i] != allVals[i] {
			t.Fatalf("All and ForEach diverged at %d", i)
		}
	}

	var projKeys, projVals []string
	for k := range r.Keys() {
		projKeys = append(projKeys, k.String())
	}
	for v := range r.Values() {
		projVals = append(projVals, v.Raw)
	}
	for i := range feKeys {
		if projKeys[i] != allKeys[i] || projVals[i] != allVals[i] {
			t.Fatalf("Keys/Values diverged from All at %d", i)
		}
	}
}

func TestResultIteratorsDoNotMutate(t *testing.T) {
	json := `{"z":1,"a":2}`
	r := Parse(json)
	before := r
	for range r.All() {
	}
	for range r.Keys() {
	}
	for range r.Values() {
	}
	if r.Type != before.Type || r.Raw != before.Raw || r.Str != before.Str ||
		r.Num != before.Num || r.Index != before.Index {
		t.Fatalf("original result mutated: before=%v after=%v", before, r)
	}
}
