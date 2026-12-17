package uuid

import (
	"errors"
	"testing"
)

// urnCasefoldBody is the canonical UUID text used after the URN prefix in
// the case-folding tests.
const urnCasefoldBody = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"

// TestURNCaseInsensitivePrefix exercises every ASCII case combination of the
// seven letters in "urn:uuid:" and verifies that both FromString and
// UnmarshalText accept the resulting URN and produce the same UUID.
func TestURNCaseInsensitivePrefix(t *testing.T) {
	want := codecTestUUID

	positions := [...]int{0, 1, 2, 4, 5, 6, 7}
	lower := [...]byte{'u', 'r', 'n', 'u', 'u', 'i', 'd'}

	for mask := 0; mask < 1<<len(lower); mask++ {
		var prefix [9]byte
		prefix[3] = ':'
		prefix[8] = ':'
		for i := range lower {
			c := lower[i]
			if mask&(1<<i) != 0 {
				c -= 'a' - 'A'
			}
			prefix[positions[i]] = c
		}
		input := string(prefix[:]) + urnCasefoldBody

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
	}
}

// TestURNCaseInsensitivePrefixPreservesStringForm ensures that accepting a
// mixed-case URN prefix (and mixed-case hex body) never changes the canonical
// output of String().
func TestURNCaseInsensitivePrefixPreservesStringForm(t *testing.T) {
	inputs := []string{
		"URN:UUID:6BA7B810-9DAD-11D1-80B4-00C04FD430C8",
		"Urn:Uuid:6ba7b8109dad11d180b400c04fd430c8",
		"uRn:uUiD:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
	}
	for _, input := range inputs {
		u, err := FromString(input)
		if err != nil {
			t.Fatalf("FromString(%q): %v", input, err)
		}
		if got, want := u.String(), "6ba7b810-9dad-11d1-80b4-00c04fd430c8"; got != want {
			t.Fatalf("%q.String() = %q, want %q", input, got, want)
		}
	}
}

// TestURNCaseInsensitivePrefixRejectsInvalid ensures that the case-folding
// relaxation only applies to the legal URN prefix: wrong namespaces, wrong
// separators, wrong lengths and corrupt UUID bodies are still rejected.
func TestURNCaseInsensitivePrefixRejectsInvalid(t *testing.T) {
	inputs := []string{
		"URN:XUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"URN:NOTUUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn;uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid.6ba7b810-9dad-11d1-80b4-00c04fd430c8",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c",
		"urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430zz",
	}
	for _, input := range inputs {
		if _, err := FromString(input); err == nil {
			t.Errorf("FromString(%q): want error, got nil", input)
		}
		var u UUID
		if err := u.UnmarshalText([]byte(input)); err == nil {
			t.Errorf("UnmarshalText(%q): want error, got nil", input)
		}
	}
}

// TestURNCaseInsensitivePrefixErrorIdentity locks down the errors returned for
// a wrong namespace and a wrong length so the relaxation does not silently
// change which failure is reported.
func TestURNCaseInsensitivePrefixErrorIdentity(t *testing.T) {
	_, err := FromString("URN:XUID:6ba7b810-9dad-11d1-80b4-00c04fd430c8")
	if !errors.Is(err, ErrInvalidURNPrefix) {
		t.Errorf("wrong namespace: got %v, want ErrInvalidURNPrefix", err)
	}

	_, err = FromString("urn:uuid:6ba7b810-9dad-11d1-80b4-00c04fd430c")
	if !errors.Is(err, ErrIncorrectLength) {
		t.Errorf("wrong length: got %v, want ErrIncorrectLength", err)
	}
}
