package gjson

import (
	"reflect"
	"testing"
)

func collectAll(t *testing.T, res Result) (keys, values []Result) {
	t.Helper()
	for key, value := range res.All() {
		keys = append(keys, key)
		values = append(values, value)
	}
	return keys, values
}

func collectKeys(t *testing.T, res Result) []Result {
	t.Helper()
	var keys []Result
	for key := range res.Keys() {
		keys = append(keys, key)
	}
	return keys
}

func collectValues(t *testing.T, res Result) []Result {
	t.Helper()
	var values []Result
	for value := range res.Values() {
		values = append(values, value)
	}
	return values
}

func resultStrings(results []Result) []string {
	strs := make([]string, len(results))
	for i, r := range results {
		strs[i] = r.String()
	}
	return strs
}

func TestIterAllObjectOrder(t *testing.T) {
	res := Parse(`{"name":"Janet","age":47,"skills":["a","b"]}`)
	keys, values := collectAll(t, res)

	if got, want := resultStrings(keys), []string{"name", "age", "skills"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("keys = %v, want %v", got, want)
	}
	if got, want := resultStrings(values), []string{"Janet", "47", `["a","b"]`}; !reflect.DeepEqual(got, want) {
		t.Fatalf("values = %v, want %v", got, want)
	}
	// Object keys are String results holding the raw key name.
	for i, key := range keys {
		if key.Type != String {
			t.Fatalf("key[%d] type = %v, want String", i, key.Type)
		}
		if key.Str != resultStrings(keys)[i] {
			t.Fatalf("key[%d].Str = %q, want %q", i, key.Str, resultStrings(keys)[i])
		}
	}
}

func TestIterAllArrayIndexes(t *testing.T) {
	res := Parse(`["a","b","c"]`)
	keys, values := collectAll(t, res)

	if got, want := resultStrings(keys), []string{"0", "1", "2"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("keys = %v, want %v", got, want)
	}
	if got, want := resultStrings(values), []string{"a", "b", "c"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("values = %v, want %v", got, want)
	}
	// Array keys are Number results with Num equal to the index.
	for i, key := range keys {
		if key.Type != Number {
			t.Fatalf("key[%d] type = %v, want Number", i, key.Type)
		}
		if key.Num != float64(i) {
			t.Fatalf("key[%d].Num = %v, want %d", i, key.Num, i)
		}
	}
}

func TestIterKeysValuesProjection(t *testing.T) {
	res := Parse(`{"b":1,"a":2,"c":3}`)
	keys, values := collectAll(t, res)

	// Keys() and Values() are exact projections of All().
	if got, want := resultStrings(collectKeys(t, res)), resultStrings(keys); !reflect.DeepEqual(got, want) {
		t.Fatalf("Keys() = %v, want %v", got, want)
	}
	if got, want := resultStrings(collectValues(t, res)), resultStrings(values); !reflect.DeepEqual(got, want) {
		t.Fatalf("Values() = %v, want %v", got, want)
	}
}

func TestIterKeysValuesNoDedup(t *testing.T) {
	res := Parse(`{"a":1,"a":2,"b":3}`)
	keys, values := collectAll(t, res)

	if got, want := resultStrings(keys), []string{"a", "a", "b"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("keys = %v, want %v (duplicates preserved)", got, want)
	}
	if got, want := resultStrings(values), []string{"1", "2", "3"}; !reflect.DeepEqual(got, want) {
		t.Fatalf("values = %v, want %v", got, want)
	}
	if got, want := resultStrings(collectKeys(t, res)), resultStrings(keys); !reflect.DeepEqual(got, want) {
		t.Fatalf("Keys() = %v, want %v", got, want)
	}
}

