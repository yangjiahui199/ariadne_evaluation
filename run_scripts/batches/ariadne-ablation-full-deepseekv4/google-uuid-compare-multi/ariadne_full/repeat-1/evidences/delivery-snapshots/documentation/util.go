// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import (
	"io"
)

// Compare returns an integer comparing two UUIDs lexicographically.
//
// The comparison is performed on the raw 16-byte representation. Bytes are
// compared one by one, from index 0 through index 15, each treated as an
// unsigned value, and the first differing byte determines the result. The
// final byte (index 15) participates in the comparison like any other byte.
// No interpretation of the version, variant, or timestamp fields is applied,
// and the canonical text form is not used: this is not a time or version
// ordering.
//
// The result is 0 if a == b, -1 if a < b, and +1 if a > b.
//
// Because bytes are compared as unsigned values, 0x80 is greater than 0x7f.
// For example, if the first 15 bytes are equal and a[15] is 0x80 while b[15]
// is 0x7f, Compare reports a > b. If the first difference occurs at any
// earlier index (including the first byte), that byte alone decides the
// order and the remaining bytes are ignored.
//
// Compare is a pure function: it never modifies its arguments and does not
// change their String representation. It compares the UUID value itself, so
// Compare(a, b) == 0 if and only if a == b, matching the built-in equality
// operator for [16]byte values. The ordering is a total order over UUID
// values, so Compare can be used directly as a sort comparator; UUIDs remain
// usable as map keys and directly comparable with == as before.
//
//	// Sort a slice of UUIDs by their raw 16-byte value in ascending order.
//	sort.Slice(ids, func(i, j int) bool {
//		return Compare(ids[i], ids[j]) < 0
//	})
func Compare(a, b UUID) int {
	for i := 0; i < len(a); i++ {
		if a[i] < b[i] {
			return -1
		}
		if a[i] > b[i] {
			return 1
		}
	}
	return 0
}

// randomBits completely fills slice b with random data.
func randomBits(b []byte) {
	if _, err := io.ReadFull(rander, b); err != nil {
		panic(err.Error()) // rand should never fail
	}
}

// xvalues returns the value of a byte as a hexadecimal digit or 255.
var xvalues = [256]byte{
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 255, 255, 255, 255, 255, 255,
	255, 10, 11, 12, 13, 14, 15, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 10, 11, 12, 13, 14, 15, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
	255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255,
}

// xtob converts hex characters x1 and x2 into a byte.
func xtob(x1, x2 byte) (byte, bool) {
	b1 := xvalues[x1]
	b2 := xvalues[x2]
	return (b1 << 4) | b2, b1 != 255 && b2 != 255
}
