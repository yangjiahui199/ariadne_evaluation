package main
import (
 "bytes"
 "errors"
 "io"
 "strings"
 "testing"
 "github.com/jmespath/go-jmespath"
)
type collectorReadFailure struct{}
func (collectorReadFailure) Read([]byte)(int,error){return 0,errors.New("collector read failure")}
type collectorWriteFailure struct{}
func (collectorWriteFailure) Write([]byte)(int,error){return 0,errors.New("collector write failure")}
func TestCollectorFatalReadSkip(t *testing.T){
 e,_:=jmespath.Compile("@");var out bytes.Buffer
 if code:=streamJSONL(collectorReadFailure{},&out,e,"skip",10);code!=3{t.Fatalf("got %d, want 3",code)}
}
func TestCollectorFatalWriteSkip(t *testing.T){
 e,_:=jmespath.Compile("@");if code:=streamJSONL(strings.NewReader("1\n2\n"),collectorWriteFailure{},e,"skip",10);code!=3{t.Fatalf("got %d, want 3",code)}
}
func TestCollectorReadErrorAfterOverlongSkip(t *testing.T){
 e,_:=jmespath.Compile("@");r:=io.MultiReader(strings.NewReader(strings.Repeat(" ",70000)),collectorReadFailure{});var out bytes.Buffer
 if code:=streamJSONL(r,&out,e,"skip",10);code!=3{t.Fatalf("got %d, want 3",code)}
}
