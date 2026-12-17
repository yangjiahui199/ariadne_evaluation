package gjson

import "testing"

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

func TestResultIteratorsObject(t *testing.T) {
	res := Parse(`{"name":"Janet","age":47,"active":true}`)

	var keys, values []string
	for key, value := range res.All() {
		keys = append(keys, key.String())
		values = append(values, value.String())
	}
	assert(t, equalStrings(keys, []string{"name", "age", "active"}))
	assert(t, equalStrings(values, []string{"Janet", "47", "true"}))

	var ks, vs []string
	for key := range res.Keys() {
		ks = append(ks, key.String())
	}
	for value := range res.Values() {
		vs = append(vs, value.String())
	}
	assert(t, equalStrings(ks, keys))
	assert(t, equalStrings(vs, values))
}

func TestResultIteratorsArray(t *testing.T) {
	res := Parse(`[10,20,30]`)

	var keys, values []string
	for key, value := range res.All() {
		keys = append(keys, key.String())
		values = append(values, value.String())
	}
	assert(t, equalStrings(keys, []string{"0", "1", "2"}))
	assert(t, equalStrings(values, []string{"10", "20", "30"}))

	for key := range res.Keys() {
		assert(t, key.Type == Number)
	}
	for value := range res.Values() {
		assert(t, value.Type == Number)
	}
}

func TestResultIteratorsMissingAndEmpty(t *testing.T) {
	// A non-existent result iterates nothing.
	res := Result{}
	var n int
	for range res.All() {
		n++
	}
	assert(t, n == 0)
	for range res.Keys() {
		n++
	}
	assert(t, n == 0)
	for range res.Values() {
		n++
	}
	assert(t, n == 0)

	// A missing path iterates nothing.
	res = Get(`{"a":1}`, "missing")
	n = 0
	for range res.All() {
		n++
	}
	assert(t, n == 0)

	// Empty containers iterate nothing.
	res = Parse(`{}`)
	n = 0
	for range res.All() {
		n++
	}
	assert(t, n == 0)
	res = Parse(`[]`)
	n = 0
	for range res.All() {
		n++
	}
	assert(t, n == 0)
}

func TestResultIteratorsScalar(t *testing.T) {
	// A scalar iterates exactly one pair with an empty key.
	res := Parse(`"hello"`)
	var keys, values []string
	for key, value := range res.All() {
		keys = append(keys, key.String())
		values = append(values, value.String())
	}
	assert(t, equalStrings(keys, []string{""}))
	assert(t, equalStrings(values, []string{"hello"}))

	// Keys projects the empty key, Values projects the scalar.
	var ks, vs []string
	for key := range res.Keys() {
		ks = append(ks, key.String())
	}
	for value := range res.Values() {
		vs = append(vs, value.String())
	}
	assert(t, equalStrings(ks, []string{""}))
	assert(t, equalStrings(vs, []string{"hello"}))
}

func TestResultIteratorsBreak(t *testing.T) {
	res := Parse(`[1,2,3,4,5]`)
	var n int
	for _, value := range res.All() {
		_ = value
		n++
		break
	}
	assert(t, n == 1)

	n = 0
	for range res.Values() {
		n++
		break
	}
	assert(t, n == 1)
}
