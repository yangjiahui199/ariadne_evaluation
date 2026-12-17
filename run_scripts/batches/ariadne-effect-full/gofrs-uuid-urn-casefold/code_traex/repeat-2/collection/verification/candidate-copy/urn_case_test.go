package uuid

import (
	"errors"
	"testing"
)

const (
	urnCaseCanonical = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	urnCaseHashlike  = "6ba7b8109dad11d180b400c04fd430c8"
)

// TestURNPrefixCaseInsensitive ensures that any ASCII case combination of the
// "urn:uuid:" prefix is accepted by FromString and UUID.UnmarshalText, and that
// the resulting UUID equals the one parsed from the lowercase prefix while
// String() keeps its canonical lowercase form regardless of input case.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	prefixes := []string{
		"URN:UUID:",
		"Urn:Uuid:",
		"uRn:uUiD:",
		"URN:uuid:",
		"urn:UUID:",
		"UrN:UuId:",
	}
	bodies := []struct {
		name string
		body string
	}{
		{"canonical", urnCaseCanonical},
		{"hashlike", urnCaseHashlike},
	}

	for _, prefix := range prefixes {
		for _, body := range bodies {
			input := prefix + body.body
			t.Run(prefix+body.name, func(t *testing.T) {
				got, err := FromString(input)
				if err != nil {
					t.Fatalf("FromString(%q): %v", input, err)
				}
				if got != codecTestUUID {
					t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
				}
				if want := urnCaseCanonical; got.String() != want {
					t.Fatalf("FromString(%q).String() = %q, want %q", input, got.String(), want)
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
}

// TestURNPrefixCaseInsensitiveUppercaseBody ensures a mixed-case prefix with an
// uppercase hexadecimal body still resolves to the canonical UUID.
func TestURNPrefixCaseInsensitiveUppercaseBody(t *testing.T) {
	inputs := []string{
		"URN:UUID:6BA7B810-9DAD-11D1-80B4-00C04FD430C8",
		"urn:UUID:6BA7B8109DAD11D180B400C04FD430C8",
	}
	for _, input := range inputs {
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if got != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
		if want := urnCaseCanonical; got.String() != want {
			t.Fatalf("FromString(%q).String() = %q, want %q", input, got.String(), want)
		}
	}
}

// TestURNPrefixCaseInsensitiveRejectsInvalid ensures that only the case of the
// legal "urn:uuid:" prefix is relaxed: wrong namespace, wrong separator, wrong
// length and corrupt hexadecimal bodies are still rejected.
func TestURNPrefixCaseInsensitiveRejectsInvalid(t *testing.T) {
	cases := []struct {
		name  string
		input string
	}{
		{"wrongNamespaceLower", "urn:xuid:" + urnCaseCanonical},
		{"wrongNamespaceMixedCase", "UrN:XuiD:" + urnCaseCanonical},
		{"missingTrailingColon", "urn:uuid" + urnCaseCanonical},
		{"bodyTooShort", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c"},
		{"corruptHex", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd43zz"},
		{"dashInHashBody", "urn:uuid:6ba7b8109dad-11d1-80b4-00c04fd430c8"},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); err == nil {
				t.Errorf("FromString(%q): want err != nil", tc.input)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Errorf("UnmarshalText(%q): want err != nil", tc.input)
			}
		})
	}
}

// TestURNWrongNamespaceKeepsPrefixError ensures a same-length but wrong
// namespace still returns ErrInvalidURNPrefix (not merely some error).
func TestURNWrongNamespaceKeepsPrefixError(t *testing.T) {
	input := "urn:xuid:" + urnCaseCanonical
	_, err := FromString(input)
	if !errors.Is(err, ErrInvalidURNPrefix) {
		t.Fatalf("FromString(%q) error = %v, want ErrInvalidURNPrefix", input, err)
	}
}
