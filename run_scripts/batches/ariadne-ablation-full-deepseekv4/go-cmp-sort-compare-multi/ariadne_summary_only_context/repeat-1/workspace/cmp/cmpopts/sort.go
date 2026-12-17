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
// The lessOrCompareFunc must be one of the two following forms:
//   - a less function of the form "func(T, T) bool" which reports whether
//     the first argument is less than the second, or
//   - a compare function of the form "func(T, T) int" which returns a
//     negative value if the first argument is less than the second, zero if
//     the two arguments are equivalent, and a positive value if the first
//     argument is greater than the second.
//
// A negative compare result (or a true less result) orders the first argument
// before the second, so slices are sorted in ascending order.
//
// The function is used to sort any slice with element type V that is
// assignable to T.
//
// The transform is not applied when both slices being compared have at most
// one element, since they are already trivially sorted, nor when both are
// already sorted according to lessOrCompareFunc (which avoids an infinite
// recursion cycle).
//
// The sort is stable: elements that compare as equivalent retain their original
// relative order. The input slices are not modified; each slice is copied and
// the sorted copy is returned.
//
// The less function must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Irreflexive: !less(x, x)
//   - Transitive: if !less(x, y) and !less(y, z), then !less(x, z)
//
// The less function does not have to be "total". That is, if !less(x, y) and
// !less(y, x) for two elements x and y, their relative order is maintained.
//
// The compare function must be:
//   - Deterministic: compare(x, y) == compare(x, y)
//   - Anti-symmetric: compare(x, y) == -compare(y, x)
//   - Transitive: if compare(x, y) < 0 and compare(y, z) < 0, then compare(x, z) < 0
//
// SortSlices panics with the message "invalid less or compare function" if
// lessOrCompareFunc is not a function of one of the two allowed forms or is a
// nil function (including a typed nil).
//
// SortSlices accepts both the legacy less form and the compare form. For
// example, to sort a []int in ascending order:
//
//	cmpopts.SortSlices(func(x, y int) bool { return x < y }) // legacy less form
//	cmpopts.SortSlices(func(x, y int) int { return x - y })  // compare form
//
// SortSlices can be used in conjunction with [EquateEmpty].
func SortSlices(lessOrCompareFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(lessOrCompareFunc)
	if (!function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
		panic(fmt.Sprintf("invalid less or compare function: %T", lessOrCompareFunc))
	}
	ss := sliceSorter{vf.Type().In(0), vf}
	return cmp.FilterValues(ss.filter, cmp.Transformer("cmpopts.SortSlices", ss.sort))
}

type sliceSorter struct {
	in  reflect.Type  // T
	fnc reflect.Value // func(T, T) bool or func(T, T) int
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
			if start >= 0 && (ss.less(v, start, i-1) || ss.less(v, i-1, start)) {
				panic(fmt.Sprintf("incomparable values detected: want equal elements: %v", v.Slice(start, i)))
			}
			start = -1
		} else if start == -1 {
			start = i
		}
	}
}
func (ss sliceSorter) less(v reflect.Value, i, j int) bool {
	vx, vy := v.Index(i), v.Index(j)
	out := ss.fnc.Call([]reflect.Value{vx, vy})[0]
	if out.Kind() == reflect.Bool {
		return out.Bool()
	}
	return out.Int() < 0
}

// SortMaps returns a [cmp.Transformer] option that flattens map[K]V types to be a
// sorted []struct{K, V}. The lessOrCompareFunc must be one of the two following
// forms:
//   - a less function of the form "func(T, T) bool" which reports whether
//     the first argument is less than the second, or
//   - a compare function of the form "func(T, T) int" which returns a
//     negative value if the first argument is less than the second, zero if
//     the two arguments are equivalent, and a positive value if the first
//     argument is greater than the second.
//
// A negative compare result (or a true less result) orders the first key
// before the second, so maps are sorted by key K in ascending order.
//
// The function is used to sort any map with key K that is assignable to T.
// A pair of empty maps does not need sorting and is left unchanged.
//
// Flattening the map into a slice has the property that [cmp.Equal] is able to
// use [cmp.Comparer] options on K or the K.Equal method if it exists.
//
// The less function must be:
//   - Deterministic: less(x, y) == less(x, y)
//   - Irreflexive: !less(x, x)
//   - Transitive: if !less(x, y) and !less(y, z), then !less(x, z)
//   - Total: if x != y, then either less(x, y) or less(y, x)
//
// The compare function must be:
//   - Deterministic: compare(x, y) == compare(x, y)
//   - Anti-symmetric: compare(x, y) == -compare(y, x)
//   - Transitive: if compare(x, y) < 0 and compare(y, z) < 0, then compare(x, z) < 0
//   - Total: if x != y, then compare(x, y) != 0
//
// A total order is required: if two distinct keys do not compare as one less
// than the other, SortMaps panics with the message "partial order detected".
//
// The sort is not stable because a map has no defined iteration order. The
// input maps are not modified; each map is flattened into a sorted slice.
//
// SortMaps accepts both the legacy less form and the compare form. For
// example, to sort a map[int]V by its key in ascending order:
//
//	cmpopts.SortMaps(func(x, y int) bool { return x < y }) // legacy less form
//	cmpopts.SortMaps(func(x, y int) int { return x - y })  // compare form
//
// SortMaps can be used in conjunction with [EquateEmpty].
func SortMaps(lessOrCompareFunc interface{}) cmp.Option {
	vf := reflect.ValueOf(lessOrCompareFunc)
	if (!function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
		panic(fmt.Sprintf("invalid less or compare function: %T", lessOrCompareFunc))
	}
	ms := mapSorter{vf.Type().In(0), vf}
	return cmp.FilterValues(ms.filter, cmp.Transformer("cmpopts.SortMaps", ms.sort))
}

type mapSorter struct {
	in  reflect.Type  // T
	fnc reflect.Value // func(T, T) bool or func(T, T) int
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
	if out.Kind() == reflect.Bool {
		return out.Bool()
	}
	return out.Int() < 0
}
