package gjson

import (
	"iter"
	"reflect"
	"testing"
)

// collectAll drains the All() iterator into two slices for easy assertion.
func collectAll(r Result) (keys, values []Result) {
	for key, value := range r.All() {
		keys = append(keys, key)
		values = append(values, value)
	}
	return
}

// collectStrings projects a result sequence into its String() forms.
func collectStrings(r Result, f func(Result) iter.Seq[Result]) []string {
	out := make([]string, 0)
	for v := range f(r) {
		out = append(out, v.String())
	}
	return out
}

// TestResultIteratorReturnTypes locks the public signatures required by the
// plan at compile time: All() is iter.Seq2[Result, Result], Keys()/Values()
// are iter.Seq[Result].
func TestResultIteratorReturnTypes(t *testing.T) {
	var _ iter.Seq2[Result, Result] = Result{}.All()
	var _ iter.Seq[Result] = Result{}.Keys()
	var _ iter.Seq[Result] = Result{}.Values()
}

func TestResultAllObjectOrder(t *testing.T) {
	r := ParseBytes([]byte(`{"z":1,"a":2,"m":3}`))
	keys, values := collectAll(r)
	if len(keys) != 3 || len(values) != 3 {
		t.Fatalf("expected 3 pairs, got keys=%d values=%d", len(keys), len(values))
	}
	for i, want := range []string{"z", "a", "m"} {
		if keys[i].Type != String {
			t.Fatalf("key %d type = %v, want String", i, keys[i].Type)
		}
		if keys[i].String() != want {
			t.Fatalf("key %d = %q, want %q", i, keys[i].String(), want)
		}
	}
	for i, want := range []string{"1", "2", "3"} {
		if values[i].String() != want {
			t.Fatalf("value %d = %q, want %q", i, values[i].String(), want)
		}
	}
}

func TestResultAllArrayIndexes(t *testing.T) {
	r := ParseBytes([]byte(`[10,20,30]`))
	keys, values := collectAll(r)
	if len(keys) != 3 || len(values) != 3 {
		t.Fatalf("expected 3 pairs, got keys=%d values=%d", len(keys), len(values))
	}
	for i := 0; i < 3; i++ {
		if keys[i].Type != Number {
			t.Fatalf("key %d type = %v, want Number", i, keys[i].Type)
		}
		if keys[i].Num != float64(i) {
			t.Fatalf("key %d = %v, want %d", i, keys[i].Num, i)
		}
		if keys[i].Int() != int64(i) {
			t.Fatalf("key %d Int() = %d, want %d", i, keys[i].Int(), i)
		}
	}
	for i, want := range []string{"10", "20", "30"} {
		if values[i].String() != want {
			t.Fatalf("value %d = %q, want %q", i, values[i].String(), want)
		}
	}
}

func TestResultAllScalarAndNull(t *testing.T) {
	r := ParseBytes([]byte(`42`))
	keys, values := collectAll(r)
	if len(keys) != 1 || len(values) != 1 {
		t.Fatalf("scalar: expected 1 pair, got keys=%d values=%d", len(keys), len(values))
	}
	if keys[0].Exists() {
		t.Fatalf("scalar key should be empty Result, got %+v", keys[0])
	}
	if values[0].String() != "42" {
		t.Fatalf("scalar value = %q, want %q", values[0].String(), "42")
	}

	r = ParseBytes([]byte(`null`))
	keys, values = collectAll(r)
	if len(keys) != 1 || len(values) != 1 {
		t.Fatalf("null: expected 1 pair, got keys=%d values=%d", len(keys), len(values))
	}
	if keys[0].Exists() {
		t.Fatalf("null key should be empty Result, got %+v", keys[0])
	}
	if values[0].Type != Null || values[0].Raw != "null" {
		t.Fatalf("null value = %+v, want Type=Null Raw=null", values[0])
	}
}

func TestResultIteratorsMissingEmpty(t *testing.T) {
	for _, tc := range []struct {
		name string
		r    Result
	}{
		{"non-existent", Result{}},
		{"empty object", ParseBytes([]byte(`{}`))},
		{"whitespace object", ParseBytes([]byte(`{ }`))},
		{"empty array", ParseBytes([]byte(`[]`))},
		{"whitespace array", ParseBytes([]byte(`[ ]`))},
	} {
		if _, values := collectAll(tc.r); len(values) != 0 {
			t.Fatalf("%s: expected no elements, got %d", tc.name, len(values))
		}
		if got := collectStrings(tc.r, Result.Keys); len(got) != 0 {
			t.Fatalf("%s: Keys expected empty, got %v", tc.name, got)
		}
		if got := collectStrings(tc.r, Result.Values); len(got) != 0 {
			t.Fatalf("%s: Values expected empty, got %v", tc.name, got)
		}
	}
}

