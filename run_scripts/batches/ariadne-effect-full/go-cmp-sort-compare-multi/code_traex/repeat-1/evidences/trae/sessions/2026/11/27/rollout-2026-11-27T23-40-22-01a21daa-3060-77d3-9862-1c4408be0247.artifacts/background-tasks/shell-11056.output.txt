// Copyright 2023, The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"reflect"
	"testing"

	"github.com/google/go-cmp/cmp"
)

type sortPair struct {
	Key int
	Val string
}

// compareByKey is a three-way comparison function that orders sortPair values
// by their Key field only, treating equal keys as equal regardless of Val.
func compareByKey(x, y sortPair) int {
	switch {
	case x.Key < y.Key:
		return -1
	case x.Key > y.Key:
		return 1
	default:
		return 0
	}
}

func TestSortSlicesCompare(t *testing.T) {
	x := []sortPair{{2, "a"}, {1, "b"}, {2, "c"}}
	y := []sortPair{{1, "b"}, {2, "a"}, {2, "c"}}
	wantX := []sortPair{{2, "a"}, {1, "b"}, {2, "c"}}
	wantY := []sortPair{{1, "b"}, {2, "a"}, {2, "c"}}

	// Elements with equal keys must retain their original relative order so
	// that x and y sort to the same sequence.
	if !cmp.Equal(x, y, SortSlices(compareByKey)) {
		t.Errorf("SortSlices with func(T, T) int did not sort stably: %v vs %v", x, y)
	}

	// Sorting must operate on a copy and never modify the original inputs.
	if !reflect.DeepEqual(x, wantX) || !reflect.DeepEqual(y, wantY) {
		t.Errorf("SortSlices modified its input in place: got x=%v, y=%v", x, y)
	}
}

// compareIntByAbs is a three-way comparison that orders int keys by their
// absolute value in descending order, matching comparerIntByAbs below.
func compareIntByAbs(x, y int) int {
	fx, fy := foldAbs(x), foldAbs(y)
	switch {
	case fx > fy:
		return -1
	case fx < fy:
		return 1
	default:
		return 0
	}
}

// foldAbs maps ints so that keys in (-10, 0] compare equal to their positive
// counterpart multiplied by 100.
func foldAbs(v int) int {
	if -10 < v && v <= 0 {
		return v * -100
	}
	return v
}

func TestSortMapsCompare(t *testing.T) {
	x := map[int]string{-3: "", -2: "", -1: "", 0: "", 1: "", 2: "", 3: ""}
	y := map[int]string{300: "", 200: "", 100: "", 0: "", 1: "", 2: "", 3: ""}
	wantX := map[int]string{-3: "", -2: "", -1: "", 0: "", 1: "", 2: "", 3: ""}
	wantY := map[int]string{300: "", 200: "", 100: "", 0: "", 1: "", 2: "", 3: ""}

	// SortMaps accepts func(T, T) int and sorts by key K; the flattening
	// contract (map[K]V -> []struct{K, V}) is preserved so that cmp.Comparer
	// still applies to the keys.
	if !cmp.Equal(x, y, SortMaps(compareIntByAbs), cmp.Comparer(func(a, b int) bool {
		return foldAbs(a) == foldAbs(b)
	})) {
		t.Errorf("SortMaps with func(T, T) int + Comparer did not equate maps: %v vs %v", x, y)
	}

	// Sorting must operate on the flattened copy and never modify the inputs.
	if !reflect.DeepEqual(x, wantX) || !reflect.DeepEqual(y, wantY) {
		t.Errorf("SortMaps modified its input in place: got x=%v, y=%v", x, y)
	}
}
