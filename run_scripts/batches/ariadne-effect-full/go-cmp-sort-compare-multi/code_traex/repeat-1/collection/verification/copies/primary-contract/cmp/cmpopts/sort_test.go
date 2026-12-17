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