func TestResultAllBreakStops(t *testing.T) {
	r := ParseBytes([]byte(`[1,2,3,4,5]`))
	var n int
	for _, value := range r.All() {
		n++
		if value.Int() == 3 {
			break
		}
	}
	if n != 3 {
		t.Fatalf("break: expected 3 iterations, got %d", n)
	}
}

func TestResultAllYieldFalseStops(t *testing.T) {
	r := ParseBytes([]byte(`[1,2,3,4,5]`))
	var n int
	r.All()(func(key, value Result) bool {
		n++
		return n < 2
	})
	if n != 2 {
		t.Fatalf("yield false: expected 2 iterations, got %d", n)
	}
}

func TestResultKeysValuesProjection(t *testing.T) {
	// Object: keys preserve order, values keep duplicates in order.
	r := ParseBytes([]byte(`{"b":"x","a":"x","c":"y"}`))
	if got := collectStrings(r, Result.Keys); !reflect.DeepEqual(got, []string{"b", "a", "c"}) {
		t.Fatalf("object Keys = %v, want [b a c]", got)
	}
	if got := collectStrings(r, Result.Values); !reflect.DeepEqual(got, []string{"x", "x", "y"}) {
		t.Fatalf("object Values = %v, want [x x y] (no dedup)", got)
	}

	// Array: keys are numeric indexes, values preserve order and duplicates.
	r = ParseBytes([]byte(`[9,9,7]`))
	if got := collectStrings(r, Result.Keys); !reflect.DeepEqual(got, []string{"0", "1", "2"}) {
		t.Fatalf("array Keys = %v, want [0 1 2]", got)
	}
	if got := collectStrings(r, Result.Values); !reflect.DeepEqual(got, []string{"9", "9", "7"}) {
		t.Fatalf("array Values = %v, want [9 9 7]", got)
	}
}

func TestResultKeysValuesBreakStops(t *testing.T) {
	r := ParseBytes([]byte(`[1,2,3,4,5]`))
	var n int
	for key := range r.Keys() {
		n++
		if key.Int() == 2 {
			break
		}
	}
	if n != 3 {
		t.Fatalf("Keys break: expected 3 iterations, got %d", n)
	}
	n = 0
	for value := range r.Values() {
		n++
		if value.Int() == 3 {
			break
		}
	}
	if n != 3 {
		t.Fatalf("Values break: expected 3 iterations, got %d", n)
	}
}

func TestResultIteratorsDoNotModify(t *testing.T) {
	r := ParseBytes([]byte(`{"a":1,"b":[2,3],"c":"x"}`))
	before := r
	collectAll(r)
	collectStrings(r, Result.Keys)
	collectStrings(r, Result.Values)
	for key := range r.Keys() {
		if !key.Exists() {
			break
		}
	}
	if !reflect.DeepEqual(before, r) {
		t.Fatalf("result mutated by iteration:\nbefore=%+v\nafter =%+v", before, r)
	}
}

func TestResultIteratorsForEachParity(t *testing.T) {
	for _, js := range []string{
		`{"b":1,"a":[true,null],"c":{"d":"e"}}`,
		`[1,2,3]`,
		`"hello"`,
		`null`,
		`{}`,
		`[]`,
		`42`,
	} {
		r := ParseBytes([]byte(js))
		var feKeys, feVals []Result
		r.ForEach(func(key, value Result) bool {
			feKeys = append(feKeys, key)
			feVals = append(feVals, value)
			return true
		})
		allKeys, allVals := collectAll(r)
		if !reflect.DeepEqual(feKeys, allKeys) || !reflect.DeepEqual(feVals, allVals) {
			t.Fatalf("All/ForEach parity mismatch for %s:\nForEach keys=%+v vals=%+v\nAll     keys=%+v vals=%+v",
				js, feKeys, feVals, allKeys, allVals)
		}
		if got := collectStrings(r, Result.Keys); !reflect.DeepEqual(projectStrings(feKeys), got) {
			t.Fatalf("Keys/ForEach parity mismatch for %s: %v vs %v", js, projectStrings(feKeys), got)
		}
		if got := collectStrings(r, Result.Values); !reflect.DeepEqual(projectStrings(feVals), got) {
			t.Fatalf("Values/ForEach parity mismatch for %s: %v vs %v", js, projectStrings(feVals), got)
		}
	}
}

func projectStrings(rs []Result) []string {
	out := make([]string, len(rs))
	for i, r := range rs {
		out[i] = r.String()
	}
	return out
}
