package main

import (
	"bytes"
	"errors"
	"io"
	"strings"
	"testing"

	"github.com/jmespath/go-jmespath"
)

// This reader emits a one-time transport error followed by EOF, so a caller
// must retain the error from the discard operation itself.
type collectorOnceError struct{ emitted bool }

func (r *collectorOnceError) Read([]byte) (int, error) {
	if !r.emitted {
		r.emitted = true
		return 0, errors.New("collector transport error while discarding")
	}
	return 0, io.EOF
}

func TestCollectorFatalReadDuringDiscard(t *testing.T) {
	compiled, _ := jmespath.Compile("@")
	in := io.MultiReader(strings.NewReader(strings.Repeat("x", 70000)), &collectorOnceError{})
	var out, diag bytes.Buffer
	rc := streamJSONL(in, &out, &diag, compiled, true, 2)
	t.Logf("actual rc=%d, stdout=%q, stderr=%q", rc, out.String(), diag.String())
	if rc != 3 {
		t.Fatalf("stream read failure during bounded discard must return 3 under skip; got %d", rc)
	}
}
