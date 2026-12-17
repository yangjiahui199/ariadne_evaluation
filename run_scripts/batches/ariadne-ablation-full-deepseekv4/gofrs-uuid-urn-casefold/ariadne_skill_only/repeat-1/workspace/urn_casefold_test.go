package uuid

import "testing"

// casefoldPrefix returns prefix with the ASCII letters (a-z) uppercased
// according to the bits set in mask. mask bit i toggles the i-th letter
// (in left-to-right order); non-letter bytes are left untouched.
func casefoldPrefix(prefix string, mask uint) string {
	b := []byte(prefix)
	bit := uint(0)
	for i, c := range b {
		if 'a' <= c && c <= 'z' {
			if mask&(1<<bit) != 0 {
				b[i] = c - ('a' - 'A')
			}
			bit++
		}
	}
	return string(b)
}

// TestURNPrefixCaseInsensitive ensures that every ASCII case combination of
// the "urn:uuid:" prefix is accepted by both FromString and UnmarshalText and
// yields the same UUID, while String() keeps the canonical lowercase form.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	const plain = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	const prefixLetters = "urnuuid" // the 7 letters inside "urn:uuid:"

	for mask := 0; mask < 1<<len(prefixLetters); mask++ {
		input := casefoldPrefix("urn:uuid:", uint(mask)) + plain

		got, err := FromString(input)
		if err != nil {
			t.Errorf("FromString(%q): %v", input, err)
			continue
		}
		if got != codecTestUUID {
			t.Errorf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
		if s := got.String(); s != plain {
			t.Errorf("FromString(%q).String() = %q, want %q", input, s, plain)
		}

		var u UUID
		if err := u.UnmarshalText([]byte(input)); err != nil {
			t.Errorf("UnmarshalText(%q): %v", input, err)
			continue
		}
		if u != codecTestUUID {
			t.Errorf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
		}
	}
}

// TestURNPrefixCaseInsensitiveHashlike ensures a mixed-case prefix is also
// accepted for the hash-like (no dashes) body.
func TestURNPrefixCaseInsensitiveHashlike(t *testing.T) {
	input := "UrN:UuId:6ba7b8109dad11d180b400c04fd430c8"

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
}

// TestURNPrefixCaseInsensitiveRejects ensures that only the case of the
// "urn:uuid:" prefix is relaxed: wrong namespaces, separators, lengths and
// corrupt UUID bodies must still be rejected.
func TestURNPrefixCaseInsensitiveRejects(t *testing.T) {
	invalid := []string{
		// wrong namespace
		"urn:notuuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"URN:NOTUUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		// wrong separators
		"urn;uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid;6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn.uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		// wrong lengths
		"URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c",
		"URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8-",
		// corrupt UUID body
		"URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd43zzz",
		// dashes in the wrong positions
		"URN:UUID:6ba7b8109dad-11d1-80b4-00c04fd430c8",
	}

	for _, in := range invalid {
		if _, err := FromString(in); err == nil {
			t.Errorf("FromString(%q): want error, got nil", in)
		}
		var u UUID
		if err := u.UnmarshalText([]byte(in)); err == nil {
			t.Errorf("UnmarshalText(%q): want error, got nil", in)
		}
	}
}
