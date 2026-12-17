package gjson

import (
	"reflect"
	"testing"
)

// TestResultAllObject verifies that All yields object keys and values in the
// original JSON order.
func TestResultAllObject(t *testing.T) {
	res := Parse(`{"b":1,"a":2,"c":3}`)
	var keys []string
	var values []int64
	for key, value := range res.All() {
		if key.Type != String {
			t.Fatalf("expected string key, got %v", key.Type)
		}
		keys = append(keys, key.Str)
		values = append(values, value.Int())
	}
	if !reflect.DeepEqual(keys, []string{"b", "a", "c"}) {
		t.Fatalf("expected keys [b a c], got %v", keys)
	}
	if !reflect.DeepEqual(values, []int64{1, 2, 3}) {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}
}

// TestResultAllArray verifies that All yields numeric array indices starting
// at zero in order.
func TestResultAllArray(t *testing.T) {
	res := Parse(`[10,20,30]`)
	var indexes []int
	var values []int64
	for key, value := range res.All() {
		if key.Type != Number {
			t.Fatalf("expected number key, got %v", key.Type)
		}
		indexes = append(indexes, int(key.Num))
		values = append(values, value.Int())
	}
	if !reflect.DeepEqual(indexes, []int{0, 1, 2}) {
		t.Fatalf("expected indexes [0 1 2], got %v", indexes)
	}
	if !reflect.DeepEqual(values, []int64{10, 20, 30}) {
		t.Fatalf("expected values [10 20 30], got %v", values)
	}
}

// TestResultKeysValues verifies that Keys and Values are exact projections of
// All, preserving order and duplicates.
func TestResultKeysValues(t *testing.T) {
	res := Parse(`{"b":1,"a":2,"c":2}`)
	var allKeys []string
	var allValues []int64
	for key, value := range res.All() {
		allKeys = append(allKeys, key.Str)
		allValues = append(allValues, value.Int())
	}
	var keys []string
	for key := range res.Keys() {
		keys = append(keys, key.Str)
	}
	var values []int64
	for value := range res.Values() {
		values = append(values, value.Int())
	}
	if !reflect.DeepEqual(keys, allKeys) {
		t.Fatalf("Keys mismatch: got %v want %v", keys, allKeys)
	}
	if !reflect.DeepEqual(values, allValues) {
		t.Fatalf("Values mismatch: got %v want %v", values, allValues)
	}
}

// TestResultIteratorsMissing verifies that a non-existent value yields nothing.
func TestResultIteratorsMissing(t *testing.T) {
	res := Get(`{"a":1}`, "missing")
	if !res.Exists() {
		// Sanity: the input really is non-existent.
	} else {
		t.Fatal("expected missing result")
	}
	for range res.All() {
		t.Fatal("All yielded a value for a missing result")
	}
	for range res.Keys() {
		t.Fatal("Keys yielded a value for a missing result")
	}
	for range res.Values() {
		t.Fatal("Values yielded a value for a missing result")
	}
}

// TestResultIteratorsEmpty verifies that empty containers yield nothing.
func TestResultIteratorsEmpty(t *testing.T) {
	for _, json := range []string{`{}`, `[]`} {
		res := Parse(json)
		for range res.All() {
			t.Fatalf("All yielded a value for %s", json)
		}
		for range res.Keys() {
			t.Fatalf("Keys yielded a value for %s", json)
		}
		for range res.Values() {
			t.Fatalf("Values yielded a value for %s", json)
		}
	}
}

// TestResultIteratorsScalar verifies that a scalar yields exactly one item with
// an empty key and the scalar itself as the value, matching ForEach.
func TestResultIteratorsScalar(t *testing.T) {
	res := Parse(`42`)
	count := 0
	for key, value := range res.All() {
		if !reflect.DeepEqual(key, Result{}) {
			t.Fatalf("expected empty key, got %#v", key)
		}
		if !reflect.DeepEqual(value, res) {
			t.Fatalf("expected value to equal result, got %#v", value)
		}
		count++
	}
	if count != 1 {
		t.Fatalf("expected 1 iteration, got %d", count)
	}
}

// TestResultIteratorsBreak verifies that breaking out of a range loop stops
// iteration immediately.
func TestResultIteratorsBreak(t *testing.T) {
	res := Parse(`{"a":1,"b":2,"c":3}`)
	count := 0
	for _, value := range res.All() {
		count++
		if value.Int() == 1 {
			break
		}
	}
	if count != 1 {
		t.Fatalf("expected break to stop after 1 item, got %d", count)
	}
}

// TestResultIteratorsYieldFalse verifies that returning false from yield stops
// iteration immediately, mirroring ForEach's early termination.
func TestResultIteratorsYieldFalse(t *testing.T) {
	res := Parse(`[1,2,3]`)
	seen := 0
	seq := res.All()
	seq(func(_, _ Result) bool {
		seen++
		return false
	})
	if seen != 1 {
		t.Fatalf("expected yield false to stop after 1 item, got %d", seen)
	}
}

// TestResultIteratorsUnchanged verifies that iteration does not mutate the
// underlying result.
func TestResultIteratorsUnchanged(t *testing.T) {
	res := Parse(`{"a":1,"b":2}`)
	before := res
	for range res.All() {
	}
	for range res.Keys() {
	}
	for range res.Values() {
	}
	if !reflect.DeepEqual(res, before) {
		t.Fatalf("result changed after iteration: before=%#v after=%#v", before, res)
	}
}

// TestResultIteratorsForEachParity verifies that All yields exactly the same
// sequence as ForEach.
func TestResultIteratorsForEachParity(t *testing.T) {
	res := Parse(`{"a":1,"b":2,"c":3}`)
	var foreach []Result
	res.ForEach(func(key, value Result) bool {
		foreach = append(foreach, key, value)
		return true
	})
	var all []Result
	for key, value := range res.All() {
		all = append(all, key, value)
	}
	if !reflect.DeepEqual(all, foreach) {
		t.Fatalf("All and ForEach sequences differ:\nAll=%v\nForEach=%v", all, foreach)
	}
}
