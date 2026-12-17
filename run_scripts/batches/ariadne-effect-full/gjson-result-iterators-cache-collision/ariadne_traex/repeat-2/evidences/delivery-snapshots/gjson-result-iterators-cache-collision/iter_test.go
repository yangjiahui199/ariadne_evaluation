package gjson

import (
	"testing"
)

func TestResultIterAllObject(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"c":3}`)
	var keys, values []string
	for k, v := range r.All() {
		keys = append(keys, k.String())
		values = append(values, v.String())
	}
	if len(keys) != 3 || keys[0] != "b" || keys[1] != "a" || keys[2] != "c" {
		t.Fatalf("expected keys [b a c], got %v", keys)
	}
	if len(values) != 3 || values[0] != "1" || values[1] != "2" || values[2] != "3" {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}
}

func TestResultIterAllArray(t *testing.T) {
	r := Parse(`[10,20,30]`)
	var keys []int64
	var values []string
	for k, v := range r.All() {
		keys = append(keys, k.Int())
		values = append(values, v.String())
	}
	if len(keys) != 3 || keys[0] != 0 || keys[1] != 1 || keys[2] != 2 {
		t.Fatalf("expected keys [0 1 2], got %v", keys)
	}
	if len(values) != 3 || values[0] != "10" || values[1] != "20" || values[2] != "30" {
		t.Fatalf("expected values [10 20 30], got %v", values)
	}
}

func TestResultIterAllScalar(t *testing.T) {
	r := Parse(`"hello"`)
	var count int
	for k, v := range r.All() {
		if k.Exists() {
			t.Fatalf("expected empty key for scalar, got %q", k.String())
		}
		if v.String() != "hello" {
			t.Fatalf("expected value hello, got %q", v.String())
		}
		count++
	}
	if count != 1 {
		t.Fatalf("expected 1 element, got %d", count)
	}
}

func TestResultIterNull(t *testing.T) {
	r := Parse(`null`)
	var count int
	for k, v := range r.All() {
		if k.Exists() {
			t.Fatalf("expected empty key for null, got %q", k.String())
		}
		if v.Type != Null {
			t.Fatalf("expected null value, got %v", v.Type)
		}
		count++
	}
	if count != 1 {
		t.Fatalf("expected 1 element, got %d", count)
	}
}

func TestResultIterEmpty(t *testing.T) {
	for _, raw := range []string{`{}`, `[]`} {
		r := Parse(raw)
		for range r.All() {
			t.Fatalf("expected no elements for %q", raw)
		}
	}
}

func TestResultIterMissing(t *testing.T) {
	for range (Result{}).All() {
		t.Fatal("expected no elements for non-existent result")
	}
	for range (Result{}).Keys() {
		t.Fatal("expected no keys for non-existent result")
	}
	for range (Result{}).Values() {
		t.Fatal("expected no values for non-existent result")
	}
}

func TestResultIterKeysValues(t *testing.T) {
	r := Parse(`{"b":1,"a":2,"b":3}`)
	var keys, values []string
	for k := range r.Keys() {
		keys = append(keys, k.String())
	}
	for v := range r.Values() {
		values = append(values, v.String())
	}
	// Keys must not reorder or deduplicate.
	if len(keys) != 3 || keys[0] != "b" || keys[1] != "a" || keys[2] != "b" {
		t.Fatalf("expected keys [b a b], got %v", keys)
	}
	if len(values) != 3 || values[0] != "1" || values[1] != "2" || values[2] != "3" {
		t.Fatalf("expected values [1 2 3], got %v", values)
	}
}

func TestResultIterBreak(t *testing.T) {
	r := Parse(`[1,2,3,4,5]`)
	count := 0
	for range r.Values() {
		count++
		if count == 2 {
			break
		}
	}
	if count != 2 {
		t.Fatalf("expected break to stop after 2 elements, got %d", count)
	}
}

func TestResultIterYieldFalse(t *testing.T) {
	r := Parse(`[1,2,3,4,5]`)
	count := 0
	r.All()(func(k, v Result) bool {
		count++
		return false
	})
	if count != 1 {
		t.Fatalf("expected yield false to stop after 1 element, got %d", count)
	}
}

func TestResultIterDoesNotModify(t *testing.T) {
	r := Parse(`{"b":1,"a":[2,3]}`)
	before := r
	for range r.All() {
	}
	for range r.Keys() {
	}
	for range r.Values() {
	}
	if r.Raw != before.Raw || r.Type != before.Type || r.Str != before.Str ||
		r.Num != before.Num || r.Index != before.Index {
		t.Fatalf("iteration modified the original Result: %+v -> %+v", before, r)
	}
}

func TestResultIterMatchesForEach(t *testing.T) {
	r := Parse(`{"b":1,"a":[2,3],"c":"d"}`)
	var fk, fv []string
	r.ForEach(func(k, v Result) bool {
		fk = append(fk, k.String())
		fv = append(fv, v.String())
		return true
	})
	var ik, iv []string
	for k, v := range r.All() {
		ik = append(ik, k.String())
		iv = append(iv, v.String())
	}
	if len(fk) != len(ik) || len(fv) != len(iv) {
		t.Fatalf("length mismatch: ForEach %d/%d, All %d/%d",
			len(fk), len(fv), len(ik), len(iv))
	}
	for i := range fk {
		if fk[i] != ik[i] || fv[i] != iv[i] {
			t.Fatalf("mismatch at %d: ForEach (%s,%s), All (%s,%s)",
				i, fk[i], fv[i], ik[i], iv[i])
		}
	}
}
