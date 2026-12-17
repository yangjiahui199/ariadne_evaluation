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
	"fmt"
	"testing"
)

const urnCanonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
const urnHashlikeBody = "6ba7b8109dad11d180b400c04fd430c8"

// urnLetterPositions are the byte offsets of the seven letters within the
// nine-byte URN prefix "urn:uuid:" (the two colons sit at offsets 3 and 8).
var urnLetterPositions = [7]int{0, 1, 2, 4, 5, 6, 7}

// urnPrefixForMask builds the nine-byte URN prefix for a bitmask where bit i
// selects the case of the i-th letter (0 = lowercase, 1 = uppercase).
func urnPrefixForMask(mask int) string {
	letters := [...]byte{'u', 'r', 'n', 'u', 'u', 'i', 'd'}
	prefix := []byte("urn:uuid:")
	for i, pos := range urnLetterPositions {
		if mask&(1<<i) != 0 {
			prefix[pos] = letters[i] - ('a' - 'A')
		}
	}
	return string(prefix)
}

// TestURNPrefixCaseInsensitive exhausts all 2^7 case combinations of the
// URN prefix letters against both canonical and hashlike bodies, asserting
// FromString and UnmarshalText accept each and yield the same UUID as the
// all-lowercase prefix.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	canonicalWant, err := FromString("urn:uuid:" + urnCanonicalBody)
	if err != nil {
		t.Fatalf("FromString(lowercase urn canonical): %v", err)
	}
	hashlikeWant, err := FromString("urn:uuid:" + urnHashlikeBody)
	if err != nil {
		t.Fatalf("FromString(lowercase urn hashlike): %v", err)
	}

	bodies := []struct {
		name string
		body string
		want UUID
	}{
		{name: "canonical", body: urnCanonicalBody, want: canonicalWant},
		{name: "hashlike", body: urnHashlikeBody, want: hashlikeWant},
	}

	for mask := 0; mask < 1<<len(urnLetterPositions); mask++ {
		prefix := urnPrefixForMask(mask)
		for _, body := range bodies {
			input := prefix + body.body
			t.Run(fmt.Sprintf("%s/%s", prefix, body.name), func(t *testing.T) {
				got, err := FromString(input)
				if err != nil {
					t.Fatalf("FromString(%q): %v", input, err)
				}
				if got != body.want {
					t.Fatalf("FromString(%q) = %v, want %v", input, got, body.want)
				}

				var u UUID
				if err := u.UnmarshalText([]byte(input)); err != nil {
					t.Fatalf("UnmarshalText(%q): %v", input, err)
				}
				if u != body.want {
					t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, body.want)
				}
			})
		}
	}
}

// TestURNPrefixCaseInsensitiveOutput asserts that mixed-case prefixes and
// mixed-case bodies still normalize to the canonical lowercase String form.
func TestURNPrefixCaseInsensitiveOutput(t *testing.T) {
	inputs := []string{
		"URN:UUID:6BA7B810-9DAD-11D1-80B4-00C04FD430C8",
		"UrN:UuId:6Ba7B810-9DaD-11D1-80B4-00C04Fd430C8",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
	}
	const want = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	for _, input := range inputs {
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if s := got.String(); s != want {
			t.Fatalf("FromString(%q).String() = %q, want %q", input, s, want)
		}
		text, err := got.MarshalText()
		if err != nil {
			t.Fatalf("MarshalText(%q): %v", input, err)
		}
		if string(text) != want {
			t.Fatalf("MarshalText(%q) = %q, want %q", input, string(text), want)
		}
	}
}

// TestURNPrefixCaseInsensitiveInvalid asserts that invalid URN inputs keep
// rejecting with the same error categories as before: bad namespace and bad
// separator yield ErrInvalidURNPrefix, bad length ErrIncorrectLength, corrupt
// body ErrInvalidFormat, and misplaced dashes ErrInvalidDashes.
func TestURNPrefixCaseInsensitiveInvalid(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	const mixedPrefix = "UrN:UuId:"

	cases := []struct {
		name    string
		input   string
		wantErr error
	}{
		{
			name:    "WrongNamespaceTransposed",
			input:   "uuid:urn:" + canonical,
			wantErr: ErrInvalidURNPrefix,
		},
		{
			// "URN:URN:" is only eight bytes, so the whole input falls into
			// the wrong-length path rather than the URN-prefix path.
			name:    "WrongNamespaceUpperURN",
			input:   "URN:URN:" + canonical,
			wantErr: ErrIncorrectLength,
		},
		{
			name:    "SeparatorDashFirstColon",
			input:   "urn-uuid:" + canonical,
			wantErr: ErrInvalidURNPrefix,
		},
		{
			name:    "SeparatorDashTrailingColon",
			input:   "urn:uuid-" + canonical,
			wantErr: ErrInvalidURNPrefix,
		},
		{
			name:    "SeparatorMissingTrailingColon",
			input:   "urn:uuid" + canonical,
			wantErr: ErrIncorrectLength,
		},
		{
			name:    "LengthShortURN",
			input:   "urn:uuid:" + "6ba7b810-9dad-11d1-80b4-00c04fd430c",
			wantErr: ErrIncorrectLength,
		},
		{
			name:    "LengthLongURN",
			input:   "urn:uuid:" + canonical + "-",
			wantErr: ErrIncorrectLength,
		},
		{
			name:    "CorruptHexBody",
			input:   mixedPrefix + "6ba7b810-9dad-11d1-80b4-00c04fd43zzz",
			wantErr: ErrInvalidFormat,
		},
		{
			name:    "MisplacedDashesBody",
			input:   mixedPrefix + "6ba7b810-9dad1-1d1-80b4-00c04fd430c8",
			wantErr: ErrInvalidDashes,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, err := FromString(tc.input)
			if err == nil {
				t.Fatalf("FromString(%q): want error, got nil", tc.input)
			}
			if !errors.Is(err, tc.wantErr) {
				t.Fatalf("FromString(%q): want errors.Is(err, %v) true, got %v", tc.input, tc.wantErr, err)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Fatalf("UnmarshalText(%q): want error, got nil", tc.input)
			} else if !errors.Is(err, tc.wantErr) {
				t.Fatalf("UnmarshalText(%q): want errors.Is(err, %v) true, got %v", tc.input, tc.wantErr, err)
			}
		})
	}
}
