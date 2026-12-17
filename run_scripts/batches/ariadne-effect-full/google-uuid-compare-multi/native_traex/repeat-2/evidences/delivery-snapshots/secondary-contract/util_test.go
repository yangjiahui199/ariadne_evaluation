// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

func TestCompare(t *testing.T) {
	tests := []struct {
		name string
		a, b string
		want int
	}{
		{
			name: "equal",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "00000000-0000-0000-0000-000000000000",
			want: 0,
		},
		{
			name: "first differing byte decides order",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "01000000-0000-0000-0000-000000000000",
			want: -1,
		},
		{
			name: "first differing byte decides order reverse",
			a:    "02000000-0000-0000-0000-000000000000",
			b:    "01000000-0000-0000-0000-000000000000",
			want: 1,
		},
		{
			name: "last byte participates in comparison",
			a:    "00000000-0000-0000-0000-000000000000",
			b:    "00000000-0000-0000-0000-000000000001",
			want: -1,
		},
		{
			name: "last byte participates in comparison reverse",
			a:    "00000000-0000-0000-0000-000000000010",
			b:    "00000000-0000-0000-0000-00000000000f",
			want: 1,
		},
		{
			// 0x80 (128) must sort after 0x7f (127), so bytes are
			// compared as unsigned values, not signed int8.
			name: "bytes compare as unsigned high bit",
			a:    "00000000-0000-0000-0000-000000000080",
			b:    "00000000-0000-0000-0000-00000000007f",
			want: 1,
		},
		{
			name: "bytes compare as unsigned max",
			a:    "00000000-0000-0000-0000-0000000000ff",
			b:    "00000000-0000-0000-0000-000000000000",
			want: 1,
		},
		{
			// The version 4 UUID (0x40 in byte 6) sorts before the
			// version 1 UUID (0x10 in byte 6) because the first byte
			// (0x01 < 0x02) decides the result, not the version nibble.
			name: "ordering is byte order not version order",
			a:    "01000000-0000-4000-8000-000000000000",
			b:    "02000000-0000-1000-8000-000000000000",
			want: -1,
		},
		{
			// Two v1 UUIDs share identical timestamp bytes (0-7) and
			// differ only in the node field (bytes 10-15). The last byte
			// decides the result, so comparison is not time ordering.
			name: "ordering is byte order not time order",
			a:    "00000000-0000-1000-8000-000000000000",
			b:    "00000000-0000-1000-8000-000000000001",
			want: -1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			a, b := MustParse(tt.a), MustParse(tt.b)
			if got := Compare(a, b); got != tt.want {
				t.Errorf("Compare(%s, %s) = %d, want %d", tt.a, tt.b, got, tt.want)
			}
		})
	}
}

func TestCompareLexicographic(t *testing.T) {
	// Listed in ascending lexicographic (byte-wise) order.
	uuids := []UUID{
		MustParse("00000000-0000-0000-0000-000000000000"),
		MustParse("00000000-0000-0000-0000-000000000001"),
		MustParse("00000000-0000-0000-0000-00000000000f"),
		MustParse("00000000-0000-0000-0000-000000000010"),
		MustParse("00000000-0000-0000-0000-000000000100"),
		MustParse("00000000-0000-0000-0000-000000010000"),
		MustParse("00000000-0000-0000-0000-000001000000"),
		MustParse("00000000-0000-0000-0000-000100000000"),
		MustParse("00000000-0000-0000-0000-010000000000"),
		MustParse("00000000-0000-0000-0001-000000000000"),
		MustParse("00000000-0000-0000-0100-000000000000"),
		MustParse("00000000-0000-0001-0000-000000000000"),
		MustParse("00000000-0000-0100-0000-000000000000"),
		MustParse("00000000-0001-0000-0000-000000000000"),
		MustParse("00000000-0100-0000-0000-000000000000"),
		MustParse("00000001-0000-0000-0000-000000000000"),
		MustParse("10000000-0000-0000-0000-000000000000"),
	}

	for i, a := range uuids {
		for j, b := range uuids {
			got := Compare(a, b)
			want := 0
			if i < j {
				want = -1
			} else if i > j {
				want = 1
			}
			if got != want {
				t.Errorf("Compare(%s, %s) = %d, want %d", a, b, got, want)
			}
		}
	}
}
