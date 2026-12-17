package gjson

import (
	"testing"
)

// collectAll drains the All iterator into parallel key/value slices.
func collectAll(t *testing.T, r Result) (keys, values []Result) {
	t.Helper()
	for key, value := range r.All() {
		keys = append(keys, key)
		values = append(values, value)
	}
	return keys, values
}

// stringify converts results to strings for compact comparisons.
func stringify(rs []Result) []string {
	out := make([]string, len(rs))
	for i, r := range rs {
		out[i] = r.String()
	}
	return out
}

// equalStrings compares two string slices.
func equalStrings(a, b []string) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}

// sameResult compares the exported fields of two Results.
func sameResult(a, b Result) bool {
	if a.Type != b.Type || a.Raw != b.Raw || a.Str != b.Str ||
		a.Num != b.Num || a.Index != b.Index ||
		len(a.Indexes) != len(b.Indexes) {
		return false
	}
	for i := range a.Indexes {
		if a.Indexes[i] != b.Indexes[i] {
			return false
		}
	}
	return true
}

func TestResultAllObjectOrder(t *testing.T) {
	r := Parse(`{"b":1,"a":2}`)
	keys, values := collectAll(t, r)
	gotKeys := stringify(keys)
	gotValues := stringify(values)
	if !equalStrings(gotKeys, []string{"b", "a"}) {
		t.Fatalf("expected keys [b a], got %v", gotKeys)
	}
	if !equalStrings(gotValues, []string{"1", "2"}) {
		t.Fatalf("expected values [1 2], got %v", gotValues)
	}
	for _, k := range keys {
		if k.Type != String {
			t.Fatalf("expected object key type String, got %v", k.Type)
		}
	}
}

func TestResultAllArrayIndexes(t *testing.T) {
	r := Parse(`[10,20,30]`)
	keys, values := collectAll(t, r)
	if len(keys) != 3 || len(values) != 3 {
		t.Fatalf("expected 3 pairs, got %d/%d", len(keys), len(values))
	}
	want := []string{"10", "20", "30"}
	for i := 0; i < 3; i++ {
		if keys[i].Type != Number || keys[i].Num != float64(i) {
			t.Fatalf("expected array key Number(%d), got %v (%v)",
				i, keys[i].Type, keys[i].Num)
		}
		if values[i].String() != want[i] {
			t.Fatalf("expected value %q, got %q", want[i], values[i].String())
		}
	}
}

func TestResultAllScalar(t *testing.T) {
	for _, json := range []string{`1`, `true`, `false`, `null`, `"x"`} {
		r := Parse(json)
		keys, values := collectAll(t, r)
		if len(keys) != 1 || len(values) != 1 {
			t.Fatalf("scalar %q: expected exactly one pair, got %d/%d",
				json, len(keys), len(values))
		}
		if keys[0].Exists() {
			t.Fatalf("scalar %q: expected empty key, got %#v", json, keys[0])
		}
		if values[0].Raw != r.Raw {
			t.Fatalf("scalar %q: value %#v does not match result %#v",
				json, values[0], r)
		}
	}
}

func TestResultIteratorsMissingAndEmpty(t *testing.T) {
	for _, r := range []Result{
		{},
		Parse(`{}`),
		Parse(`[]`),
		{Type: JSON, Raw: "*invalid*"},
	} {
		if keys, values := collectAll(t, r); len(keys) != 0 ||
			len(values) != 0 {
			t.Fatalf("expected no pairs for %#v, got %d/%d",
				r, len(keys), len(values))
		}
		count := 0
		for range r.Keys() {
			count++
		}
		if count != 0 {
			t.Fatalf("expected no keys for %#v, got %d", r, count)
		}
		count = 0
		for range r.Values() {
			count++
		}
		if count != 0 {
			t.Fatalf("expected no values for %#v, got %d", r, count)
		}
	}
}

