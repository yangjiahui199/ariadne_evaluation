package uuid

import (
	"errors"
	"testing"
)

// TestURNPrefixCaseInsensitive verifies that FromString and UnmarshalText accept
// every ASCII case combination of the "urn:uuid:" scheme/namespace prefix and
// resolve it to the same UUID as the canonical lowercase prefix, while String()
// and MarshalText() keep their canonical lowercase output.
func TestURNPrefixCaseInsensitive(t *testing.T) {
	const (
		canonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
		hashBody      = "6ba7b8109dad11d180b400c04fd430c8"
		canonical     = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	)

	// "urn:uuid:" keeps its two ':' separators fixed; only the seven letters at
	// indices 0,1,2,4,5,6,7 may vary by ASCII case. Enumerate all 2^7 variants.
	const prefixTemplate = "urn:uuid:"
	letterIndices := []int{0, 1, 2, 4, 5, 6, 7}

	for mask := 0; mask < 1<<len(letterIndices); mask++ {
		p := []byte(prefixTemplate)
		for i, idx := range letterIndices {
			if mask&(1<<i) != 0 {
				p[idx] = p[idx] - 'a' + 'A'
			}
		}
		prefix := string(p)

		canonicalInput := prefix + canonicalBody
		got, err := FromString(canonicalInput)
		if err != nil {
			t.Fatalf("FromString(%q): %v", canonicalInput, err)
		}
		if got != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", canonicalInput, got, codecTestUUID)
		}
		if got.String() != canonical {
			t.Fatalf("FromString(%q).String() = %q, want %q", canonicalInput, got.String(), canonical)
		}
		marshaled, err := got.MarshalText()
		if err != nil {
			t.Fatalf("MarshalText(%q): %v", canonicalInput, err)
		}
		if string(marshaled) != canonical {
			t.Fatalf("MarshalText(%q) = %q, want %q", canonicalInput, marshaled, canonical)
		}

		var u UUID
		if err := u.UnmarshalText([]byte(canonicalInput)); err != nil {
			t.Fatalf("UnmarshalText(%q): %v", canonicalInput, err)
		}
		if u != codecTestUUID {
			t.Fatalf("UnmarshalText(%q) = %v, want %v", canonicalInput, u, codecTestUUID)
		}

		// The hashlike body (total length 41) accepts the same prefix too.
		hashInput := prefix + hashBody
		gotHash, err := FromString(hashInput)
		if err != nil {
			t.Fatalf("FromString(%q): %v", hashInput, err)
		}
		if gotHash != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", hashInput, gotHash, codecTestUUID)
		}
	}
}

// TestURNPrefixCaseInsensitiveRejectsInvalid verifies that only the prefix
// case is relaxed: wrong namespace, wrong separator, wrong length and damaged
// UUID bodies are still rejected with the same errors.
func TestURNPrefixCaseInsensitiveRejectsInvalid(t *testing.T) {
	const body = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

	cases := []struct {
		name    string
		input   string
		wantErr error
	}{
		{"wrong namespace lowercase", "urn:xuid:" + body, ErrInvalidURNPrefix},
		{"wrong namespace mixed case", "URN:XUID:" + body, ErrInvalidURNPrefix},
		{"missing trailing colon", "urn:uuid" + body, ErrIncorrectLength},
		{"wrong length mixed prefix", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430c", ErrIncorrectLength},
		{"corrupted hex body", "URN:UUID:6ba7b810-9dad-11d1-80b4-00c04fd430cg", ErrInvalidFormat},
		{"wrong dash positions", "URN:UUID:6ba7b810-9dad1-1d1-80b4-00c04fd430c8", ErrInvalidDashes},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := FromString(tc.input); !errors.Is(err, tc.wantErr) {
				t.Errorf("FromString(%q) error = %v, want %v", tc.input, err, tc.wantErr)
			}
			var u UUID
			if err := u.UnmarshalText([]byte(tc.input)); !errors.Is(err, tc.wantErr) {
				t.Errorf("UnmarshalText(%q) error = %v, want %v", tc.input, err, tc.wantErr)
			}
		})
	}
}
