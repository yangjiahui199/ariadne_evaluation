package gjson

import (
	"reflect"
	"testing"
)

// resultsEqual compares two Results, including the Indexes slice.
func resultsEqual(a, b Result) bool {
	return reflect.DeepEqual(a, b)
}

// collectAllPairs runs result.All() to completion and returns the key and
// value slices in yield order.
func collectAllPairs(res Result) (keys, values []Result) {
	for k, v := range res.All() {
		keys = append(keys, k)
		values = append(values, v)
	}
	return keys, values
}

// collectKeys runs result.Keys() to completion and returns the yielded keys.
func collectKeys(res Result) (keys []Result) {
	for k := range res.Keys() {
		keys = append(keys, k)
	}
	return keys
}

// collectValues runs result.Values() to completion and returns the yielded
// values.
func collectValues(res Result) (values []Result) {
	for v := range res.Values() {
		values = append(values, v)
	}
	return values
}

// TestResultAllObjectOrder verifies that All() yields object key/value pairs
// in the object's original JSON order.
func TestResultAllObjectOrder(t *testing.T) {
	res := Parse(`{"c":1,"a":2,"b":3}`)
	keys, values := collectAllPairs(res)

	wantKeys := []string{"c", "a", "b"}
	wantVals := []string{"1", "2", "3"}
	if len(keys) != len(wantKeys) {
		t.Fatalf("expected %d pairs, got %d", len(wantKeys), len(keys))
	}
	for i, k := range keys {
		if k.Type != String {
			t.Fatalf("key %d: expected Type String, got %v", i, k.Type)
		}
		if k.Str != wantKeys[i] {
			t.Fatalf("key %d: expected %q, got %q", i, wantKeys[i], k.Str)
		}
		if values[i].Raw != wantVals[i] {
			t.Fatalf("value %d: expected raw %q, got %q", i, wantVals[i], values[i].Raw)
		}
	}
}

// TestResultAllArrayIndexes verifies that All() yields number indexes 0..n-1
// as keys for arrays.
func TestResultAllArrayIndexes(t *testing.T) {
	res := Parse(`["a","b","c"]`)
	keys, values := collectAllPairs(res)

	if len(keys) != 3 {
		t.Fatalf("expected 3 pairs, got %d", len(keys))
	}
	for i, k := range keys {
		if k.Type != Number {
			t.Fatalf("key %d: expected Type Number, got %v", i, k.Type)
		}
		if k.Num != float64(i) {
			t.Fatalf("key %d: expected Num %v, got %v", i, float64(i), k.Num)
		}
		if k.Str != "" || k.Raw != "" {
			t.Fatalf("key %d: expected empty Str/Raw, got Str=%q Raw=%q", i, k.Str, k.Raw)
		}
	}
	wantVals := []string{`"a"`, `"b"`, `"c"`}
	for i, v := range values {
		if v.Raw != wantVals[i] {
			t.Fatalf("value %d: expected raw %q, got %q", i, wantVals[i], v.Raw)
		}
	}
}

// TestResultIterKeys verifies that Keys() projects only keys and matches the
// key sequence of All().
func TestResultIterKeys(t *testing.T) {
	res := Parse(`{"x":1,"y":2,"z":3}`)
	allKeys, _ := collectAllPairs(res)
	keys := collectKeys(res)

	if len(keys) != len(allKeys) {
		t.Fatalf("expected %d keys, got %d", len(allKeys), len(keys))
	}
	for i := range keys {
		if !resultsEqual(keys[i], allKeys[i]) {
			t.Fatalf("key %d: Keys()=%+v != All() key=%+v", i, keys[i], allKeys[i])
		}
	}

	arrKeys := collectKeys(Parse(`[10,20]`))
	if len(arrKeys) != 2 || arrKeys[0].Num != 0 || arrKeys[1].Num != 1 {
		t.Fatalf("array Keys() = %+v, want number indexes 0,1", arrKeys)
	}
}

