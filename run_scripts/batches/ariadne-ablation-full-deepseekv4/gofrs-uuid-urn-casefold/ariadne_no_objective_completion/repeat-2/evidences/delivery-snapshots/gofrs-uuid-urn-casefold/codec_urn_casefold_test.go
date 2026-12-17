package uuid

import (
	"bytes"
	"errors"
	"testing"
)

// urnCaseFoldPrefixes returns every ASCII case combination of the "urn:uuid:"
// prefix. The prefix has seven letters, so this yields all 2^7 = 128
// combinations, covering the "any ASCII case combination" requirement.
func urnCaseFoldPrefixes() []string {
	const base = "urn:uuid:"
	positions := make([]int, 0, len(base))
	for i := 0; i < len(base); i++ {
		if base[i] >= 'a' && base[i] <= 'z' {
			positions = append(positions, i)
		}
	}
	out := make([]string, 0, 1<<len(positions))
	for mask := 0; mask < 1<<len(positions); mask++ {
		b := []byte(base)
		for j, p := range positions {
			if mask&(1<<j) != 0 {
				b[p] = b[p] - 'a' + 'A'
			}
		}
		out = append(out, string(b))
	}
	return out
}

const (
	urnCaseFoldCanonicalLower = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	urnCaseFoldCanonicalUpper = "6BA7B810-9DAD-11D1-80B4-00C04FD430C8"
	urnCaseFoldHashLower      = "6ba7b8109dad11d180b400c04fd430c8"
	urnCaseFoldHashUpper      = "6BA7B8109DAD11D180B400C04FD430C8"
)

var urnCaseFoldBodies = []string{
	urnCaseFoldCanonicalLower,
	urnCaseFoldCanonicalUpper,
	urnCaseFoldHashLower,
	urnCaseFoldHashUpper,
}

// TestFromStringURNPrefixCaseInsensitive checks that FromString accepts every
// ASCII case combination of the "urn:uuid:" prefix for both canonical and
// hash-like bodies, in lower and upper case, and always produces the same UUID
// whose String() is the canonical lowercase form.
func TestFromStringURNPrefixCaseInsensitive(t *testing.T) {
	for _, prefix := range urnCaseFoldPrefixes() {
		for _, body := range urnCaseFoldBodies {
			input := prefix + body
			got, err := FromString(input)
			if err != nil {
				t.Errorf("FromString(%q): unexpected error: %v", input, err)
				continue
			}
			if got != codecTestUUID {
				t.Errorf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
			}
			if want := "6ba7b810-9dad-11d1-80b4-00c04fd430c8"; got.String() != want {
				t.Errorf("FromString(%q).String() = %q, want %q", input, got.String(), want)
			}
		}
	}
}

// TestUnmarshalTextURNPrefixCaseInsensitive checks that UUID.UnmarshalText
// accepts the same prefix set as FromString and yields the same UUID bytes.
func TestUnmarshalTextURNPrefixCaseInsensitive(t *testing.T) {
	for _, prefix := range urnCaseFoldPrefixes() {
		for _, body := range urnCaseFoldBodies {
			input := prefix + body
			var u UUID
			if err := u.UnmarshalText([]byte(input)); err != nil {
				t.Errorf("UnmarshalText(%q): unexpected error: %v", input, err)
				continue
			}
			if want := codecTestUUID; u != want {
				t.Errorf("UnmarshalText(%q) = %v, want %v", input, u, want)
			}
			got, err := u.MarshalText()
			if err != nil {
				t.Errorf("UnmarshalText(%q).MarshalText(): %v", input, err)
				continue
			}
			if want := []byte("6ba7b810-9dad-11d1-80b4-00c04fd430c8"); !bytes.Equal(got, want) {
				t.Errorf("UnmarshalText(%q).MarshalText() = %q, want %q", input, got, want)
			}
		}
	}
}

