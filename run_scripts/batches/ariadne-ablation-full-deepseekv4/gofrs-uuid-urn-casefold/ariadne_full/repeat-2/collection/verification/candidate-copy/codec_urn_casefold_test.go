package uuid

import "testing"

// urnPrefixVariants returns every ASCII case variant of the 9-byte URN prefix
// "urn:uuid:". The two colon separators stay fixed while the 7 letter
// positions are individually toggled between lower and upper case, yielding
// 2^7 = 128 distinct prefixes.
func urnPrefixVariants() []string {
	const lower = "urn:uuid:"
	// Letter positions within the 9-byte prefix; colons (3 and 8) are fixed.
	letters := [...]int{0, 1, 2, 4, 5, 6, 7}

	variants := make([]string, 0, 1<<len(letters))
	for mask := 0; mask < 1<<len(letters); mask++ {
		b := []byte(lower)
		for i, idx := range letters {
			if mask&(1<<i) != 0 {
				b[idx] -= 'a' - 'A'
			}
		}
		variants = append(variants, string(b))
	}
	return variants
}

// TestFromStringURNPrefixCaseFold exhaustively verifies that every ASCII case
// combination of the "urn:uuid:" prefix parses to the same UUID for both the
// canonical and hashlike bodies.
func TestFromStringURNPrefixCaseFold(t *testing.T) {
	bodies := []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"6ba7b8109dad11d180b400c04fd430c8",
	}
	for _, body := range bodies {
		for _, prefix := range urnPrefixVariants() {
			input := prefix + body
			got, err := FromString(input)
			if err != nil {
				t.Fatalf("FromString(%q): unexpected error: %v", input, err)
			}
			if got != codecTestUUID {
				t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
			}
		}
	}
}

// TestUnmarshalTextURNPrefixCaseFold exhaustively verifies that every ASCII
// case combination of the "urn:uuid:" prefix unmarshals to the same UUID.
func TestUnmarshalTextURNPrefixCaseFold(t *testing.T) {
	bodies := []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"6ba7b8109dad11d180b400c04fd430c8",
	}
	for _, body := range bodies {
		for _, prefix := range urnPrefixVariants() {
			input := prefix + body
			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Fatalf("UnmarshalText(%q): unexpected error: %v", input, err)
			}
			if u != codecTestUUID {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
			}
		}
	}
}

// TestParseURNPrefixCaseFold verifies that a mixed-case prefix combined with a
// mixed-case hex body parses to the canonical UUID, and that String() output
// remains the canonical lowercase form regardless of the input casing.
func TestParseURNPrefixCaseFold(t *testing.T) {
	const input = "UrN:UuId:6BA7B810-9DAD-11D1-80B4-00C04FD430C8"
	const wantString = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	var u UUID
	if err := u.Parse(input); err != nil {
		t.Fatalf("Parse(%q): unexpected error: %v", input, err)
	}
	if u != codecTestUUID {
		t.Fatalf("Parse(%q) = %v, want %v", input, u, codecTestUUID)
	}
	if got := u.String(); got != wantString {
		t.Fatalf("Parse(%q).String() = %q, want %q", input, got, wantString)
	}
}

// urnCasefoldRejectCases are inputs that must remain rejected after the
// prefix case-folding change: wrong namespaces, wrong separators, wrong
// lengths, corrupt bodies and URN wrapping a braced body.
var urnCasefoldRejectCases = []struct {
	name  string
	input string
}{
	{"wrongNamespaceLower", "urn:urid:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	{"wrongNamespaceMixed", "UrN:uRiD:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	{"wrongSeparatorDash", "urn-uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	{"wrongSeparatorSpace", "urn uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	{"ninthByteNotColon", "urn:uuid66ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	{"length40", "urn:uuid:6ba7b8109dad11d180b400c04fd430c"},
	{"length42", "urn:uuid:6ba7b8109dad11d180b400c04fd430c80"},
	{"length44", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c"},
	{"length46", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c80"},
	{"corruptBody", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430q8"},
	{"urnBracedBody", "urn:uuid:{6ba7b810-9dad-11d1-80b4-00c04fd430c8}"},
}

// TestFromStringURNPrefixCaseFoldRejects verifies that invalid URN-shaped
// inputs are still rejected by FromString.
func TestFromStringURNPrefixCaseFoldRejects(t *testing.T) {
	for _, tc := range urnCasefoldRejectCases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := FromString(tc.input)
			if err == nil {
				t.Fatalf("FromString(%q): want err != nil, got %v", tc.input, got)
			}
		})
	}
}

// TestUnmarshalTextURNPrefixCaseFoldRejects verifies that invalid URN-shaped
// inputs are still rejected by UnmarshalText.
func TestUnmarshalTextURNPrefixCaseFoldRejects(t *testing.T) {
	for _, tc := range urnCasefoldRejectCases {
		t.Run(tc.name, func(t *testing.T) {
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Fatalf("UnmarshalText(%q): want err != nil, got %v", tc.input, u)
			}
		})
	}
}