func TestIterMissingEmpty(t *testing.T) {
	cases := []Result{
		{},          // non-existent
		Parse("{}"), // empty object
		Parse("[]"), // empty array
	}
	for i, res := range cases {
		allKeys, allValues := collectAll(t, res)
		if n := len(allKeys); n != 0 {
			t.Fatalf("case %d: All() yielded %d items, want 0", i, n)
		}
		if n := len(allValues); n != 0 {
			t.Fatalf("case %d: All() yielded %d values, want 0", i, n)
		}
		if n := len(collectKeys(t, res)); n != 0 {
			t.Fatalf("case %d: Keys() yielded %d items, want 0", i, n)
		}
		if n := len(collectValues(t, res)); n != 0 {
			t.Fatalf("case %d: Values() yielded %d items, want 0", i, n)
		}
	}
}

func TestIterScalar(t *testing.T) {
	cases := []struct {
		res   Result
		value string
		typ   Type
	}{
		{Parse(`"hello"`), "hello", String},
		{Parse(`42`), "42", Number},
		{Parse(`true`), "true", True},
		{Parse(`false`), "false", False},
		{Parse(`null`), "", Null},
	}
	for _, c := range cases {
		keys, values := collectAll(t, c.res)
		if len(keys) != 1 || len(values) != 1 {
			t.Fatalf("scalar %v: All() yielded (%d,%d) items, want (1,1)",
				c.res.String(), len(keys), len(values))
		}
		if !reflect.DeepEqual(keys[0], Result{}) {
			t.Fatalf("scalar %v: key = %+v, want empty Result", c.res.String(), keys[0])
		}
		if values[0].Type != c.typ {
			t.Fatalf("scalar %v: value type = %v, want %v", c.res.String(), values[0].Type, c.typ)
		}
		if got := values[0].String(); got != c.value {
			t.Fatalf("scalar %v: value.String() = %q, want %q", c.res.String(), got, c.value)
		}

		if ks := collectKeys(t, c.res); len(ks) != 1 || !reflect.DeepEqual(ks[0], Result{}) {
			t.Fatalf("scalar %v: Keys() = %+v, want one empty Result", c.res.String(), ks)
		}
		if vs := collectValues(t, c.res); len(vs) != 1 || vs[0].String() != c.value {
			t.Fatalf("scalar %v: Values() = %+v, want one %q", c.res.String(), vs, c.value)
		}
	}
}

func TestIterBreakStops(t *testing.T) {
	res := Parse(`["a","b","c","d","e","f"]`)

	// Breaking out of range must stop iteration immediately.
	var count int
	for value := range res.Values() {
		_ = value
		count++
		if count == 3 {
			break
		}
	}
	if count != 3 {
		t.Fatalf("break stopped after %d items, want 3", count)
	}
}

func TestIterYieldFalseStops(t *testing.T) {
	res := Parse(`{"a":1,"b":2,"c":3,"d":4,"e":5}`)

	// A yield returning false must also stop the underlying iteration.
	var count int
	res.All()(func(_, _ Result) bool {
		count++
		return count < 2
	})
	if count != 2 {
		t.Fatalf("yield false stopped after %d items, want 2", count)
	}

	count = 0
	res.Keys()(func(_ Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("Keys yield false stopped after %d items, want 1", count)
	}
}

func TestIterOriginalResultUnchanged(t *testing.T) {
	res := Parse(`{"a":1,"b":[2,3]}`)
	before := res

	_, _ = collectAll(t, res)
	_ = collectKeys(t, res)
	_ = collectValues(t, res)

	if !reflect.DeepEqual(res, before) {
		t.Fatalf("result mutated by iteration:\nbefore = %+v\nafter  = %+v", before, res)
	}
}

func TestIterForEachParity(t *testing.T) {
	res := Parse(`{"x":[1,2,{"y":3}],"z":true,"w":null}`)

	var forEachKeys, forEachValues []Result
	res.ForEach(func(key, value Result) bool {
		forEachKeys = append(forEachKeys, key)
		forEachValues = append(forEachValues, value)
		return true
	})

	keys, values := collectAll(t, res)
	if got, want := resultStrings(keys), resultStrings(forEachKeys); !reflect.DeepEqual(got, want) {
		t.Fatalf("All() keys = %v, want %v", got, want)
	}
	if got, want := resultStrings(values), resultStrings(forEachValues); !reflect.DeepEqual(got, want) {
		t.Fatalf("All() values = %v, want %v", got, want)
	}
}
