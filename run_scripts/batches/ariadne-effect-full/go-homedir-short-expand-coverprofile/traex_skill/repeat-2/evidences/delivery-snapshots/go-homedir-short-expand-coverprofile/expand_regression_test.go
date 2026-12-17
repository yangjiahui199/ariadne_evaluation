package homedir

import "testing"

func TestExpandEmptyAndOrdinaryPaths(t *testing.T) {
	// Empty path must round-trip without error or panic.
	if got, err := Expand(""); err != nil || got != "" {
		t.Fatalf("Expand(%q) = %q, %v; want %q, nil", "", got, err, "")
	}

	// Single-character and ordinary paths are not a tilde prefix and are
	// returned as-is.
	for _, in := range []string{"f", "/", "a", "relative/sub", "/already/absolute"} {
		if got, err := Expand(in); err != nil || got != in {
			t.Fatalf("Expand(%q) = %q, %v; want %q, nil", in, got, err, in)
		}
	}
}

func TestExpandLoneTilde(t *testing.T) {
	home, err := Dir()
	if err != nil {
		t.Fatalf("Dir: %s", err)
	}

	got, err := Expand("~")
	if err != nil || got != home {
		t.Fatalf("Expand(%q) = %q, %v; want %q, nil", "~", got, err, home)
	}
}

func TestExpandExistingBehavior(t *testing.T) {
	home, err := Dir()
	if err != nil {
		t.Fatalf("Dir: %s", err)
	}

	for _, tc := range []struct{ in, want string }{
		{"~/foo", home + "/foo"},
		{`~\foo`, home + `\foo`},
	} {
		if got, err := Expand(tc.in); err != nil || got != tc.want {
			t.Fatalf("Expand(%q) = %q, %v; want %q, nil", tc.in, got, err, tc.want)
		}
	}

	if _, err := Expand("~other"); err == nil {
		t.Fatal("Expand(~other) accepted another user's home directory")
	}
}
