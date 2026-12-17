package uuid

import "testing"

// TestCaseInsensitiveURNPrefix verifies that FromString and UnmarshalText
// accept every ASCII case combination of the "urn:uuid:" prefix and produce
// the same UUID, while String() keeps its canonical lowercase form.
func TestCaseInsensitiveURNPrefix(t *testing.T) {
	const canonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	want := Must(FromString(canonical))

	// The prefix has seven letters ("u", "r", "n", "u", "u", "i", "d");
	// enumerate all 2^7 ASCII case combinations.
	const prefixLetters = "urnuuid"
	for mask := 0; mask < 1<<len(prefixLetters); mask++ {
		var prefix [9]byte
		li := 0
		for i := 0; i < 9; i++ {
			c := "urn:uuid:"[i]
			if c != ':' {
				if mask&(1<<li) != 0 {
					c -= 'a' - 'A'
				}
				li++
			}
			prefix[i] = c
		}

		name := string(prefix[:]) + canonical
		t.Run(name, func(t *testing.T) {
			got, err := FromString(name)
			if err != nil {
				t.Fatalf("FromString(%q): unexpected error: %v", name, err)
			}
			if got != want {
				t.Fatalf("FromString(%q) = %v, want %v", name, got, want)
			}
			if got.String() != canonical {
				t.Fatalf("FromString(%q).String() = %q, want %q", name, got.String(), canonical)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(name)); err != nil {
				t.Fatalf("UnmarshalText(%q): unexpected error: %v", name, err)
			}
			if u != want {
				t.Fatalf("UnmarshalText(%q) = %v, want %v", name, u, want)
			}
		})
	}
}

// TestCaseInsensitiveURNPrefixHashlike covers the hash-like body with a
// mixed-case prefix and an uppercase body, ensuring the parsed UUID matches.
func TestCaseInsensitiveURNPrefixHashlike(t *testing.T) {
	const hash = "6BA7B8109DAD11D180B400C04FD430C8"
	want := Must(FromString(hash))

	for _, prefix := range []string{
		"urn:uuid:",
		"URN:UUID:",
		"Urn:Uuid:",
		"uRn:uUiD:",
	} {
		input := prefix + hash
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): unexpected error: %v", input, err)
		}
		if got != want {
			t.Fatalf("FromString(%q) = %v, want %v", input, got, want)
		}

		var u UUID
		if err := u.UnmarshalText([]byte(input)); err != nil {
			t.Fatalf("UnmarshalText(%q): unexpected error: %v", input, err)
		}
		if u != want {
			t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, want)
		}
	}
}

// TestCaseInsensitiveURNPrefixRejectsInvalid ensures only case changes are
// relaxed: wrong namespace, wrong separators, wrong length, and malformed
// bodies are still rejected.
func TestCaseInsensitiveURNPrefixRejectsInvalid(t *testing.T) {
	cases := []struct {
		name string
		in   string
	}{
		{"wrongNamespace", "urn:uuxd:6ba7b8109dad11d180b400c04fd430c8"},
		{"wrongSchemeSeparator", "urn;uuid:6ba7b8109dad11d180b400c04fd430c8"},
		{"wrongNidSeparator", "urn:uuid;6ba7b8109dad11d180b400c04fd430c8"},
		{"shortBody", "urn:uuid:6ba7b810"},
		{"wrongDashPositions", "URN:UUID:6ba7b8109dad-11d180b400c04fd430c8"},
		{"badHexBody", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd43zzz"},
		{"bracedAfterPrefix", "urn:uuid:{6ba7b810-9dad-11d1-80b4-00c04fd430c8}"},
		{"nonASCIIPrefixLetter", "urn:\u0131uid:6ba7b810-9dad-11d1-80b4-00c04fd430c8"},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.in); err == nil {
				t.Errorf("FromString(%q): want error, got nil", tc.in)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.in)); err == nil {
				t.Errorf("UnmarshalText(%q): want error, got %v", tc.in, u)
			}
		})
	}
}