// TestUnmarshalTextURNPrefixCaseInsensitiveStable checks that repeated calls
// with different case prefixes on the same receiver are stable and agree with
// Parse/FromString.
func TestUnmarshalTextURNPrefixCaseInsensitiveStable(t *testing.T) {
	prefixes := []string{
		"urn:uuid:",
		"URN:UUID:",
		"UrN:UUID:",
		"uRn:uUiD:",
		"URN:uuid:",
		"urn:UUID:",
		"Urn:uUID:",
		"uRN:Uuid:",
	}
	var u UUID
	for _, prefix := range prefixes {
		input := prefix + urnCaseFoldCanonicalLower
		if err := u.UnmarshalText([]byte(input)); err != nil {
			t.Fatalf("UnmarshalText(%q): %v", input, err)
		}
		if u != codecTestUUID {
			t.Fatalf("UnmarshalText(%q) = %v, want %v", input, u, codecTestUUID)
		}
		var p UUID
		if err := p.Parse(input); err != nil {
			t.Fatalf("Parse(%q): %v", input, err)
		}
		if p != u {
			t.Fatalf("Parse(%q) = %v, want UnmarshalText result %v", input, p, u)
		}
	}
}

// TestURNPrefixCaseInsensitiveInvalidRejected checks that only the prefix case
// was relaxed: wrong namespaces, wrong separators, wrong lengths and corrupted
// bodies keep being rejected with the existing error semantics.
func TestURNPrefixCaseInsensitiveInvalidRejected(t *testing.T) {
	cases := []struct {
		name  string
		input string
		want  error
	}{
		{"wrongNamespace", "URN:GUID:" + urnCaseFoldCanonicalLower, ErrInvalidURNPrefix},
		{"wrongNamespaceHash", "UrN:GuId:" + urnCaseFoldHashLower, ErrInvalidURNPrefix},
		{"wrongSeparatorDash", "URN-UUID:" + urnCaseFoldCanonicalLower, ErrInvalidURNPrefix},
		{"missingColon", "urn:uuid" + urnCaseFoldCanonicalLower, ErrIncorrectLength},
		{"truncatedBody", "urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"bracedUrnWrongLength", "urn:uuid:{6ba7b810-9dad-11d1-80b4-00c04fd430c8}", ErrIncorrectLength},
		{"nonHexBody", "URN:UUID:zba7b810-9dad-11d1-80b4-00c04fd430c8", ErrInvalidFormat},
		{"misplacedDashes", "uRN:Uuid:6ba7b8109-dad-11d1-80b4-00c04fd430c8", ErrInvalidDashes},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got, err := FromString(tc.input); err == nil {
				t.Errorf("FromString(%q): want error, got %v", tc.input, got)
			} else if !errors.Is(err, tc.want) {
				t.Errorf("FromString(%q): error %v does not match %v", tc.input, err, tc.want)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); err == nil {
				t.Errorf("UnmarshalText(%q): want error, got %v", tc.input, u)
			} else if !errors.Is(err, tc.want) {
				t.Errorf("UnmarshalText(%q): error %v does not match %v", tc.input, err, tc.want)
			}
		})
	}
}

// TestURNPrefixCaseInsensitiveLegacyForms checks that previously supported
// representations keep parsing to the same UUID.
func TestURNPrefixCaseInsensitiveLegacyForms(t *testing.T) {
	legacy := []string{
		"6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"6ba7b8109dad11d180b400c04fd430c8",
		"{6ba7b810-9dad-11d1-80b4-00c04fd430c8}",
		"{6ba7b8109dad11d180b400c04fd430c8}",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid:6ba7b8109dad11d180b400c04fd430c8",
	}
	for _, input := range legacy {
		got, err := FromString(input)
		if err != nil {
			t.Errorf("FromString(%q): unexpected error: %v", input, err)
			continue
		}
		if got != codecTestUUID {
			t.Errorf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
	}
}