// TestResultIterValues verifies that Values() projects only values and
// matches the value sequence of All().
func TestResultIterValues(t *testing.T) {
	res := Parse(`{"x":1,"y":2,"z":3}`)
	_, allValues := collectAllPairs(res)
	values := collectValues(res)

	if len(values) != len(allValues) {
		t.Fatalf("expected %d values, got %d", len(allValues), len(values))
	}
	for i := range values {
		if !resultsEqual(values[i], allValues[i]) {
			t.Fatalf("value %d: Values()=%+v != All() value=%+v", i, values[i], allValues[i])
		}
	}
}

// TestResultIterMatchesForEach verifies that All() produces exactly the same
// key/value sequence as ForEach for a nested mixed document.
func TestResultIterMatchesForEach(t *testing.T) {
	const json = `{"obj":{"a":1,"b":[2,3]},"arr":[4,5],"str":"s","num":6,"bool":true}`
	res := Parse(json)

	var foreachKeys, foreachValues []Result
	res.ForEach(func(k, v Result) bool {
		foreachKeys = append(foreachKeys, k)
		foreachValues = append(foreachValues, v)
		return true
	})

	keys, values := collectAllPairs(res)
	if len(keys) != len(foreachKeys) || len(values) != len(foreachValues) {
		t.Fatalf("All()=%d pairs, ForEach=%d pairs", len(keys), len(foreachKeys))
	}
	for i := range keys {
		if !resultsEqual(keys[i], foreachKeys[i]) {
			t.Fatalf("key %d: All()=%+v != ForEach=%+v", i, keys[i], foreachKeys[i])
		}
		if !resultsEqual(values[i], foreachValues[i]) {
			t.Fatalf("value %d: All()=%+v != ForEach=%+v", i, values[i], foreachValues[i])
		}
	}
}

// TestResultIterNoDedup verifies duplicate keys and duplicate values are
// preserved as-is.
func TestResultIterNoDedup(t *testing.T) {
	obj := Parse(`{"x":1,"x":2,"x":3}`)
	keys, values := collectAllPairs(obj)
	if len(keys) != 3 {
		t.Fatalf("expected 3 duplicate object keys, got %d", len(keys))
	}
	wantObjVals := []string{"1", "2", "3"}
	for i, k := range keys {
		if k.Str != "x" {
			t.Fatalf("key %d: expected %q, got %q", i, "x", k.Str)
		}
		if values[i].Raw != wantObjVals[i] {
			t.Fatalf("value %d: expected raw %q, got %q", i, wantObjVals[i], values[i].Raw)
		}
	}

	arr := Parse(`[7,7,8,7]`)
	values = collectValues(arr)
	want := []string{"7", "7", "8", "7"}
	if len(values) != len(want) {
		t.Fatalf("expected %d duplicate-preserving array values, got %d", len(want), len(values))
	}
	for i, v := range values {
		if v.Raw != want[i] {
			t.Fatalf("value %d: expected raw %q, got %q", i, want[i], v.Raw)
		}
	}
}

// TestResultIterPreservesResult verifies iteration does not mutate the
// original Result fields.
func TestResultIterPreservesResult(t *testing.T) {
	const json = `{"a":[1,2],"b":{"c":"d"},"e":5}`
	res := Parse(json)
	before := res

	collectAllPairs(res)
	collectKeys(res)
	collectValues(res)

	if !resultsEqual(res, before) {
		t.Fatalf("Result mutated after iteration:\nbefore=%+v\nafter =%+v", before, res)
	}
}

// TestResultIterMissing verifies a non-existent value yields nothing.
func TestResultIterMissing(t *testing.T) {
	res := Get(`{"a":1}`, "missing")
	if res.Exists() {
		t.Fatalf("expected non-existent result, got %+v", res)
	}
	if keys, values := collectAllPairs(res); len(keys) != 0 || len(values) != 0 {
		t.Fatalf("All() on missing value yielded keys=%d values=%d", len(keys), len(values))
	}
	if keys := collectKeys(res); len(keys) != 0 {
		t.Fatalf("Keys() on missing value yielded %d keys", len(keys))
	}
	if values := collectValues(res); len(values) != 0 {
		t.Fatalf("Values() on missing value yielded %d values", len(values))
	}
}

