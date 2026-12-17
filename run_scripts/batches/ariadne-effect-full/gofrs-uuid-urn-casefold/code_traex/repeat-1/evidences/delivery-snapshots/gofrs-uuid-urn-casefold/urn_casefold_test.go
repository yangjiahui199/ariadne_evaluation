package uuid

import (
	"errors"
	"testing"
)

// foldURNPrefix returns the literal "urn:uuid:" prefix with each of its seven
// alphabetic characters uppercased according to the corresponding bit in mask.
// Bit 0 maps to the scheme 'u', bits 1..2 to "rn", and bits 3..6 to "uuid".
func foldURNPrefix(mask int) string {
	const lower = "urn:uuid:"
	b := []byte(lower)
	letters := [7]int{0, 1, 2, 4, 5, 6, 7}
	for i, idx := range letters {
		if mask&(1<<i) != 0 {
			b[idx] = b[idx] - 'a' + 'A'
		}
	}
	return string(b)
}

// TestFromStringAndUnmarshalTextURNPrefixCaseInsensitive exhaustively checks
// every ASCII case combination of the "urn:uuid:" prefix (2^7 = 128) for both
// canonical and hashlike bodies, and verifies FromString and UnmarshalText
// accept the input and yield exactly the UUID produced by the lowercase prefix.
func TestFromStringAndUnmarshalTextURNPrefixCaseInsensitive(t *testing.T) {
	const (
		canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
		hashlike  = "6ba7b8109dad11d180b400c04fd430c8"
	)

	for _, body := range []struct {
		name string
		text string
	}{
		{"canonical", canonical},
		{"hashlike", hashlike},
	} {
		reference, err := FromString("urn:uuid:" + body.text)
		if err != nil {
			t.Fatalf("reference FromString(%q): %v", "urn:uuid:"+body.text, err)
		}

		for mask := 0; mask < 1<<7; mask++ {
			prefix := foldURNPrefix(mask)
			input := prefix + body.text

			t.Run(body.name+"/"+prefix, func(t *testing.T) {
				got, err := FromString(input)
				if err != nil {
					t.Fatalf("FromString(%q): %v", input, err)
				}
				if got != reference {
					t.Fatalf("FromString(%q) = %v, want %v", input, got, reference)
				}

				var u UUID
				if err := u.UnmarshalText([]byte(input)); err != nil {
					t.Fatalf("UnmarshalText(%q): %v", input, err)
				}
				if u != reference {
					t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, reference)
				}
			})
		}
	}
}

// TestURNPrefixCaseInsensitiveStringCanonical verifies that String() keeps
// emitting the canonical lowercase form regardless of prefix or body casing.
func TestURNPrefixCaseInsensitiveStringCanonical(t *testing.T) {
	cases := []string{
		"URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"Urn:Uuid:6BA7B810-9DAD-11D1-80B4-00C04FD430C8",
		"uRn:UuId:6ba7b8109dad11d180b400c04fd430c8",
	}
	const want = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	for _, input := range cases {
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if s := got.String(); s != want {
			t.Fatalf("FromString(%q).String() = %q, want %q", input, s, want)
		}
	}
}

// TestURNPrefixCaseInsensitiveBoundaryReject verifies that only the prefix
// case was relaxed: wrong namespace/separators/lengths and corrupted bodies
// are still rejected with the original error values.
func TestURNPrefixCaseInsensitiveBoundaryReject(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	cases := []struct {
		name    string
		input   string
		wantErr error
	}{
		{"wrongNamespace", "uuid:urn:" + canonical, ErrInvalidURNPrefix},
		{"wrongNamespaceUpper", "UUID:URN:" + canonical, ErrInvalidURNPrefix},
		{"digitInsteadOfColon", "urn:uuid6" + canonical, ErrInvalidURNPrefix},
		{"letterInsteadOfColon", "urn:uuidx" + canonical, ErrInvalidURNPrefix},
		{"dashSeparator", "urn-uuid:" + canonical, ErrInvalidURNPrefix},
		{"shortBody", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"corruptBody", "Urn:Uuid:6ba7b810-9dad-11d1-80b4-00c04fd430cz", ErrInvalidFormat},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); !errors.Is(err, tc.wantErr) {
				t.Fatalf("FromString(%q) = %v, want errors.Is(..., %v)", tc.input, err, tc.wantErr)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); !errors.Is(err, tc.wantErr) {
				t.Fatalf("UnmarshalText(%q) = %v, want errors.Is(..., %v)", tc.input, err, tc.wantErr)
			}
		})
	}
}
