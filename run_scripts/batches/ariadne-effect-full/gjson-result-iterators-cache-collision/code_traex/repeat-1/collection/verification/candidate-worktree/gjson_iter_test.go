package gjson

import (
	"reflect"
	"testing"
)

func TestResultAllObjectOrder(t *testing.T) {
	json := `{"z":1,"a":2,"m":3}`
	var keys, vals []string
	for k, v := range Parse(json).All() {
		keys = append(keys, k.String())
		vals = append(vals, v.Raw)
	}
	assert(t, len(keys) == 3)
	assert(t, keys[0] == "z" && keys[1] == "a" && keys[2] == "m")
	assert(t, vals[0] == "1" && vals[1] == "2" && vals[2] == "3")
}

func TestResultAllArrayIndexes(t *testing.T) {
	json := `[10,20,30]`
	var keys, vals []string
	for k, v := range Parse(json).All() {
		keys = append(keys, k.String())
		vals = append(vals, v.Raw)
	}
	assert(t, len(keys) == 3)
	assert(t, keys[0] == "0" && keys[1] == "1" && keys[2] == "2")
	assert(t, vals[0] == "10" && vals[1] == "20" && vals[2] == "30")
}

func TestResultAllScalar(t *testing.T) {
	// A scalar (non-JSON) result yields a single (empty key, value) pair.
	json := `"hello"`
	var count int
	for k, v := range Parse(json).All() {
		assert(t, k.Type == Null && k.Raw == "" && k.Str == "")
		assert(t, v.String() == "hello")
		count++
	}
	assert(t, count == 1)

	count = 0
	for _, v := range (Result{Type: True}).All() {
		assert(t, v.Type == True)
		count++
	}
	assert(t, count == 1)

	count = 0
	for _, v := range (Result{Type: Number, Num: 42}).All() {
		assert(t, v.Num == 42)
		count++
	}
	assert(t, count == 1)

	count = 0
	for _, v := range Parse("null").All() {
		assert(t, v.Type == Null)
		count++
	}
	assert(t, count == 1)
}

func TestResultAllMissing(t *testing.T) {
	var count int
	for range (Result{}).All() {
		count++
	}
	assert(t, count == 0)

	count = 0
	for range Get(`{"a":1}`, "missing").All() {
		count++
	}
	assert(t, count == 0)
}

func TestResultAllEmptyContainers(t *testing.T) {
	var count int
	for range Parse(`{}`).All() {
		count++
	}
	assert(t, count == 0)

	count = 0
	for range Parse(`[]`).All() {
		count++
	}
	assert(t, count == 0)

	count = 0
	for range Parse(`{"a":{}}`).Get("a").All() {
		count++
	}
	assert(t, count == 0)
}

func TestResultAllBreak(t *testing.T) {
	json := `{"a":1,"b":2,"c":3}`
	var count int
	for range Parse(json).All() {
		count++
		break
	}
	assert(t, count == 1)
}

func TestResultAllYieldFalse(t *testing.T) {
	json := `{"a":1,"b":2,"c":3}`
	var count int
	Parse(json).All()(func(k, v Result) bool {
		count++
		return count < 2
	})
	assert(t, count == 2)
}

func TestResultKeys(t *testing.T) {
	json := `{"z":1,"a":2,"m":3}`
	var keys []string
	for k := range Parse(json).Keys() {
		keys = append(keys, k.String())
	}
	assert(t, len(keys) == 3)
	assert(t, keys[0] == "z" && keys[1] == "a" && keys[2] == "m")

	// Array keys are numeric string indexes.
	keys = nil
	for k := range Parse(`[10,20]`).Keys() {
		keys = append(keys, k.String())
	}
	assert(t, len(keys) == 2)
	assert(t, keys[0] == "0" && keys[1] == "1")
}

func TestResultValues(t *testing.T) {
	json := `{"z":1,"a":2,"m":3}`
	var vals []string
	for v := range Parse(json).Values() {
		vals = append(vals, v.Raw)
	}
	assert(t, len(vals) == 3)
	assert(t, vals[0] == "1" && vals[1] == "2" && vals[2] == "3")
}

func TestResultKeysValuesDoNotMutate(t *testing.T) {
	json := `{"a":1,"b":2}`
	res := Parse(json)
	raw, str, num := res.Raw, res.Str, res.Num
	idx, idxs := res.Index, res.Indexes

	var count int
	for range res.Keys() {
		count++
	}
	assert(t, count == 2)
	for range res.Values() {
	}
	assert(t, res.Raw == raw && res.Str == str && res.Num == num)
	assert(t, res.Index == idx && reflect.DeepEqual(res.Indexes, idxs))
}

func TestResultKeysValuesStop(t *testing.T) {
	json := `{"a":1,"b":2,"c":3}`
	var count int
	for range Parse(json).Keys() {
		count++
		break
	}
	assert(t, count == 1)

	count = 0
	for range Parse(json).Values() {
		count++
		break
	}
	assert(t, count == 1)
}

func TestResultAllMatchesForEach(t *testing.T) {
	json := `{"a":1,"b":[10,20],"c":"x"}`
	var viaForEach, viaAll []string
	Parse(json).ForEach(func(k, v Result) bool {
		viaForEach = append(viaForEach, k.String()+"="+v.Raw)
		return true
	})
	for k, v := range Parse(json).All() {
		viaAll = append(viaAll, k.String()+"="+v.Raw)
	}
	assert(t, len(viaForEach) == len(viaAll))
	for i := range viaForEach {
		assert(t, viaForEach[i] == viaAll[i])
	}
}