// TestResultIterEmpty verifies empty object and empty array yield nothing.
func TestResultIterEmpty(t *testing.T) {
	for _, json := range []string{`{}`, `[]`} {
		res := Parse(json)
		if keys, values := collectAllPairs(res); len(keys) != 0 || len(values) != 0 {
			t.Fatalf("All() on %s yielded keys=%d values=%d", json, len(keys), len(values))
		}
		if keys := collectKeys(res); len(keys) != 0 {
			t.Fatalf("Keys() on %s yielded %d keys", json, len(keys))
		}
		if values := collectValues(res); len(values) != 0 {
			t.Fatalf("Values() on %s yielded %d values", json, len(values))
		}
	}
}

// TestResultIterScalar verifies scalar results yield once with an empty key.
func TestResultIterScalar(t *testing.T) {
	cases := []struct {
		json string
		raw  string
	}{
		{`"hi"`, `"hi"`},
		{`42`, `42`},
		{`true`, `true`},
	}
	for _, c := range cases {
		res := Parse(c.json)
		keys, values := collectAllPairs(res)
		if len(keys) != 1 || len(values) != 1 {
			t.Fatalf("All() on scalar %s yielded keys=%d values=%d", c.json, len(keys), len(values))
		}
		if !resultsEqual(keys[0], Result{}) {
			t.Fatalf("All() scalar %s key = %+v, want empty Result{}", c.json, keys[0])
		}
		if values[0].Raw != c.raw {
			t.Fatalf("All() scalar %s value raw = %q, want %q", c.json, values[0].Raw, c.raw)
		}

		if ks := collectKeys(res); len(ks) != 1 || !resultsEqual(ks[0], Result{}) {
			t.Fatalf("Keys() scalar %s = %+v, want [Result{}]", c.json, ks)
		}
		if vs := collectValues(res); len(vs) != 1 || vs[0].Raw != c.raw {
			t.Fatalf("Values() scalar %s = %+v, want raw %q", c.json, vs, c.raw)
		}
	}
}

// TestResultIterBreak verifies that breaking out of a range over the
// iterator stops iteration immediately.
func TestResultIterBreak(t *testing.T) {
	res := Parse(`[1,2,3,4,5]`)
	count := 0
	for range res.All() {
		count++
		if count == 2 {
			break
		}
	}
	if count != 2 {
		t.Fatalf("break did not stop iteration: count=%d, want 2", count)
	}

	keyCount := 0
	for range res.Keys() {
		keyCount++
		break
	}
	if keyCount != 1 {
		t.Fatalf("break on Keys() count=%d, want 1", keyCount)
	}

	valCount := 0
	for range res.Values() {
		valCount++
		break
	}
	if valCount != 1 {
		t.Fatalf("break on Values() count=%d, want 1", valCount)
	}
}

// TestResultIterYieldFalse verifies that a yield function returning false
// stops iteration immediately, including the first element.
func TestResultIterYieldFalse(t *testing.T) {
	res := Parse(`[1,2,3]`)

	all := res.All()
	allCount := 0
	all(func(_, _ Result) bool {
		allCount++
		return false
	})
	if allCount != 1 {
		t.Fatalf("All() yield=false produced %d elements, want 1", allCount)
	}

	keys := res.Keys()
	keyCount := 0
	keys(func(Result) bool {
		keyCount++
		return false
	})
	if keyCount != 1 {
		t.Fatalf("Keys() yield=false produced %d elements, want 1", keyCount)
	}

	values := res.Values()
	valCount := 0
	values(func(Result) bool {
		valCount++
		return false
	})
	if valCount != 1 {
		t.Fatalf("Values() yield=false produced %d elements, want 1", valCount)
	}
}
