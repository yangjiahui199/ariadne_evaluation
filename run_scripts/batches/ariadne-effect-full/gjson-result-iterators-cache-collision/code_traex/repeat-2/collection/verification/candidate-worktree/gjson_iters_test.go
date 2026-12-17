package gjson

import (
	"testing"
)

// TestResultIterators verifies that Result.All/Keys/Values produce the same
// sequence of keys and values as ForEach and can be used directly with range.
func TestResultIterators(t *testing.T) {
	// Object: keys and values are yielded in original order.
	obj := Parse(`{"b":2,"a":1,"c":3}`)
	var allKeys []string
	var allVals []string
	for k, v := range obj.All() {
		allKeys = append(allKeys, k.String())
		allVals = append(allVals, v.String())
	}
	assert(t, len(allKeys) == 3 && allKeys[0] == "b" &&
		allKeys[1] == "a" && allKeys[2] == "c")
	assert(t, len(allVals) == 3 && allVals[0] == "2" &&
		allVals[1] == "1" && allVals[2] == "3")

	// Keys projects only the keys, in the same order.
	var keys []string
	for k := range obj.Keys() {
		keys = append(keys, k.String())
	}
	assert(t, len(keys) == 3 && keys[0] == "b" && keys[1] == "a" &&
		keys[2] == "c")

	// Values projects only the values, in the same order.
	var values []string
	for v := range obj.Values() {
		values = append(values, v.String())
	}
	assert(t, len(values) == 3 && values[0] == "2" && values[1] == "1" &&
		values[2] == "3")

	// Array: numeric indices are yielded as keys.
	arr := Parse(`["x","y","z"]`)
	var idx []int64
	var arrVals []string
	for k, v := range arr.All() {
		idx = append(idx, k.Int())
		arrVals = append(arrVals, v.String())
	}
	assert(t, len(idx) == 3 && idx[0] == 0 && idx[1] == 1 && idx[2] == 2)
	assert(t, len(arrVals) == 3 && arrVals[0] == "x" && arrVals[1] == "y" &&
		arrVals[2] == "z")

	var arrKeys []string
	for k := range arr.Keys() {
		arrKeys = append(arrKeys, k.String())
	}
	assert(t, len(arrKeys) == 3 && arrKeys[0] == "0" && arrKeys[1] == "1" &&
		arrKeys[2] == "2")

	// Scalar: yields exactly one element with an empty key.
	scalar := Parse(`42`)
	var scalarCount int
	var scalarKey, scalarValue Result
	for k, v := range scalar.All() {
		scalarKey = k
		scalarValue = v
		scalarCount++
	}
	assert(t, scalarCount == 1)
	assert(t, scalarKey.String() == "")
	assert(t, scalarValue.String() == "42")

	// Missing value: yields nothing.
	missing := Result{}
	var missingCount int
	for range missing.All() {
		missingCount++
	}
	assert(t, missingCount == 0)

	// Empty container: yields nothing.
	var emptyCount int
	for range Parse(`{}`).All() {
		emptyCount++
	}
	assert(t, emptyCount == 0)
	var emptyArrCount int
	for range Parse(`[]`).All() {
		emptyArrCount++
	}
	assert(t, emptyArrCount == 0)
}

// TestResultIteratorEarlyStop verifies that breaking out of a range loop, or
// a yield returning false, stops iteration immediately.
func TestResultIteratorEarlyStop(t *testing.T) {
	json := `{"a":1,"b":2,"c":3,"d":4,"e":5}`

	var count int
	for k, v := range Parse(json).All() {
		_ = k
		_ = v
		count++
		if count == 2 {
			break
		}
	}
	assert(t, count == 2)

	// A false return from the yield function stops iteration as well.
	seen := 0
	Parse(json).All()(func(k, v Result) bool {
		_ = k
		_ = v
		seen++
		return seen < 2
	})
	assert(t, seen == 2)

	// Keys and Values also stop on break.
	var keyCount int
	for range Parse(json).Keys() {
		keyCount++
		break
	}
	assert(t, keyCount == 1)

	var valCount int
	for range Parse(json).Values() {
		valCount++
		break
	}
	assert(t, valCount == 1)
}

// TestResultIteratorsDoNotMutate verifies that iterating with Keys/Values does
// not modify the original Result.
func TestResultIteratorsDoNotMutate(t *testing.T) {
	obj := Parse(`{"a":1,"b":2}`)
	before := obj
	for range obj.Keys() {
	}
	for range obj.Values() {
	}
	for range obj.All() {
	}
	assert(t, obj.Type == before.Type)
	assert(t, obj.Raw == before.Raw)
	assert(t, obj.Str == before.Str)
	assert(t, obj.Num == before.Num)
	assert(t, obj.Index == before.Index)
}
