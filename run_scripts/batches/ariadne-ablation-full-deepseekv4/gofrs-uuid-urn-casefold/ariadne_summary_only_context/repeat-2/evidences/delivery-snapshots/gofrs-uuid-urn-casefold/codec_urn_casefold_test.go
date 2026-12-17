// Copyright (C) 2013-2018 by Maxim Bublis <b@codemonkey.ru>
//
// Permission is hereby granted, free of charge, to any person obtaining
// a copy of this software and associated documentation files (the
// "Software"), to deal in the Software without restriction, including
// without limitation the rights to use, copy, modify, merge, publish,
// distribute, sublicense, and/or sell copies of the Software, and to
// permit persons to whom the Software is furnished to do so, subject to
// the following conditions:
//
// The above copyright notice and this permission notice shall be
// included in all copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
// EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
// MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
// NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
// LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
// OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
// WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

package uuid

import (
	"errors"
	"testing"
)

// urnPrefix returns the URN UUID namespace prefix with each of its seven
// letters (u, r, n, u, u, i, d) upper-cased when the corresponding bit in
// mask is set. The two colons are always literal colons.
func urnPrefix(mask uint8) string {
	// Letters in the order they appear in "urn:uuid:".
	const letters = "urnuuid"
	b := make([]byte, 9)
	li := 0
	for i := 0; i < 9; i++ {
		switch i {
		case 3, 8:
			b[i] = ':'
		default:
			c := letters[li]
			if int(mask)&(1<<li) != 0 {
				c = c - 'a' + 'A'
			}
			b[i] = c
			li++
		}
	}
	return string(b)
}

// TestURNPrefixCaseInsensitive verifies that FromString and UnmarshalText
// accept every ASCII case combination of the "urn:uuid:" prefix and resolve
// it to the same UUID as the lowercase prefix, while String/MarshalText keep
// emitting the canonical lowercase representation.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	const canonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	const hashlikeBody = "6ba7b8109dad11d180b400c04fd430c8"

	canonicalWant, err := FromString("urn:uuid:" + canonicalBody)
	if err != nil {
		t.Fatalf("lowercase canonical reference: %v", err)
	}
	hashlikeWant, err := FromString("urn:uuid:" + hashlikeBody)
	if err != nil {
		t.Fatalf("lowercase hashlike reference: %v", err)
	}

	// "urn:uuid:" contains seven letters (u, r, n, u, u, i, d), so there are
	// 2^7 = 128 distinct ASCII case combinations of the prefix.
	for mask := 0; mask < 128; mask++ {
		prefix := urnPrefix(uint8(mask))
		for _, tc := range []struct {
			body string
			want UUID
		}{
			{canonicalBody, canonicalWant},
			{hashlikeBody, hashlikeWant},
		} {
			input := prefix + tc.body

			got, err := FromString(input)
			if err != nil {
				t.Errorf("FromString(%q): %v", input, err)
			} else {
				if got != tc.want {
					t.Errorf("FromString(%q) = %v, want %v", input, got, tc.want)
				}
				if s := got.String(); s != canonicalBody {
					t.Errorf("FromString(%q).String() = %q, want %q", input, s, canonicalBody)
				}
				if text, err := got.MarshalText(); err != nil {
					t.Errorf("FromString(%q).MarshalText(): %v", input, err)
				} else if string(text) != canonicalBody {
					t.Errorf("FromString(%q).MarshalText() = %q, want %q", input, text, canonicalBody)
				}
			}

			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Errorf("UnmarshalText(%q): %v", input, err)
			} else if u != tc.want {
				t.Errorf("UnmarshalText(%q) = %v, want %v", input, u, tc.want)
			}
		}
	}
}

// TestURNPrefixRejectsInvalid verifies that wrong namespaces, wrong
// separators, wrong lengths and corrupted bodies are still rejected with the
// same error semantics as before, for both FromString and UnmarshalText.
func TestURNPrefixRejectsInvalid(t *testing.T) {
	cases := []struct {
		name    string
		input   string
		wantErr error
	}{
		{"wrong namespace isbn", "urn:isbn:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"upper wrong namespace", "URN:ISBN:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"namespace and nid swapped", "uuid:urn:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrong separator dot", "urn.uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrong separator dash", "urn:uuid-6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"short body", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"corrupted body", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430cg", ErrInvalidFormat},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); !errors.Is(err, tc.wantErr) {
				t.Errorf("FromString(%q) error = %v, want %v", tc.input, err, tc.wantErr)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); !errors.Is(err, tc.wantErr) {
				t.Errorf("UnmarshalText(%q) error = %v, want %v", tc.input, err, tc.wantErr)
			}
		})
	}
}
