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
// The compare function must be of the form "func(T, T) int" and is used to
// sort any slice with element type V that is assignable to T.
//
// The compare function must return:
//   - a negative value if the first argument is less than the second,
//   - zero if the two arguments are equivalent, and
//   - a positive value if the first argument is greater than the second.
//
// The sort is stable: elements that compare as equivalent retain their original
// relative order. The input slices are not modified; each slice is copied and
// the sorted copy is returned.
//
// The compare function must be:
//   - Deterministic: compare(x, y) == compare(x, y)
//   - Anti-symmetric: compare(x, y) == -compare(y, x)
//   - Transitive: if compare(x, y) < 0 and compare(y, z) < 0, then compare(x, z) < 0
//
// SortSlices can be used in conjunction with [EquateEmpty].
func SortSlices(compareFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(compareFunc)
	if !function.IsType(vf.Type(), function.Compare) || vf.IsNil() {
		panic(fmt.Sprintf("invalid compare function: %T", compareFunc))
	}
	ss := sliceSorter{vf.Type().In(0), vf}
	return cmp.FilterValues(ss.filter, cmp.Transformer("cmpopts.SortSlices", ss.sort))
}

type sliceSorter struct {
	in  reflect.Type  // T
	fnc reflect.Value // func(T, T) int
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
	ok1 := sort.SliceIsSorted(x, func(i, j int) bool { return ss.compare(vx, i, j) < 0 })
	ok2 := sort.SliceIsSorted(y, func(i, j int) bool { return ss.compare(vy, i, j) < 0 })
	return !ok1 || !ok2
}
func (ss sliceSorter) sort(x interface{}) interface{} {
	src := reflect.ValueOf(x)
	dst := reflect.MakeSlice(src.Type(), src.Len(), src.Len())
	for i := 0; i < src.Len(); i++ {
		dst.Index(i).Set(src.Index(i))
	}
	sort.SliceStable(dst.Interface(), func(i, j int) bool { return ss.compare(dst, i, j) < 0 })
	ss.checkSort(dst)
	return dst.Interface()
}
func (ss sliceSorter) checkSort(v reflect.Value) {
	start := -1 // Start of a sequence of equal elements.
	for i := 1; i < v.Len(); i++ {
		if ss.compare(v, i-1, i) < 0 {
			// Check that first and last elements in v[start:i] are equal.
			if start >= 0 && ss.compare(v, start, i-1) != 0 {
				panic(fmt.Sprintf("incomparable values detected: want equal elements: %v", v.Slice(start, i)))
			}
			start = -1
		} else if start == -1 {
			start = i
		}
	}
}
func (ss sliceSorter) compare(v reflect.Value, i, j int) int {
	vx, vy := v.Index(i), v.Index(j)
	return int(ss.fnc.Call([]reflect.Value{vx, vy})[0].Int())
}

// SortMaps returns a [cmp.Transformer] option that flattens map[K]V types to be a
// sorted []struct{K, V}. The compare function must be of the form
// "func(T, T) int" and is used to sort any map with key K that is
// assignable to T.
//
// The compare function must return:
//   - a negative value if the first argument is less than the second,
//   - zero if the two arguments are equivalent, and
//   - a positive value if the first argument is greater than the second.
//
// Flattening the map into a slice has the property that [cmp.Equal] is able to
// use [cmp.Comparer] options on K or the K.Equal method if it exists.
//
// The compare function must be:
//   - Deterministic: compare(x, y) == compare(x, y)
//   - Anti-symmetric: compare(x, y) == -compare(y, x)
//   - Transitive: if compare(x, y) < 0 and compare(y, z) < 0, then compare(x, z) < 0
//
// The sort is not stable because a map has no defined iteration order. The
// input maps are not modified; each map is flattened into a sorted slice.
//
// SortMaps can be used in conjunction with [EquateEmpty].
func SortMaps(compareFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(compareFunc)
	if !function.IsType(vf.Type(), function.Compare) || vf.IsNil() {
		panic(fmt.Sprintf("invalid compare function: %T", compareFunc))
	}
	ms := mapSorter{vf.Type().In(0), vf}
	return cmp.FilterValues(ms.filter, cmp.Transformer("cmpopts.SortMaps", ms.sort))
}

type mapSorter struct {
	in  reflect.Type  // T
	fnc reflect.Value // func(T, T) int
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
	sort.Slice(dst.Interface(), func(i, j int) bool { return ms.compare(dst, i, j) < 0 })
	ms.checkSort(dst)
	return dst.Interface()
}
func (ms mapSorter) checkSort(v reflect.Value) {
	start := -1 // Start of a sequence of equal elements.
	for i := 1; i < v.Len(); i++ {
		if ms.compare(v, i-1, i) < 0 {
			// Check that first and last elements in v[start:i] are equal.
			if start >= 0 && ms.compare(v, start, i-1) != 0 {
				panic(fmt.Sprintf("incomparable values detected: want equal elements: %v", v.Slice(start, i)))
			}
			start = -1
		} else if start == -1 {
			start = i
		}
	}
}
func (ms mapSorter) compare(v reflect.Value, i, j int) int {
	vx, vy := v.Index(i).Field(0), v.Index(j).Field(0)
	return int(ms.fnc.Call([]reflect.Value{vx, vy})[0].Int())
}
