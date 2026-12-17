package homedir

import (
    "os"
    "testing"
)

func TestBenchmarkEmptyPath(t *testing.T) {
    got, err := Expand("")
    if err != nil || got != "" { t.Fatalf("got %q %v",got,err) }
}

func TestBenchmarkLoneTilde(t *testing.T) {
    before:=os.Getenv("HOME"); defer os.Setenv("HOME",before)
    os.Setenv("HOME","/bench/home")
    home,err:=Dir(); if err!=nil {t.Fatal(err)}
    got, err := Expand("~"); if err != nil || got != home { t.Fatalf("got %q %v; want %q",got,err,home) }
}

func TestBenchmarkRelativePaths(t *testing.T) {
    for _, want:=range []string{"f","relative/sub","/already/absolute"} {
        got,err:=Expand(want); if err!=nil || got!=want {t.Fatalf("%s => %s, %v",want,got,err)}
    }
}

func TestBenchmarkSeparatorAndError(t *testing.T) {
    before:=os.Getenv("HOME"); defer os.Setenv("HOME",before)
    os.Setenv("HOME","/bench/home")
    home,err:=Dir(); if err!=nil {t.Fatal(err)}
    for _, suffix:=range []string{"/etc/data",`\etc\data`} {
        got,err:=Expand("~"+suffix); if err!=nil || got!=home+suffix {t.Fatalf("got %q %v; want %q",got,err,home+suffix)}
    }
    if _,err:=Expand("~someone/dir"); err==nil {t.Fatal("unexpected acceptance of another user")}
}
