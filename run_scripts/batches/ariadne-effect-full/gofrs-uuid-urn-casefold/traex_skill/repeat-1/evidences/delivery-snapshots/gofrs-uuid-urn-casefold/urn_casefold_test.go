package uuid

import "testing"

// urnCaseVariants returns every ASCII case combination of the lowercase
// input string. Input must consist only of ASCII lowercase letters.
func urnCaseVariants(s string) []string {
	n := 1 << len(s)
	variants := make([]string, 0, n)
	for mask := 0; mask < n; mask++ {
		b := []byte(s)
		for i := range b {
			if mask&(1<<i) != 0 {
				b[i] -= 'a' - 'A'
			}
		}
		variants = append(variants, string(b))
	}
	return variants
}

// TestFromStringMixedCaseURNPrefix verifies that FromString and UnmarshalText
// accept every ASCII case combination of the "urn:uuid:" prefix and resolve to
// the same UUID. String() must remain canonical regardless of input case.
func TestFromStringMixedCaseURNPrefix(t *testing.T) {
	const canonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	const hashBody = "6ba7b8109dad11d180b400c04fd430c8"
	want := codecTestUUID

	bodies := []struct {
		name string
		body string
	}{
		{"canonical", canonicalBody},
		{"hash", hashBody},
	}

	for _, scheme := range urnCaseVariants("urn") {
		for _, nid := range urnCaseVariants("uuid") {
			prefix := scheme + ":" + nid + ":"
			for _, b := range bodies {
				input := prefix + b.body
				t.Run(prefix+b.name, func(t *testing.T) {
					got, err := FromString(input)
					if err != nil {
						t.Fatalf("FromString(%q): %v", input, err)
					}
					if got != want {
						t.Fatalf("FromString(%q) = %v, want %v", input, got, want)
					}

					var u UUID
					if err := u.UnmarshalText([]byte(input)); err != nil {
						t.Fatalf("UnmarshalText(%q): %v", input, err)
					}
					if u != want {
						t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, want)
					}

					if got.String() != canonicalBody {
						t.Fatalf("String() = %q, want canonical %q", got.String(), canonicalBody)
					}
				})
			}
		}
	}
}

// TestFromStringMixedCaseURNPrefixUpperCaseBody verifies the hex body keeps its
// existing case rules: an uppercase body behind a mixed-case prefix still
// parses and String() still returns the canonical lowercase form.
func TestFromStringMixedCaseURNPrefixUpperCaseBody(t *testing.T) {
	const input = "UrN:UuId:6BA7B810-9DAD-11D1-80B4-00C04FD430C8"
	const want = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	got, err := FromString(input)
	if err != nil {
		t.Fatalf("FromString(%q): %v", input, err)
	}
	if got != codecTestUUID {
		t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
	}
	if got.String() != want {
		t.Fatalf("String() = %q, want %q", got.String(), want)
	}
}

// TestFromStringMixedCaseURNPrefixInvalid verifies that relaxing the prefix
// case does not loosen the other parsing rules.
func TestFromStringMixedCaseURNPrefixInvalid(t *testing.T) {
	const canonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	cases := []struct {
		name  string
		input string
	}{
		{"wrongNamespace", "urn:ubid:" + canonicalBody},
		{"wrongNamespaceUpper", "URN:UBID:" + canonicalBody},
		{"wrongSeparatorUnderscore", "urn_uuid:" + canonicalBody},
		{"wrongSeparatorDash", "urn:uuid-" + canonicalBody},
		{"missingColon", "urn:uuid" + canonicalBody},
		{"truncatedBody", "URN:UUID:" + "6ba7b810-9dad-11d1-80b4-00c04fd430c"},
		{"corruptedBody", "Urn:Uuid:" + "6ba7b810-9dad-11d1-80b4-00c04fd43zzz"},
		{"wrongLength", "urn:uuid:" + "6ba7b8109dad11d180b400c04fd430c8f"},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got, err := FromString(tc.input)
			if err == nil {
				t.Errorf("FromString(%q): want err != nil, got %v", tc.input, got)
			}

			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Errorf("UnmarshalText(%q): want err != nil, got %v", tc.input, u)
			}
		})
	}
}
