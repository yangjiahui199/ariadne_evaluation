// Copyright 2024 The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"fmt"
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
)

// TestSortSlicesThreeWayCompare verifies that SortSlices accepts a
// func(T, T) int three-way comparison. Any negative return value means
// less-than (not necessarily -1), and a zero return value preserves the
// relative order of equal elements.
func TestSortSlicesThreeWayCompare(t *testing.T) {
	t.Run("ArbitraryNegativeLessThan", func(t *testing.T) {
		// Return -7 for less-than to confirm any negative value sorts correctly,
		// not just -1.
		opt := SortSlices(func(a, b int) int {
			switch {
			case a < b:
				return -7
			case a > b:
				return 7
			default:
				return 0
			}
		})
		x := []int{0, 1, 2, 3, 4, 5, 6, 7, 8, 9}
		y := []int{1, 0, 5, 2, 8, 9, 4, 3, 6, 7}
		if !cmp.Equal(x, y, opt) {
			t.Errorf("Equal = false, want true; negative return value must sort as less-than")
		}
	})
	t.Run("ZeroStable", func(t *testing.T) {
		// Elements that compare equal (same first byte) must retain their
		// original relative order.
		opt := SortSlices(func(a, b string) int { return int(a[0]) - int(b[0]) })
		x := []string{"b1", "a1", "b2", "a2", "c1", "a3", "b3"}
		y := []string{"a1", "a2", "a3", "b1", "b2", "b3", "c1"}
		if !cmp.Equal(x, y, opt) {
			t.Errorf("Equal = false, want true; zero return value must preserve relative order")
		}
	})
}

// TestSortMapsThreeWayCompare verifies that SortMaps accepts a
// func(T, T) int three-way comparison that sorts by map key.
func TestSortMapsThreeWayCompare(t *testing.T) {
	t.Run("NegativeLessThan", func(t *testing.T) {
		opt := SortMaps(func(a, b int) int { return a - b })
		x := map[int]string{0: "a", 1: "b", 2: "c", 3: "d"}
		y := map[int]string{3: "d", 1: "b", 2: "c", 0: "a"}
		if !cmp.Equal(x, y, opt) {
			t.Errorf("Equal = false, want true; negative return value must sort keys as less-than")
		}
	})
	t.Run("ComparerOnKeys", func(t *testing.T) {
		// Flattened keys must remain comparable by a subsequent cmp.Comparer.
		norm := func(v int) int {
			if -10 < v && v <= 0 {
				v *= -100
			}
			return v
		}
		x := map[int]string{-3: "", -2: "", -1: "", 0: "", 1: "", 2: "", 3: ""}
		y := map[int]string{300: "", 200: "", 100: "", 0: "", 1: "", 2: "", 3: ""}
		opts := []cmp.Option{
			SortMaps(func(a, b int) int { return norm(a) - norm(b) }),
			cmp.Comparer(func(a, b int) bool { return norm(a) == norm(b) }),
		}
		if !cmp.Equal(x, y, opts...) {
			t.Errorf("Equal = false, want true; Comparer must still compare flattened keys")
		}
	})
}

// TestSortSlicesBoolLessBackwardCompat verifies the existing func(T, T) bool
// less function is still accepted by SortSlices.
func TestSortSlicesBoolLessBackwardCompat(t *testing.T) {
	opt := SortSlices(func(a, b int) bool { return a < b })
	x := []int{0, 1, 2, 3, 4, 5, 6, 7, 8, 9}
	y := []int{1, 0, 5, 2, 8, 9, 4, 3, 6, 7}
	if !cmp.Equal(x, y, opt) {
		t.Errorf("Equal = false, want true; bool less must remain backward compatible")
	}
}

// TestSortMapsBoolLessBackwardCompat verifies the existing func(T, T) bool
// less function is still accepted by SortMaps.
func TestSortMapsBoolLessBackwardCompat(t *testing.T) {
	opt := SortMaps(func(a, b int) bool { return a < b })
	x := map[int]string{0: "a", 1: "b", 2: "c", 3: "d"}
	y := map[int]string{3: "d", 1: "b", 2: "c", 0: "a"}
	if !cmp.Equal(x, y, opt) {
		t.Errorf("Equal = false, want true; bool less must remain backward compatible")
	}
}

// TestSortOptionsRejectInvalidFunc verifies that invalid signatures and typed
// nil less/compare functions are rejected with an "invalid less function"
// panic for both SortSlices and SortMaps.
func TestSortOptionsRejectInvalidFunc(t *testing.T) {
	tests := []struct {
		name string
		fnc  func()
	}{
		{"SortSlices wrong return type", func() { SortSlices(func(a, b int) string { return "" }) }},
		{"SortSlices mismatched bool params", func() { SortSlices(func(a int, b string) bool { return false }) }},
		{"SortSlices mismatched int params", func() { SortSlices(func(a int, b string) int { return 0 }) }},
		{"SortSlices typed nil bool", func() { SortSlices((func(_, _ int) bool)(nil)) }},
		{"SortSlices typed nil int", func() { SortSlices((func(_, _ int) int)(nil)) }},
		{"SortSlices non-func", func() { SortSlices("not a func") }},
		{"SortMaps wrong return type", func() { SortMaps(func(a, b int) string { return "" }) }},
		{"SortMaps mismatched bool params", func() { SortMaps(func(a int, b string) bool { return false }) }},
		{"SortMaps mismatched int params", func() { SortMaps(func(a int, b string) int { return 0 }) }},
		{"SortMaps typed nil bool", func() { SortMaps((func(_, _ int) bool)(nil)) }},
		{"SortMaps typed nil int", func() { SortMaps((func(_, _ int) int)(nil)) }},
		{"SortMaps non-func", func() { SortMaps("not a func") }},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			defer func() {
				r := recover()
				if r == nil {
					t.Fatalf("expected panic, got none")
				}
				if s := fmt.Sprint(r); !strings.Contains(s, "invalid less function") {
					t.Fatalf("panic = %q, want it to contain %q", s, "invalid less function")
				}
			}()
			tt.fnc()
		})
	}
}
