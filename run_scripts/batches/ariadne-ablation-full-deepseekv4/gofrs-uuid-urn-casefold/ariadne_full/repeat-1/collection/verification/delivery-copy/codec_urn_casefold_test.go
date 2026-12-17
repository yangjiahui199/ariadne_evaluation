package uuid

import (
	"strings"
	"testing"
)

const (
	urnCasefoldCanonicalBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	urnCasefoldHashlikeBody  = "6ba7b8109dad11d180b400c04fd430c8"
)

// urnCasefoldPrefixes returns every ASCII letter-case combination of the URN
// prefix "urn:uuid:". The prefix has seven letters (u r n u u i d) with two
// fixed colons, so there are 2^7 = 128 combinations.
func urnCasefoldPrefixes() []string {
	const letters = "urnuuid"
	const count = 1 << len(letters)

	prefixes := make([]string, 0, count)
	for mask := 0; mask < count; mask++ {
		b := make([]byte, 9)
		li := 0
		for i := 0; i < 9; i++ {
			if i == 3 || i == 8 {
				b[i] = ':'
				continue
			}
			c := letters[li]
			if mask&(1<<li) != 0 {
				c -= 'a' - 'A'
			}
			b[i] = c
			li++
		}
		prefixes = append(prefixes, string(b))
	}
	return prefixes
}

// TestFromStringURNPrefixCaseFold exhaustively verifies that every ASCII
// letter-case combination of the "urn:uuid:" prefix parses to codecTestUUID
// for both canonical and hash-like bodies.
func TestFromStringURNPrefixCaseFold(t *testing.T) {
	for _, prefix := range urnCasefoldPrefixes() {
		for _, body := range []string{urnCasefoldCanonicalBody, urnCasefoldHashlikeBody} {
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

// TestUnmarshalTextURNPrefixCaseFold exhaustively verifies the same prefix
// combinations through UUID.UnmarshalText.
func TestUnmarshalTextURNPrefixCaseFold(t *testing.T) {
	for _, prefix := range urnCasefoldPrefixes() {
		for _, body := range []string{urnCasefoldCanonicalBody, urnCasefoldHashlikeBody} {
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

// TestFromStringURNPrefixCaseFoldOutputCanonical verifies that mixed-case
// prefixes and mixed-case bodies still produce the canonical lower-case
// String() output.
func TestFromStringURNPrefixCaseFoldOutputCanonical(t *testing.T) {
	inputs := []string{
		"URN:UUID:" + urnCasefoldCanonicalBody,
		"UrN:uUiD:" + urnCasefoldCanonicalBody,
		"urn:uuid:" + strings.ToUpper(urnCasefoldCanonicalBody),
		"UrN:UuId:" + urnCasefoldHashlikeBody,
		"URN:uuid:" + strings.ToUpper(urnCasefoldHashlikeBody),
	}
	const want = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
	for _, input := range inputs {
		got, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): unexpected error: %v", input, err)
		}
		if got != codecTestUUID {
			t.Fatalf("FromString(%q) = %v, want %v", input, got, codecTestUUID)
		}
		if s := got.String(); s != want {
			t.Fatalf("FromString(%q).String() = %q, want %q", input, s, want)
		}
	}
}

// TestParseURNPrefixCaseFold verifies that Parse and UnmarshalText agree on a
// mixed-case URN prefix.
func TestParseURNPrefixCaseFold(t *testing.T) {
	input := "UrN:UuId:" + urnCasefoldCanonicalBody
	var p1, p2 UUID
	if err := p1.Parse(input); err != nil {
		t.Fatalf("Parse(%q): unexpected error: %v", input, err)
	}
	if err := p2.UnmarshalText([]byte(input)); err != nil {
		t.Fatalf("UnmarshalText(%q): unexpected error: %v", input, err)
	}
	if p1 != p2 || p1 != codecTestUUID {
		t.Fatalf("Parse and UnmarshalText results differ: %v vs %v, want %v", p1, p2, codecTestUUID)
	}
}

// TestFromStringURNPrefixInvalid verifies that wrong namespaces, wrong
// separators, wrong lengths, damaged bodies and braced bodies under a URN
// are still rejected.
func TestFromStringURNPrefixInvalid(t *testing.T) {
	invalid := []string{
		// wrong namespace
		"urn:urid:" + urnCasefoldCanonicalBody,
		"URN:urid:" + urnCasefoldHashlikeBody,
		// wrong separators
		"urn-uuid:" + urnCasefoldCanonicalBody,
		"urn uuid:" + urnCasefoldCanonicalBody,
		"urn:uuid-" + urnCasefoldCanonicalBody,
		"urn:uuid " + urnCasefoldHashlikeBody,
		// ninth byte not a colon
		"urn:uuid6" + urnCasefoldCanonicalBody,
		"urn:uuid." + urnCasefoldHashlikeBody,
		// wrong lengths
		"urn:uuid:" + urnCasefoldCanonicalBody[:31],
		"urn:uuid:" + urnCasefoldCanonicalBody[:33],
		"urn:uuid:" + urnCasefoldCanonicalBody[:35],
		"urn:uuid:" + urnCasefoldCanonicalBody + "0",
		// damaged body
		"urn:uuid:" + "6ba7b810-9dad-11d1-80b4-00c04fd430z8",
		"URN:UUID:" + "6ba7b8109dad11d180b400c04fd430z8",
		// braced body under a URN
		"urn:uuid:{6ba7b810-9dad-11d1-80b4-00c04fd430c8}",
		"urn:uuid:{6ba7b8109dad11d180b400c04fd430c8}",
	}
	for _, input := range invalid {
		got, err := FromString(input)
		if err == nil {
			t.Errorf("FromString(%q): want err != nil, got %v", input, got)
		}
		var u UUID
		if err := u.UnmarshalText([]byte(input)); err == nil {
			t.Errorf("UnmarshalText(%q): want err != nil, got %v", input, u)
		}
	}
}