func TestResultKeys(t *testing.T) {
	r := Parse(`{"b":1,"a":2}`)
	var keys []string
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	if !equalStrings(keys, []string{"b", "a"}) {
		t.Fatalf("expected object keys [b a], got %v", keys)
	}

	r = Parse(`[10,20,30]`)
	keys = keys[:0]
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	if !equalStrings(keys, []string{"0", "1", "2"}) {
		t.Fatalf("expected array keys [0 1 2], got %v", keys)
	}

	r = Parse(`1`)
	keys = keys[:0]
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	if len(keys) != 1 || keys[0] != "" {
		t.Fatalf("expected one empty scalar key, got %v", keys)
	}
}

func TestResultValues(t *testing.T) {
	r := Parse(`{"b":1,"a":2}`)
	var values []string
	for v := range r.Values() {
		values = append(values, v.String())
	}
	if !equalStrings(values, []string{"1", "2"}) {
		t.Fatalf("expected object values [1 2], got %v", values)
	}

	r = Parse(`[10,20,30]`)
	values = values[:0]
	for v := range r.Values() {
		values = append(values, v.String())
	}
	if !equalStrings(values, []string{"10", "20", "30"}) {
		t.Fatalf("expected array values [10 20 30], got %v", values)
	}

	r = Parse(`"x"`)
	values = values[:0]
	for v := range r.Values() {
		values = append(values, v.String())
	}
	if !equalStrings(values, []string{"x"}) {
		t.Fatalf("expected scalar value [x], got %v", values)
	}
}

func TestResultIteratorsNoDedup(t *testing.T) {
	r := Parse(`{"a":1,"a":2,"a":3}`)
	var keys []string
	var values []string
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	for v := range r.Values() {
		values = append(values, v.String())
	}
	if !equalStrings(keys, []string{"a", "a", "a"}) {
		t.Fatalf("expected duplicate keys preserved, got %v", keys)
	}
	if !equalStrings(values, []string{"1", "2", "3"}) {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}
}

func TestResultIteratorsEarlyStop(t *testing.T) {
	r := Parse(`[1,2,3,4,5]`)

	// yield returning false must stop traversal immediately.
	count := 0
	r.All()(func(key, value Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("yield false: expected 1 yield, got %d", count)
	}

	// Keys stops when the underlying yield returns false.
	count = 0
	r.Keys()(func(key Result) bool {
		count++
		return count < 3
	})
	if count != 3 {
		t.Fatalf("keys yield false: expected 3 yields, got %d", count)
	}

	// Values stops when the underlying yield returns false.
	count = 0
	r.Values()(func(value Result) bool {
		count++
		return count < 3
	})
	if count != 3 {
		t.Fatalf("values yield false: expected 3 yields, got %d", count)
	}

	// break inside range must stop iteration immediately.
	count = 0
	for range r.Values() {
		count++
		if count == 3 {
			break
		}
	}
	if count != 3 {
		t.Fatalf("range break: expected 3 yields, got %d", count)
	}
}

func TestResultIteratorsDoNotModify(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"c":{"x":[1,2,3]}}`)
	r.Index = 7
	r.Indexes = []int{10, 20, 30}
	before := r

	for range r.All() {
	}
	for range r.Keys() {
	}
	for range r.Values() {
	}
	if !sameResult(r, before) {
		t.Fatalf("iteration modified result: before %#v after %#v",
			before, r)
	}
}

func TestResultIteratorsMatchForEach(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"c":[3,4]}`)
	type pair struct{ k, v string }
	var forEachPairs, allPairs []pair
	r.ForEach(func(key, value Result) bool {
		forEachPairs = append(forEachPairs, pair{key.String(), value.String()})
		return true
	})
	for key, value := range r.All() {
		allPairs = append(allPairs, pair{key.String(), value.String()})
	}
	if len(forEachPairs) != len(allPairs) {
		t.Fatalf("All/ForEach length mismatch: %d vs %d",
			len(forEachPairs), len(allPairs))
	}
	for i := range forEachPairs {
		if forEachPairs[i] != allPairs[i] {
			t.Fatalf("All/ForEach mismatch at %d: %v vs %v",
				i, forEachPairs[i], allPairs[i])
		}
	}
}
