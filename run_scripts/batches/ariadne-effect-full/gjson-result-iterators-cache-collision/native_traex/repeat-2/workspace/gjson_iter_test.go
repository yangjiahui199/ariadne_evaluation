package gjson

import (
	"reflect"
	"testing"
)

// collectIterAll gathers the key and value strings from Result.All.
func collectIterAll(r Result) (keys, values []string) {
	for key, value := range r.All() {
		keys = append(keys, key.String())
		values = append(values, value.String())
	}
	return
}

func TestResultAllObject(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"c":3}`)
	keys, values := collectIterAll(r)
	if !reflect.DeepEqual(keys, []string{"b", "a", "c"}) {
		t.Fatalf("expected keys [b a c], got %v", keys)
	}
	if !reflect.DeepEqual(values, []string{"1", "2", "3"}) {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}
}

func TestResultAllArray(t *testing.T) {
	r := Parse(`[10,20,30]`)
	keys, values := collectIterAll(r)
	if !reflect.DeepEqual(keys, []string{"0", "1", "2"}) {
		t.Fatalf("expected keys [0 1 2], got %v", keys)
	}
	if !reflect.DeepEqual(values, []string{"10", "20", "30"}) {
		t.Fatalf("expected values [10 20 30], got %v", values)
	}
}

func TestResultAllScalar(t *testing.T) {
	r := Result{Type: String, Str: "Hello"}
	keys, values := collectIterAll(r)
	if !reflect.DeepEqual(keys, []string{""}) {
		t.Fatalf("expected a single empty key, got %v", keys)
	}
	if !reflect.DeepEqual(values, []string{"Hello"}) {
		t.Fatalf("expected values [Hello], got %v", values)
	}
}

func TestResultAllMissingAndEmpty(t *testing.T) {
	for _, r := range []Result{
		{},
		{Type: Null},
		Parse(`{}`),
		Parse(`[]`),
	} {
		keys, values := collectIterAll(r)
		if len(keys) != 0 || len(values) != 0 {
			t.Fatalf("expected no items for %#v, got keys %v values %v",
				r, keys, values)
		}
	}
}

func TestResultKeysAndValues(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"b":3}`)
	var keys []string
	for key := range r.Keys() {
		keys = append(keys, key.String())
	}
	// Duplicate keys are preserved and never reordered or deduplicated.
	if !reflect.DeepEqual(keys, []string{"b", "a", "b"}) {
		t.Fatalf("expected keys [b a b], got %v", keys)
	}
	var values []string
	for value := range r.Values() {
		values = append(values, value.String())
	}
	if !reflect.DeepEqual(values, []string{"1", "2", "3"}) {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}

	arr := Parse(`[4,5,6]`)
	var idx []string
	for key := range arr.Keys() {
		idx = append(idx, key.String())
	}
	if !reflect.DeepEqual(idx, []string{"0", "1", "2"}) {
		t.Fatalf("expected array keys [0 1 2], got %v", idx)
	}
}

func TestResultIteratorsMatchForEach(t *testing.T) {
	for _, json := range []string{
		`{"name":{"first":"Janet","last":"Prichard"},"asd\nf":"\ud83d\udd13","age":47}`,
		`[1,2,3,4,5]`,
		`"scalar"`,
		`null`,
	} {
		r := Parse(json)
		var wantKeys, wantValues []string
		r.ForEach(func(key, value Result) bool {
			wantKeys = append(wantKeys, key.String())
			wantValues = append(wantValues, value.String())
			return true
		})
		gotKeys, gotValues := collectIterAll(r)
		if !reflect.DeepEqual(gotKeys, wantKeys) ||
			!reflect.DeepEqual(gotValues, wantValues) {
			t.Fatalf("All() mismatch for %q: got keys %v values %v, "+
				"want keys %v values %v", json, gotKeys, gotValues,
				wantKeys, wantValues)
		}

		var keyOnly []string
		for key := range r.Keys() {
			keyOnly = append(keyOnly, key.String())
		}
		if !reflect.DeepEqual(keyOnly, wantKeys) {
			t.Fatalf("Keys() mismatch for %q: got %v, want %v",
				json, keyOnly, wantKeys)
		}

		var valueOnly []string
		for value := range r.Values() {
			valueOnly = append(valueOnly, value.String())
		}
		if !reflect.DeepEqual(valueOnly, wantValues) {
			t.Fatalf("Values() mismatch for %q: got %v, want %v",
				json, valueOnly, wantValues)
		}
	}
}

func TestResultIteratorsStopEarly(t *testing.T) {
	r := Parse(`{"a":1,"b":2,"c":3}`)
	var count int
	for _, value := range r.All() {
		_ = value
		count++
		if count == 2 {
			break
		}
	}
	if count != 2 {
		t.Fatalf("expected break to stop after 2 items, got %d", count)
	}

	// A yield returning false must also stop immediately.
	count = 0
	iter := r.Values()
	iter(func(Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("expected false yield to stop after 1 item, got %d", count)
	}
}
