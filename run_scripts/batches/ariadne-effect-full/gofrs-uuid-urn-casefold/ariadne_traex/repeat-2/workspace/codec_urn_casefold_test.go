package uuid

import (
	"bytes"
	"errors"
	"testing"
)

// urnCasePrefix builds the "urn:uuid:" prefix with the seven letters
// (u, r, n, u, u, i, d) switched to uppercase according to the low seven bits
// of mask. The two colon separators are always left untouched.
func urnCasePrefix(mask uint) string {
	b := []byte("urn:uuid:")
	letters := [7]int{0, 1, 2, 4, 5, 6, 7}
	for i, pos := range letters {
		if mask&(1<<i) != 0 {
			b[pos] -= 'a' - 'A'
		}
	}
	return string(b)
}

// TestFromStringURNCaseInsensitivePrefix verifies that every one of the
// 2^7 = 128 ASCII case combinations of the URN prefix letters parses to the
// same UUID, for both the canonical and hash-like bodies. It also asserts that
// String() and MarshalText() keep returning the canonical lower-case form
// regardless of the prefix (or body) case used on input.
func TestFromStringURNCaseInsensitivePrefix(t *testing.T) {
	const (
		canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
		hashlike  = "6ba7b8109dad11d180b400c04fd430c8"
	)
	bodies := []struct {
		name string
		body string
	}{
		{"canonical", canonical},
		{"hashlike", hashlike},
	}

	for _, body := range bodies {
		for mask := uint(0); mask < 128; mask++ {
			input := urnCasePrefix(mask) + body.body

			got, err := FromString(input)
			if err != nil {
				t.Fatalf("FromString(%q): %v", input, err)
			}
			if got != codecTestUUID {
				t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
			}
			if s := got.String(); s != canonical {
				t.Fatalf("FromString(%q).String() = %q, want %q", input, s, canonical)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Fatalf("UnmarshalText(%q): %v", input, err)
			}
			if u != codecTestUUID {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
			}
			if mt, err := u.MarshalText(); err != nil || !bytes.Equal(mt, []byte(canonical)) {
				t.Fatalf("UnmarshalText(%q).MarshalText() = %q, %v; want %q", input, mt, err, canonical)
			}
		}
	}
}

// TestFromStringURNCaseInsensitivePrefixNamedForms pins down the explicitly
// requested representative prefixes (all lower, all upper, and mixed case) so
// the coverage of the required forms is visible by name.
func TestFromStringURNCaseInsensitivePrefixNamedForms(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	prefixes := []struct {
		name   string
		prefix string
	}{
		{"allLower", "urn:uuid:"},
		{"allUpper", "URN:UUID:"},
		{"mixedUrNUuId", "UrN:UuId:"},
		{"mixedURnUUID", "uRn:UUID:"},
	}

	for _, tc := range prefixes {
		t.Run(tc.name, func(t *testing.T) {
			input := tc.prefix + canonical

			got, err := FromString(input)
			if err != nil {
				t.Fatalf("FromString(%q): %v", input, err)
			}
			if got != codecTestUUID {
				t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Fatalf("UnmarshalText(%q): %v", input, err)
			}
			if u != codecTestUUID {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
			}
		})
	}
}

// TestUnmarshalTextURNCaseInsensitivePrefixRejectsInvalid confirms that only the
// letter case of a valid URN prefix was relaxed: wrong namespaces, wrong
// separators, wrong lengths and damaged bodies are still rejected with their
// original error type.
func TestUnmarshalTextURNCaseInsensitivePrefixRejectsInvalid(t *testing.T) {
	cases := []struct {
		name  string
		input string
		err   error
	}{
		{"wrongNamespaceLower", "uuid:urn:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongNamespaceUpper", "UUID:URN:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"shortNamespaceUpper", "URN:URN:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrIncorrectLength},
		{"wrongSeparatorDash", "urn-uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongSeparatorTrailingDash", "urn:uuid-6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"missingTrailingColon", "urn:uuid6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrIncorrectLength},
		{"tooShort", "urn:uuid:6ba7b810", ErrIncorrectLength},
		{"tooLong", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8f", ErrIncorrectLength},
		{"invalidHex", "UrN:UuId:6ba7b810-9dad-11d1-80b4-00c04fd430z8", ErrInvalidFormat},
		{"misplacedDashes", "URN:UUID:6ba7b8109-dad-11d1-80b4-00c04fd430c8", ErrInvalidDashes},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); !errors.Is(err, tc.err) {
				t.Fatalf("FromString(%q) error = %v, want errors.Is(err, %v)", tc.input, err, tc.err)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); !errors.Is(err, tc.err) {
				t.Fatalf("UnmarshalText(%q) error = %v, want errors.Is(err, %v)", tc.input, err, tc.err)
			}
		})
	}
}
