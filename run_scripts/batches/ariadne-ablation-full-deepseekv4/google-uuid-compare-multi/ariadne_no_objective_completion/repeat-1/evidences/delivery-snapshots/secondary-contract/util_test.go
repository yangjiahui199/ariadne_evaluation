// Copyright 2016 Google Inc.  All rights reserved.
// Use of this source code is governed by a BSD-style
// license that can be found in the LICENSE file.

package uuid

import "testing"

// Compare 测试验收标准（acceptance criteria）与实现 TODO
//
// Compare(a, b UUID) int 按 16 字节原始表示逐字节按字典序比较，相等返回 0、
// a < b 返回 -1、a > b 返回 +1。除相等/小于/大于、对称性、纯函数、返回值
// 取值范围（-1/0/+1）之外，还需覆盖以下边界场景：
//
// 验收标准：
//  1. 覆盖完整 16 字节与边界：byte[0]..byte[15] 每个位置都参与比较，
//     首个不同字节决定比较结果，末字节 byte[15] 同样参与比较。
//  2. 字节按无符号（0..255）比较：高位字节 0x80 必须大于 0x7F，不得按
//     有符号 int8（-128..127）解释。
//  3. 非版本位或时间排序：比较只依据 16 字节原始表示的逐字节字典序，不把
//     byte[6] 的版本半字节或时间戳字段当作独立/优先的排序键。
//
// 实现 TODO（已由下列用例落实）：
//   - [x] 遍历 byte[0]..byte[15] 每个位置构造仅该位置不同的两个 UUID，
//         验证 Compare 符号正确（覆盖完整 16 字节、首字节与末字节）。
//   - [x] 0x80 vs 0x7F 验证字节按无符号比较。
//   - [x] 版本半字节方向与首个不同字节相反时，由首个不同字节决定结果。
//   - [x] 前 8 字节（时间戳字段）相同、仅后续字节不同时仍按后续字节排序。

func TestCompare(t *testing.T) {
	allFF := UUID{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff}
	firstByteDiff := UUID{0x01} // differs from Nil only at byte[0]
	lastByteDiff := UUID{       // differs from Nil only at byte[15]
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01,
	}
	// a has a larger byte[1], but a smaller byte[0]; the first
	// differing byte must decide the result.
	firstByteDecidesA := UUID{
		0x00, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}
	firstByteDecidesB := UUID{
		0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	}

	tests := []struct {
		name string
		a, b UUID
		want int
	}{
		{"equal nil", Nil, Nil, 0},
		{"equal all ff", allFF, allFF, 0},
		{"nil less than ff", Nil, allFF, -1},
		{"ff greater than nil", allFF, Nil, 1},
		{"first byte differs", Nil, firstByteDiff, -1},
		{"last byte differs", Nil, lastByteDiff, -1},
		{"first differing byte decides", firstByteDecidesA, firstByteDecidesB, -1},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			a, b := tt.a, tt.b
			if got := Compare(a, b); got != tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", a, b, got, tt.want)
			}
			// Return value must always be one of -1, 0, +1.
			switch Compare(a, b) {
			case -1, 0, 1:
			default:
				t.Errorf("Compare(%v, %v) returned an out-of-range value", a, b)
			}
			// Symmetry: Compare(a, b) == -Compare(b, a).
			if got := Compare(b, a); got != -tt.want {
				t.Errorf("Compare(%v, %v) = %d, want %d", b, a, got, -tt.want)
			}
			// Pure function: arguments must not be modified.
			aCopy, bCopy := a, b
			Compare(a, b)
			if a != aCopy || b != bCopy {
				t.Errorf("Compare modified its arguments: a %v -> %v, b %v -> %v", aCopy, a, bCopy, b)
			}
		})
	}
}

// TestCompareEveryBytePosition verifies that every one of the 16 bytes
// participates in the comparison: for each position i, two UUIDs that differ
// only at byte[i] must be ordered by that byte. This covers the complete
// 16-byte representation, including the first byte (byte[0]) and the last
// byte (byte[15]).
func TestCompareEveryBytePosition(t *testing.T) {
	for i := 0; i < 16; i++ {
		lo := UUID{}
		hi := UUID{}
		hi[i] = 0x01

		if got := Compare(lo, hi); got != -1 {
			t.Errorf("byte[%d]: Compare(lo, hi) = %d, want -1", i, got)
		}
		if got := Compare(hi, lo); got != 1 {
			t.Errorf("byte[%d]: Compare(hi, lo) = %d, want 1", i, got)
		}
	}
}

// TestCompareUnsignedBytes verifies that bytes are compared as unsigned
// values in 0..255, not as signed int8 (-128..127): 0x80 must compare
// greater than 0x7F.
func TestCompareUnsignedBytes(t *testing.T) {
	high := UUID{0x80}
	low := UUID{0x7f}

	if got := Compare(high, low); got != 1 {
		t.Errorf("Compare(0x80..., 0x7f...) = %d, want 1 (unsigned byte order)", got)
	}
	if got := Compare(low, high); got != -1 {
		t.Errorf("Compare(0x7f..., 0x80...) = %d, want -1 (unsigned byte order)", got)
	}
}

// TestCompareNotVersionOrdering verifies that the version nibble (the high
// nibble of byte[6]) is not treated as a separate or prioritized sort key. A
// difference in an earlier byte decides the result even when it contradicts
// the version order.
func TestCompareNotVersionOrdering(t *testing.T) {
	// a has the smaller byte[0] (0x00) but version 4 (byte[6] = 0x40).
	a := UUID{}
	a[6] = 0x40
	// b has the larger byte[0] (0x01) but version 1 (byte[6] = 0x10).
	b := UUID{0x01}
	b[6] = 0x10

	// A version-first ordering would rank a (version 4) above b (version 1);
	// byte-by-byte ordering instead compares byte[0] first, so a < b.
	if got := Compare(a, b); got != -1 {
		t.Errorf("Compare(a, b) = %d, want -1 (byte order decides, not version bits)", got)
	}
	if got := Compare(b, a); got != 1 {
		t.Errorf("Compare(b, a) = %d, want 1 (byte order decides, not version bits)", got)
	}
}

// TestCompareNotTimeOrdering verifies that the comparison is not a
// timestamp-only ordering. Two UUIDs whose timestamp field (bytes 0..7) is
// identical must still be ordered by the remaining bytes.
func TestCompareNotTimeOrdering(t *testing.T) {
	ts := [8]byte{0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08}
	a := UUID{}
	copy(a[:8], ts[:])
	b := a
	b[15] = 0x01 // differs only at byte[15] (node field), not in the timestamp

	// A timestamp-only ordering would treat these as equal; the full 16-byte
	// lexicographic ordering decides by the last byte, so a < b.
	if got := Compare(a, b); got != -1 {
		t.Errorf("Compare(a, b) = %d, want -1 (full 16-byte order, not timestamp-only)", got)
	}
	if got := Compare(b, a); got != 1 {
		t.Errorf("Compare(b, a) = %d, want 1 (full 16-byte order, not timestamp-only)", got)
	}
}
