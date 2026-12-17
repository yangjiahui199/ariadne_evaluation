package gjson

import (
	"fmt"
	"testing"
)

func TestIterAll(t *testing.T) {
	// Objects keep their original order, including duplicate keys.
	res := Parse(`{"b":2,"a":1,"c":3,"a":4}`)
	var keys, vals []string
	for k, v := range res.All() {
		keys = append(keys, k.String())
		vals = append(vals, v.String())
	}
	assert(t, fmt.Sprint(keys) == "[b a c a]")
	assert(t, fmt.Sprint(vals) == "[2 1 3 4]")

	// Arrays keep their order and use numeric indexes as keys.
	res = Parse(`[10,20,30]`)
	keys, vals = nil, nil
	for k, v := range res.All() {
		keys = append(keys, k.String())
		vals = append(vals, v.String())
	}
	assert(t, fmt.Sprint(keys) == "[0 1 2]")
	assert(t, fmt.Sprint(vals) == "[10 20 30]")

	// A scalar yields exactly one item with an empty key.
	res = Parse(`"hello"`)
	var n int
	for k, v := range res.All() {
		assert(t, !k.Exists())
		assert(t, v.String() == "hello")
		n++
	}
	assert(t, n == 1)
}

func TestIterKeysValues(t *testing.T) {
	res := Parse(`{"b":2,"a":1,"c":3,"a":4}`)
	var keys, vals []string
	for k := range res.Keys() {
		keys = append(keys, k.String())
	}
	for v := range res.Values() {
		vals = append(vals, v.String())
	}
	assert(t, fmt.Sprint(keys) == "[b a c a]")
	assert(t, fmt.Sprint(vals) == "[2 1 3 4]")

	// Array keys are numeric strings.
	res = Parse(`[10,20,30]`)
	keys = nil
	for k := range res.Keys() {
		keys = append(keys, k.String())
	}
	assert(t, fmt.Sprint(keys) == "[0 1 2]")

	// A scalar yields one empty key and one value.
	res = Parse(`"hello"`)
	n := 0
	for k := range res.Keys() {
		assert(t, !k.Exists())
		n++
	}
	assert(t, n == 1)
	m := 0
	for v := range res.Values() {
		assert(t, v.String() == "hello")
		m++
	}
	assert(t, m == 1)
}

func TestIterEmptyAndMissing(t *testing.T) {
	// A non-existent result yields nothing.
	for _, r := range []Result{{}, Get(`{}`, "missing")} {
		n := 0
		for range r.All() {
			n++
		}
		assert(t, n == 0)
		n = 0
		for range r.Keys() {
			n++
		}
		assert(t, n == 0)
		n = 0
		for range r.Values() {
			n++
		}
		assert(t, n == 0)
	}

	// Empty containers yield nothing.
	for _, raw := range []string{`{}`, `[]`} {
		res := Parse(raw)
		n := 0
		for range res.All() {
			n++
		}
		assert(t, n == 0)
		n = 0
		for range res.Keys() {
			n++
		}
		assert(t, n == 0)
		n = 0
		for range res.Values() {
			n++
		}
		assert(t, n == 0)
	}
}

func TestIterEarlyStop(t *testing.T) {
	res := Parse(`{"a":1,"b":2,"c":3}`)

	// A range `break` stops iteration immediately.
	var keys []string
	for k := range res.Keys() {
		keys = append(keys, k.String())
		break
	}
	assert(t, fmt.Sprint(keys) == "[a]")

	// A yield returning false stops iteration after one item.
	calls := 0
	res.All()(func(k, v Result) bool {
		calls++
		return false
	})
	assert(t, calls == 1)

	calls = 0
	res.Keys()(func(k Result) bool {
		calls++
		return false
	})
	assert(t, calls == 1)

	calls = 0
	res.Values()(func(v Result) bool {
		calls++
		return false
	})
	assert(t, calls == 1)
}

func TestIterMatchesForEach(t *testing.T) {
	res := Parse(`{"b":2,"a":1,"c":3,"a":4}`)

	var feKeys, feVals []string
	res.ForEach(func(k, v Result) bool {
		feKeys = append(feKeys, k.String())
		feVals = append(feVals, v.String())
		return true
	})

	var allKeys, allVals []string
	for k, v := range res.All() {
		allKeys = append(allKeys, k.String())
		allVals = append(allVals, v.String())
	}
	assert(t, fmt.Sprint(allKeys) == fmt.Sprint(feKeys))
	assert(t, fmt.Sprint(allVals) == fmt.Sprint(feVals))

	// Iteration must not modify the underlying result.
	before := res.Raw
	for range res.All() {
	}
	for range res.Keys() {
	}
	for range res.Values() {
	}
	assert(t, res.Raw == before)
	assert(t, res.String() == before)
}
