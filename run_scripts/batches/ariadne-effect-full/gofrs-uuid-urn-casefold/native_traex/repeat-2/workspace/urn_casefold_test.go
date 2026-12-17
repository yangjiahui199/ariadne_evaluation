package uuid

import "testing"

// urnCasePrefix returns the "urn:uuid:" prefix with each of its seven ASCII
// letters case-folded according to the bits in mask. Bit i (LSB first) controls
// the i-th letter of the prefix.
func urnCasePrefix(mask int) string {
	const base = "urn:uuid:"
	letters := []int{0, 1, 2, 4, 5, 6, 7}
	b := []byte(base)
	for i, pos := range letters {
		if mask&(1<<i) != 0 {
			b[pos] = b[pos] - ('a' - 'A')
		}
	}
	return string(b)
}

// TestURNPrefixCaseInsensitive verifies that every ASCII case combination of
// the "urn:uuid:" prefix is accepted by both FromString and UnmarshalText and
// yields the same UUID as the canonical lowercase prefix.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	const hashlike = "6ba7b8109dad11d180b400c04fd430c8"

	for mask := 0; mask < 1<<7; mask++ {
		prefix := urnCasePrefix(mask)

		for _, body := range []string{canonical, hashlike} {
			input := prefix + body

			got, err := FromString(input)
			if err != nil {
				t.Fatalf("FromString(%q): unexpected error: %v", input, err)
			}
			if want := codecTestUUID; got != want {
				t.Fatalf("FromString(%q) = %v, want %v", input, got, want)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Fatalf("UnmarshalText(%q): unexpected error: %v", input, err)
			}
			if want := codecTestUUID; u != want {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, want)
			}
		}
	}
}

// TestURNPrefixInvalidVariants verifies that relaxing the URN prefix case does
// not accept wrong namespaces, wrong separators, wrong lengths, or a damaged
// UUID body.
func TestURNPrefixInvalidVariants(t *testing.T) {
	invalid := []string{
		// Wrong namespace.
		"URN:URI:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uri:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuii:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		// Wrong separator.
		"urn-uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid-6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid;6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		// Wrong length (missing or extra character after the prefix).
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8=",
		// Damaged UUID body.
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430cz",
		"URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd43zzz",
		"UrN:UuId:6ba7b8109dad11d180b400c04fd430q8",
	}

	for _, input := range invalid {
		if _, err := FromString(input); err == nil {
			t.Errorf("FromString(%q): want error, got nil", input)
		}
		var u UUID
		if err := u.UnmarshalText([]byte(input)); err == nil {
			t.Errorf("UnmarshalText(%q): want error, got nil", input)
		}
	}
}
