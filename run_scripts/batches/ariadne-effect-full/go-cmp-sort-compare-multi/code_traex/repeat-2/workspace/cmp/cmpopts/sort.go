// Copyright 2017, The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"fmt"
	"reflect"
	"sort"

	"github.com/google/go-cmp/cmp"
	"github.com/google/go-cmp/cmp/internal/function"
)

// SortSlices returns a [cmp.Transformer] option that sorts all []V.
// The less function must be of the form "func(T, T) int" or "func(T, T) bool"
// and is used to sort any slice with element type V that is assignable to T.
//
// A "func(T, T) int" less function is a three-way comparison: it returns a
// negative value if the first argument sorts before the second, zero if the
// two arguments are equal, and a positive value if the first argument sorts
// after the second. Any negative value, not only -1, sorts the first argument
// before the second. A "func(T, T) bool" less function reports whether the
// first argument sorts before the second; this form is kept for compatibility
// with existing callers.
//
// For a "func(T, T) int" less function, the comparison must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Total: less(x, x) == 0 and less(x, y) == -less(y, x)
//   - Transitive: if less(x, y) < 0 and less(y, z) < 0, then less(x, z) < 0
//
// For a "func(T, T) bool" less function, the comparison must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Irreflexive: !less(x, x)
//   - Transitive: if less(x, y) and less(y, z), then less(x, z)
//
// Elements for which the less function reports equality have their relative
// order maintained.
//
// For example:
//
//	// Three-way comparison.
//	SortSlices(func(x, y int) int { return x - y })
//
//	// Boolean less function, kept for compatibility.
//	SortSlices(func(x, y int) bool { return x < y })
//
// SortSlices can be used in conjunction with [EquateEmpty].
func SortSlices(lessFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(lessFunc)
	if !(function.IsType(vf.Type(), function.Less) || function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
		panic(fmt.Sprintf("invalid less function: %T", lessFunc))
	}
	ss := sliceSorter{in: vf.Type().In(0), fnc: vf, cmp3: function.IsType(vf.Type(), function.Compare)}
	return cmp.FilterValues(ss.filter, cmp.Transformer("cmpopts.SortSlices", ss.sort))
}

type sliceSorter struct {
	in   reflect.Type  // T
	fnc  reflect.Value // func(T, T) int or func(T, T) bool
	cmp3 bool          // whether fnc is a three-way comparison returning int
}

func (ss sliceSorter) filter(x, y interface{}) bool {
	vx, vy := reflect.ValueOf(x), reflect.ValueOf(y)
	if !(x != nil && y != nil && vx.Type() == vy.Type()) ||
		!(vx.Kind() == reflect.Slice && vx.Type().Elem().AssignableTo(ss.in)) ||
		(vx.Len() <= 1 && vy.Len() <= 1) {
		return false
	}
	// Check whether the slices are already sorted to avoid an infinite
	// recursion cycle applying the same transform to itself.
	ok1 := sort.SliceIsSorted(x, func(i, j int) bool { return ss.less(vx, i, j) })
	ok2 := sort.SliceIsSorted(y, func(i, j int) bool { return ss.less(vy, i, j) })
	return !ok1 || !ok2
}
func (ss sliceSorter) sort(x interface{}) interface{} {
	src := reflect.ValueOf(x)
	dst := reflect.MakeSlice(src.Type(), src.Len(), src.Len())
	for i := 0; i < src.Len(); i++ {
		dst.Index(i).Set(src.Index(i))
	}
	sort.SliceStable(dst.Interface(), func(i, j int) bool { return ss.less(dst, i, j) })
	ss.checkSort(dst)
	return dst.Interface()
}
func (ss sliceSorter) checkSort(v reflect.Value) {
	start := -1 // Start of a sequence of equal elements.
	for i := 1; i < v.Len(); i++ {
		if ss.less(v, i-1, i) {
			// Check that first and last elements in v[start:i] are equal.
			if start >= 0 && !ss.equal(v, start, i-1) {
				panic(fmt.Sprintf("incomparable values detected: want equal elements: %v", v.Slice(start, i)))
			}
			start = -1
		} else if start == -1 {
			start = i
		}
	}
}
func (ss sliceSorter) less(v reflect.Value, i, j int) bool {
	out := ss.call(v, i, j)
	if ss.cmp3 {
		return out.Int() < 0
	}
	return out.Bool()
}
func (ss sliceSorter) equal(v reflect.Value, i, j int) bool {
	if ss.cmp3 {
		return ss.call(v, i, j).Int() == 0 && ss.call(v, j, i).Int() == 0
	}
	return !ss.less(v, i, j) && !ss.less(v, j, i)
}
func (ss sliceSorter) call(v reflect.Value, i, j int) reflect.Value {
	vx, vy := v.Index(i), v.Index(j)
	return ss.fnc.Call([]reflect.Value{vx, vy})[0]
}

