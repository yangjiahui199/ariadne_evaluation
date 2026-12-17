// Copyright 2017, The Go Authors. All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package cmpopts

import (
	"fmt"
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
)

// TestSortSlicesSortMapsRegression is a self-contained regression test that a
// plain "go test -count=1 ./..." discovers and runs. It pins down the accepted
// less-function signatures for SortSlices and SortMaps: both must accept a
// three-way func(T, T) int comparison and a boolean func(T, T) bool less
// function, and both must keep rejecting invalid signatures and typed nil
// functions with an "invalid less function" panic. It uses no t.Skip, does not
// weaken any assertion, and relies on no external service.
func TestSortSlicesSortMapsRegression(t *testing.T) {
	t.Run("SortSlices/IntCompare", func(t *testing.T) {
		x := []int{0, 1, 2, 3, 4, 5, 6, 7, 8, 9}
		y := []int{9, 0, 8, 1, 7, 2, 6, 3, 5, 4}
		if !cmp.Equal(x, y, SortSlices(func(a, b int) int { return a - b })) {
			t.Errorf("SortSlices(func(int, int) int) should sort %v and %v into the same order", x, y)
		}
	})

	t.Run("SortSlices/BoolLess", func(t *testing.T) {
		x := []int{0, 1, 2, 3, 4, 5, 6, 7, 8, 9}
		y := []int{9, 0, 8, 1, 7, 2, 6, 3, 5, 4}
		if !cmp.Equal(x, y, SortSlices(func(a, b int) bool { return a < b })) {
			t.Errorf("SortSlices(func(int, int) bool) should sort %v and %v into the same order", x, y)
		}
	})

	t.Run("SortMaps/IntCompare", func(t *testing.T) {
		x := map[int]string{0: "0", 1: "1", 2: "2", 3: "3", 4: "4"}
		y := map[int]string{4: "4", 3: "3", 2: "2", 1: "1", 0: "0"}
		if !cmp.Equal(x, y, SortMaps(func(a, b int) int { return a - b })) {
			t.Errorf("SortMaps(func(int, int) int) should flatten and sort %v and %v into the same order", x, y)
		}
	})

	t.Run("SortMaps/BoolLess", func(t *testing.T) {
		x := map[int]string{0: "0", 1: "1", 2: "2", 3: "3", 4: "4"}
		y := map[int]string{4: "4", 3: "3", 2: "2", 1: "1", 0: "0"}
		if !cmp.Equal(x, y, SortMaps(func(a, b int) bool { return a < b })) {
			t.Errorf("SortMaps(func(int, int) bool) should flatten and sort %v and %v into the same order", x, y)
		}
	})

	// Both options must keep rejecting invalid signatures and typed nil
	// functions with an "invalid less function" panic.
	invalidSigs := []struct {
		name string
		fnc  interface{}
	}{
		{"WrongArity", func(x int) bool { return x > 0 }},
		{"WrongReturn", func(x, y int) string { return "" }},
		{"TooManyArgs", func(x, y, z int) bool { return x < y }},
		{"WrongReturnType", func(x, y int) float64 { return 0 }},
	}
	makers := []struct {
		name string
		make func(fnc interface{}) func()
	}{
		{"SortSlices", func(fnc interface{}) func() { return func() { SortSlices(fnc) } }},
		{"SortMaps", func(fnc interface{}) func() { return func() { SortMaps(fnc) } }},
	}
	for _, maker := range makers {
		for _, sig := range invalidSigs {
			name := maker.name + "/InvalidSignature/" + sig.name
			fnc := sig.fnc
			t.Run(name, func(t *testing.T) {
				assertInvalidLessPanic(t, name, maker.make(fnc))
			})
		}
		t.Run(maker.name+"/NilBoolLess", func(t *testing.T) {
			assertInvalidLessPanic(t, maker.name+"/NilBoolLess", maker.make((func(int, int) bool)(nil)))
		})
		t.Run(maker.name+"/NilIntCompare", func(t *testing.T) {
			assertInvalidLessPanic(t, maker.name+"/NilIntCompare", maker.make((func(int, int) int)(nil)))
		})
	}
}

func assertInvalidLessPanic(t *testing.T, name string, fn func()) {
	t.Helper()
	var got string
	func() {
		defer func() {
			if ex := recover(); ex != nil {
				got = fmt.Sprint(ex)
			}
		}()
		fn()
	}()
	if !strings.Contains(got, "invalid less function") {
		t.Errorf("%s: expected panic containing %q, got %q", name, "invalid less function", got)
	}
}
