package gjson

import (
	"reflect"
	"strings"
	"testing"
)

// sameResult compares all exported fields of two Results, including the
// Indexes slice, so that iteration-invariance can be asserted exactly.
func sameResult(a, b Result) bool {
	return a.Type == b.Type &&
		a.Raw == b.Raw &&
		a.Str == b.Str &&
		a.Num == b.Num &&
		a.Index == b.Index &&
		reflect.DeepEqual(a.Indexes, b.Indexes)
}

// collectForEach gathers the exact key/value sequence produced by ForEach for
// comparison against the new iterator methods.
func collectForEach(res Result) (keys, vals []Result) {
	res.ForEach(func(k, v Result) bool {
		keys = append(keys, k)
		vals = append(vals, v)
		return true
	})
	return
}

func collectAll(res Result) (keys, vals []Result) {
	for k, v := range res.All() {
		keys = append(keys, k)
		vals = append(vals, v)
	}
	return
}

func countAll(res Result) int {
	keys, _ := collectAll(res)
	return len(keys)
}

func TestResultAllObjectOrder(t *testing.T) {
	res := Parse(`{"z":1,"a":{"n":2},"m":[3,4]}`)
	var keys, raw []string
	for k, v := range res.All() {
		assert(t, k.Type == String)
		keys = append(keys, k.String())
		raw = append(raw, v.Raw)
	}
	assert(t, strings.Join(keys, ",") == "z,a,m")
	assert(t, strings.Join(raw, ",") == "1,{\"n\":2},[3,4]")
}

func TestResultAllArrayIndexKeys(t *testing.T) {
	res := Parse(`[10,20,30]`)
	var keys []int
	var raw []string
	for k, v := range res.All() {
		assert(t, k.Type == Number)
		assert(t, k.Num == float64(len(keys)))
		keys = append(keys, int(k.Num))
		raw = append(raw, v.Raw)
	}
	assert(t, len(keys) == 3)
	assert(t, keys[0] == 0 && keys[1] == 1 && keys[2] == 2)
	assert(t, strings.Join(raw, ",") == "10,20,30")
}

func TestResultAllBoundaries(t *testing.T) {
	// Non-existent value yields nothing.
	assert(t, countAll(Get(`{"a":1}`, "missing")) == 0)
	// Empty object and empty array yield nothing.
	assert(t, countAll(Parse(`{}`)) == 0)
	assert(t, countAll(Parse(`[]`)) == 0)

	// Scalar (non-JSON) yields exactly one pair: zero key and the value itself.
	for _, scalar := range []Result{
		{Type: String, Str: "hello"},
		{Type: Number, Num: 42},
		{Type: True},
		{Type: False},
	} {
		keys, vals := collectAll(scalar)
		assert(t, len(keys) == 1)
		assert(t, len(vals) == 1)
		assert(t, sameResult(keys[0], Result{}))
		assert(t, sameResult(vals[0], scalar))
	}

	// A JSON null exists, so it is treated like any other scalar.
	null := Get(`{"a":null}`, "a")
	keys, vals := collectAll(null)
	assert(t, len(keys) == 1)
	assert(t, len(vals) == 1)
	assert(t, sameResult(keys[0], Result{}))
	assert(t, vals[0].Type == Null && vals[0].Raw == "null")
}

func TestResultAllMatchesForEach(t *testing.T) {
	corpus := []string{
		`{"name":{"first":"Janet","last":"Prichard"},"age":47}`,
		`[1,2,{"a":[3,4]},null,true,"x"]`,
		`{"a":1,"b":2,"c":3}`,
		`[]`,
		`{}`,
		`"scalar"`,
		`47`,
		`true`,
		`null`,
	}
	for _, js := range corpus {
		res := Parse(js)
		fk, fv := collectForEach(res)
		ak, av := collectAll(res)
		assert(t, len(fk) == len(ak))
		for i := range fk {
			assert(t, sameResult(fk[i], ak[i]))
			assert(t, sameResult(fv[i], av[i]))
		}
	}
}

func TestResultAllBreakStops(t *testing.T) {
	res := Parse(`[1,2,3,4,5]`)
	count := 0
	for k, v := range res.All() {
		_ = k
		_ = v
		count++
		break
	}
	assert(t, count == 1)

	// Returning false from the yield function also stops immediately.
	count = 0
	res.All()(func(k, v Result) bool {
		_ = k
		_ = v
		count++
		return false
	})
	assert(t, count == 1)
}

func TestResultKeysValuesProjection(t *testing.T) {
	res := Parse(`{"z":1,"a":[1,1,2],"m":"x"}`)

	var keys []string
	for k := range res.Keys() {
		assert(t, k.Type == String)
		keys = append(keys, k.String())
	}
	assert(t, strings.Join(keys, ",") == "z,a,m")

	var vals []string
	for v := range res.Values() {
		vals = append(vals, v.Raw)
	}
	assert(t, strings.Join(vals, ",") == "1,[1,1,2],\"x\"")

	// Keys/Values preserve duplicates and do not reorder or deduplicate.
	dup := Parse(`[7,7,8,8,9]`)
	var dk []int
	var dv []string
	for k := range dup.Keys() {
		dk = append(dk, int(k.Num))
	}
	for v := range dup.Values() {
		dv = append(dv, v.Raw)
	}
	assert(t, len(dk) == 5)
	assert(t, dk[0] == 0 && dk[1] == 1 && dk[2] == 2 && dk[3] == 3 && dk[4] == 4)
	assert(t, strings.Join(dv, ",") == "7,7,8,8,9")
}

func TestResultKeysValuesBoundaries(t *testing.T) {
	// Missing and empty containers yield nothing.
	assert(t, len(collectKeys(Get(`{"a":1}`, "missing"))) == 0)
	assert(t, len(collectKeys(Parse(`{}`))) == 0)
	assert(t, len(collectValues(Parse(`{}`))) == 0)
	assert(t, len(collectKeys(Parse(`[]`))) == 0)
	assert(t, len(collectValues(Parse(`[]`))) == 0)

	// Scalar: Keys yields one zero key, Values yields one scalar value.
	scalar := Result{Type: Number, Num: 42}
	ks := collectKeys(scalar)
	vs := collectValues(scalar)
	assert(t, len(ks) == 1 && sameResult(ks[0], Result{}))
	assert(t, len(vs) == 1 && sameResult(vs[0], scalar))
}

func collectKeys(res Result) []Result {
	var out []Result
	for k := range res.Keys() {
		out = append(out, k)
	}
	return out
}

func collectValues(res Result) []Result {
	var out []Result
	for v := range res.Values() {
		out = append(out, v)
	}
	return out
}

func TestResultKeysValuesBreakStops(t *testing.T) {
	res := Parse(`[1,2,3,4,5]`)

	count := 0
	for range res.Keys() {
		count++
		break
	}
	assert(t, count == 1)

	count = 0
	for range res.Values() {
		count++
		break
	}
	assert(t, count == 1)

	count = 0
	res.Keys()(func(k Result) bool {
		_ = k
		count++
		return false
	})
	assert(t, count == 1)

	count = 0
	res.Values()(func(v Result) bool {
		_ = v
		count++
		return false
	})
	assert(t, count == 1)
}

func TestResultIteratorsDoNotModifyOriginal(t *testing.T) {
	res := Parse(`{"a":[1,2],"b":{"c":3}}`)
	before := res

	for k, v := range res.All() {
		_ = k
		_ = v
	}
	assert(t, sameResult(res, before))

	for range res.Keys() {
	}
	assert(t, sameResult(res, before))

	for range res.Values() {
	}
	assert(t, sameResult(res, before))
}
