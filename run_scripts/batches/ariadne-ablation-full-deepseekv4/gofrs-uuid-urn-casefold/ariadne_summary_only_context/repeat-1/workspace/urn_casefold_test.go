package uuid

import (
	"errors"
	"testing"
)

// TestURNCaseInsensitivePrefix verifies that every ASCII case combination of
// the "urn:uuid:" prefix (all 2^7 letter-case variants) parses to the same
// UUID as the standard lowercase prefix, via both FromString and UnmarshalText.
// It also asserts that String() keeps emitting the lowercase canonical form.
func TestURNCaseInsensitivePrefix(t *testing.T) {
	const body = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	// Letter positions in "urn:uuid:" (colons at indices 3 and 8 are fixed).
	positions := []int{0, 1, 2, 4, 5, 6, 7}
	for mask := 0; mask < 1<<len(positions); mask++ {
		prefix := []byte("urn:uuid:")
		for i, pos := range positions {
			if mask&(1<<i) != 0 {
				prefix[pos] -= 'a' - 'A'
			}
		}
		input := string(prefix) + body

		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if got != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
		if s := got.String(); s != body {
			t.Fatalf("FromString(%q).String() = %q, want %q", input, s, body)
		}

		var u UUID
		if err := u.UnmarshalText([]byte(input)); err != nil {
			t.Fatalf("UnmarshalText(%q): %v", input, err)
		}
		if u != codecTestUUID {
			t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
		}
	}
}

// TestURNCaseInsensitivePrefixMixedCaseBody checks that a case-folded URN
// prefix combined with uppercase hex bodies (canonical and hashlike) yields
// the same UUID value, and that String()/MarshalText() stay lowercase canonical.
func TestURNCaseInsensitivePrefixMixedCaseBody(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	cases := []struct {
		name  string
		input string
	}{
		{"upperBodyCanonical", "URN:UUID:6BA7B810-9DAD-11D1-80B4-00C04FD430C8"},
		{"upperBodyHashlike", "uRn:uUiD:6BA7B8109DAD11D180B400C04FD430C8"},
		{"mixedPrefixLowerBody", "UrN:uUiD:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := FromString(tc.input)
			if err != nil {
				t.Fatal(err)
			}
			if got != codecTestUUID {
				t.Fatalf("FromString(%q) = %v, want %v", tc.input, got, codecTestUUID)
			}
			if s := got.String(); s != canonical {
				t.Fatalf("String() = %q, want %q", s, canonical)
			}
			mt, err := got.MarshalText()
			if err != nil {
				t.Fatal(err)
			}
			if string(mt) != canonical {
				t.Fatalf("MarshalText() = %q, want %q", mt, canonical)
			}
		})
	}
}

// TestURNCaseInsensitivePrefixInvalid keeps the existing rejection behaviour:
// wrong namespace, wrong separators, wrong length and corrupted bodies must
// still fail with the same errors as before the case-insensitivity change.
func TestURNCaseInsensitivePrefixInvalid(t *testing.T) {
	cases := []struct {
		name  string
		input string
		want  error
	}{
		{"wrongNamespace", "uuid:urn:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongNamespaceMixedCase", "UUID:URN:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongSeparator", "urn;uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongTrailingColon", "urn:uuid;6ba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidURNPrefix},
		{"wrongLength", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"corruptedBody", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430cg", ErrInvalidFormat},
		{"wrongDashes", "URN:UUID:6ba7b8109-dad-11d1-80b4-00c04fd430c8", ErrInvalidDashes},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); !errors.Is(err, tc.want) {
				t.Fatalf("FromString(%q): err = %v, want %v", tc.input, err, tc.want)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); !errors.Is(err, tc.want) {
				t.Fatalf("UnmarshalText(%q): err = %v, want %v", tc.input, err, tc.want)
			}
		})
	}
}
