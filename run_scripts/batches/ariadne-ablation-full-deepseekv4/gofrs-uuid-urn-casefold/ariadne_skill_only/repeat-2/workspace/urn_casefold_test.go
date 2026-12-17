package uuid

import (
	"bytes"
	"errors"
	"testing"
)

// The URN prefix "urn:uuid:" contains 7 letters. foldURNPrefix returns the
// prefix with each letter upper-cased according to the matching bit in mask,
// covering every ASCII case combination exhaustively.
func foldURNPrefix(mask int) string {
	const letters = "urnuuid"
	b := make([]byte, 9)
	li := 0
	for i := 0; i < 9; i++ {
		switch i {
		case 3, 8:
			b[i] = ':'
		default:
			c := letters[li]
			if mask&(1<<li) != 0 {
				c = c - 'a' + 'A'
			}
			b[i] = c
			li++
		}
	}
	return string(b)
}

// TestFromStringMixedCaseURNPrefix verifies that every ASCII case combination
// of the "urn:uuid:" prefix is accepted by FromString and yields the same
// UUID for both canonical and hash-like bodies.
func TestFromStringMixedCaseURNPrefix(t *testing.T) {
	for _, body := range []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"6ba7b8109dad11d180b400c04fd430c8",
		"6BA7B810-9DAD-11D1-80B4-00C04FD430C8",
	} {
		for mask := 0; mask < 1<<7; mask++ {
			input := foldURNPrefix(mask) + body
			got, err := FromString(input)
			if err != nil {
				t.Fatalf("FromString(%q): %v", input, err)
			}
			if got != codecTestUUID {
				t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
			}
			// The output form must remain the canonical lowercase representation.
			if got.String() != "6ba7b810-9dad-11d1-80b4-00c04fd430c8" {
				t.Fatalf("FromString(%q).String() = %q, want canonical form", input, got.String())
			}
		}
	}
}

// TestUnmarshalTextMixedCaseURNPrefix verifies the same case-insensitive URN
// prefix behavior through UUID.UnmarshalText.
func TestUnmarshalTextMixedCaseURNPrefix(t *testing.T) {
	for _, body := range []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"6ba7b8109dad11d180b400c04fd430c8",
	} {
		for mask := 0; mask < 1<<7; mask++ {
			input := foldURNPrefix(mask) + body
			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Fatalf("UnmarshalText(%q): %v", input, err)
			}
			if !bytes.Equal(u[:], codecTestData) {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestData)
			}
		}
	}
}

// TestMixedCaseURNPrefixRejectsInvalid still rejects wrong namespaces, wrong
// separators, wrong lengths, and corrupted bodies even when the prefix is
// case-folded.
func TestMixedCaseURNPrefixRejectsInvalid(t *testing.T) {
	cases := []struct {
		name  string
		input string
		want  error
	}{
		{"wrongNamespaceLower", "urn:isbn:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongNamespaceMixed", "URN:ISBN:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongSeparatorScheme", "urn-uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongSeparatorNID", "urn:uuid-6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongLength", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"corruptedBody", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430zz", ErrInvalidFormat},
		{"hashWrongNamespace", "urn:isbn:6ba7b8109dad11d180b400c04fd430c8", ErrInvalidURNPrefix},
		{"hashWrongLength", "urn:uuid:6ba7b8109dad11d180b400c04fd430c", ErrIncorrectLength},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := FromString(tc.input)
			if err == nil {
				t.Fatalf("FromString(%q): want error, got %v", tc.input, got)
			}
			if !errors.Is(err, tc.want) {
				t.Fatalf("FromString(%q): error = %v, want %v", tc.input, err, tc.want)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Fatalf("UnmarshalText(%q): want error, got %v", tc.input, u)
			} else if !errors.Is(err, tc.want) {
				t.Fatalf("UnmarshalText(%q): error = %v, want %v", tc.input, err, tc.want)
			}
		})
	}
}

// TestURNPrefixNoRegression guards the historically accepted representations
// that must not change behavior: no prefix, lowercase URN, and braced forms.
func TestURNPrefixNoRegression(t *testing.T) {
	inputs := []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"{6ba7b810-9dad-11d1-80b4-00c04fd430c8}",
		"urn:uuid:6ba7b8109dad11d180b400c04fd430c8",
	}
	for _, input := range inputs {
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if got != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
	}
}