// SortMaps returns a [cmp.Transformer] option that flattens map[K]V types to be a
// sorted []struct{K, V}. The less function must be of the form
// "func(T, T) int" or "func(T, T) bool" and is used to sort any map with key
// K that is assignable to T.
//
// Flattening the map into a slice has the property that [cmp.Equal] is able to
// use [cmp.Comparer] options on K or the K.Equal method if it exists.
//
// A "func(T, T) int" less function is a three-way comparison: it returns a
// negative value if the first key sorts before the second, zero if the two
// keys are equal, and a positive value if the first key sorts after the
// second. Any negative value, not only -1, sorts the first key before the
// second. A "func(T, T) bool" less function reports whether the first key
// sorts before the second; this form is kept for compatibility with existing
// callers.
//
// The keys must form a strict total order. If two distinct keys compare equal
// or if the sorted keys are not strictly increasing, SortMaps panics.
//
// For a "func(T, T) int" less function, the comparison must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Total: less(x, x) == 0 and less(x, y) == -less(y, x)
//   - Transitive: if less(x, y) < 0 and less(y, z) < 0, then less(x, z) < 0
//
// For a "func(T, T) bool" less function, the comparison must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Irreflexive: !less(x, x)
//   - Transitive: if less(x, y) and less(y, z), then less(x, z)
//   - Total: if x != y, then either less(x, y) or less(y, x)
//
// For example:
//
//	// Three-way comparison.
//	SortMaps(func(x, y string) int { return strings.Compare(x, y) })
//
//	// Boolean less function, kept for compatibility.
//	SortMaps(func(x, y string) bool { return x < y })
//
// SortMaps can be used in conjunction with [EquateEmpty].
func SortMaps(lessFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(lessFunc)
	if !(function.IsType(vf.Type(), function.Less) || function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
		panic(fmt.Sprintf("invalid less function: %T", lessFunc))
	}
	ms := mapSorter{in: vf.Type().In(0), fnc: vf, cmp3: function.IsType(vf.Type(), function.Compare)}
	return cmp.FilterValues(ms.filter, cmp.Transformer("cmpopts.SortMaps", ms.sort))
}

type mapSorter struct {
	in   reflect.Type  // T
	fnc  reflect.Value // func(T, T) int or func(T, T) bool
	cmp3 bool          // whether fnc is a three-way comparison returning int
}

func (ms mapSorter) filter(x, y interface{}) bool {
	vx, vy := reflect.ValueOf(x), reflect.ValueOf(y)
	return (x != nil && y != nil && vx.Type() == vy.Type()) &&
		(vx.Kind() == reflect.Map && vx.Type().Key().AssignableTo(ms.in)) &&
		(vx.Len() != 0 || vy.Len() != 0)
}
func (ms mapSorter) sort(x interface{}) interface{} {
	src := reflect.ValueOf(x)
	outType := reflect.StructOf([]reflect.StructField{
		{Name: "K", Type: src.Type().Key()},
		{Name: "V", Type: src.Type().Elem()},
	})
	dst := reflect.MakeSlice(reflect.SliceOf(outType), src.Len(), src.Len())
	for i, k := range src.MapKeys() {
		v := reflect.New(outType).Elem()
		v.Field(0).Set(k)
		v.Field(1).Set(src.MapIndex(k))
		dst.Index(i).Set(v)
	}
	sort.Slice(dst.Interface(), func(i, j int) bool { return ms.less(dst, i, j) })
	ms.checkSort(dst)
	return dst.Interface()
}
func (ms mapSorter) checkSort(v reflect.Value) {
	for i := 1; i < v.Len(); i++ {
		if !ms.less(v, i-1, i) {
			panic(fmt.Sprintf("partial order detected: want %v < %v", v.Index(i-1), v.Index(i)))
		}
	}
}
func (ms mapSorter) less(v reflect.Value, i, j int) bool {
	vx, vy := v.Index(i).Field(0), v.Index(j).Field(0)
	out := ms.fnc.Call([]reflect.Value{vx, vy})[0]
	if ms.cmp3 {
		return out.Int() < 0
	}
	return out.Bool()
}
