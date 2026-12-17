package gjson

import (
    "reflect"
    "testing"
)

func TestBenchmarkIteratorAll(t *testing.T) {
    obj := Parse(`{"z":7,"x":3,"m":9}`)
    var got []string
    for key, value := range obj.All() { got = append(got, key.String()+"="+value.String()) }
    if !reflect.DeepEqual(got, []string{"z=7", "x=3", "m=9"}) {t.Fatalf("pairs %v", got)}
    var indexes []int64
    for key, _ := range Parse(`["a","b","c"]`).All() {
        if key.Type != Number {t.Fatalf("index type: %v", key.Type)}
        indexes = append(indexes, key.Int())
    }
    if !reflect.DeepEqual(indexes, []int64{0,1,2}) {t.Fatalf("indexes %v", indexes)}
}

func TestBenchmarkIteratorKeys(t *testing.T) {
    var keys []string
    for key := range Parse(`{"b":0,"a":1,"c":2}`).Keys() { keys = append(keys, key.String()) }
    if !reflect.DeepEqual(keys, []string{"b","a","c"}) {t.Fatal(keys)}
    keys = nil
    for key := range Parse(`["u","v"]`).Keys() { keys = append(keys, key.String()) }
    if !reflect.DeepEqual(keys, []string{"0","1"}) {t.Fatal(keys)}
}

func TestBenchmarkIteratorValues(t *testing.T) {
    for _, raw := range []string{`{"a":0,"b":9,"c":9}`, `[0,9,9]`} {
        var got []int64
        for value := range Parse(raw).Values() {got = append(got, value.Int())}
        if !reflect.DeepEqual(got, []int64{0,9,9}) {t.Fatal(got)}
    }
}

func TestBenchmarkIteratorEarlyStopAndEdges(t *testing.T) {
    tr := Parse(`[3,4,5]`)
    for name, run := range map[string]func(func() bool){
        "all":func(next func() bool){tr.All()(func(Result,Result) bool {return next()})},
        "keys":func(next func() bool){tr.Keys()(func(Result) bool {return next()})},
        "values":func(next func() bool){tr.Values()(func(Result) bool {return next()})},
    } {
        n:=0; run(func() bool { n++; return false }); if n!=1 {t.Errorf("%s called %d times",name,n)}
    }
    for _, x := range []Result{Parse(`{}`),Parse(`[]`),Get(`{}`, "missing")} {
        for range x.All() {t.Error("unexpected pair")}
        for range x.Keys() {t.Error("unexpected key")}
        for range x.Values() {t.Error("unexpected value")}
    }
    scalar := Parse(`19`); n:=0
    for key,value := range scalar.All() {n++; if key.Exists() || value.Int()!=19 {t.Fatal(key,value)}}
    if n!=1 {t.Fatal(n)}
}
