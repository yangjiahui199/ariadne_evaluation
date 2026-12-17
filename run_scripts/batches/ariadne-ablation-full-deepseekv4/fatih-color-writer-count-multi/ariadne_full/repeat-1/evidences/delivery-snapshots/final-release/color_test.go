package color

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"testing"

	"github.com/mattn/go-colorable"
)

// Testing colors is kinda different. First we test for given colors and their
// escaped formatted results. Next we create some visual tests to be tested.
// Each visual test includes the color name to be compared.
func TestColor(t *testing.T) {
	rb := new(bytes.Buffer)
	Output = rb

	NoColor = false

	testColors := []struct {
		text string
		code Attribute
	}{
		{text: "black", code: FgBlack},
		{text: "red", code: FgRed},
		{text: "green", code: FgGreen},
		{text: "yellow", code: FgYellow},
		{text: "blue", code: FgBlue},
		{text: "magent", code: FgMagenta},
		{text: "cyan", code: FgCyan},
		{text: "white", code: FgWhite},
		{text: "hblack", code: FgHiBlack},
		{text: "hred", code: FgHiRed},
		{text: "hgreen", code: FgHiGreen},
		{text: "hyellow", code: FgHiYellow},
		{text: "hblue", code: FgHiBlue},
		{text: "hmagent", code: FgHiMagenta},
		{text: "hcyan", code: FgHiCyan},
		{text: "hwhite", code: FgHiWhite},
	}

	for _, c := range testColors {
		New(c.code).Print(c.text)

		line, _ := rb.ReadString('\n')
		scannedLine := fmt.Sprintf("%q", line)
		colored := fmt.Sprintf("\x1b[%dm%s\x1b[0m", c.code, c.text)
		escapedForm := fmt.Sprintf("%q", colored)

		fmt.Printf("%s\t: %s\n", c.text, line)

		if scannedLine != escapedForm {
			t.Errorf("Expecting %s, got '%s'\n", escapedForm, scannedLine)
		}
	}

	for _, c := range testColors {
		line := New(c.code).Sprintf("%s", c.text)
		scannedLine := fmt.Sprintf("%q", line)
		colored := fmt.Sprintf("\x1b[%dm%s\x1b[0m", c.code, c.text)
		escapedForm := fmt.Sprintf("%q", colored)

		fmt.Printf("%s\t: %s\n", c.text, line)

		if scannedLine != escapedForm {
			t.Errorf("Expecting %s, got '%s'\n", escapedForm, scannedLine)
		}
	}
}

func TestColorEquals(t *testing.T) {
	fgblack1 := New(FgBlack)
	fgblack2 := New(FgBlack)
	bgblack := New(BgBlack)
	fgbgblack := New(FgBlack, BgBlack)
	fgblackbgred := New(FgBlack, BgRed)
	fgred := New(FgRed)
	bgred := New(BgRed)

	if !fgblack1.Equals(fgblack2) {
		t.Error("Two black colors are not equal")
	}

	if fgblack1.Equals(bgblack) {
		t.Error("Fg and bg black colors are equal")
	}

	if fgblack1.Equals(fgbgblack) {
		t.Error("Fg black equals fg/bg black color")
	}

	if fgblack1.Equals(fgred) {
		t.Error("Fg black equals Fg red")
	}

	if fgblack1.Equals(bgred) {
		t.Error("Fg black equals Bg red")
	}

	if fgblack1.Equals(fgblackbgred) {
		t.Error("Fg black equals fg black bg red")
	}
}

func TestNoColor(t *testing.T) {
	rb := new(bytes.Buffer)
	Output = rb

	testColors := []struct {
		text string
		code Attribute
	}{
		{text: "black", code: FgBlack},
		{text: "red", code: FgRed},
		{text: "green", code: FgGreen},
		{text: "yellow", code: FgYellow},
		{text: "blue", code: FgBlue},
		{text: "magent", code: FgMagenta},
		{text: "cyan", code: FgCyan},
		{text: "white", code: FgWhite},
		{text: "hblack", code: FgHiBlack},
		{text: "hred", code: FgHiRed},
		{text: "hgreen", code: FgHiGreen},
		{text: "hyellow", code: FgHiYellow},
		{text: "hblue", code: FgHiBlue},
		{text: "hmagent", code: FgHiMagenta},
		{text: "hcyan", code: FgHiCyan},
		{text: "hwhite", code: FgHiWhite},
	}

	for _, c := range testColors {
		p := New(c.code)
		p.DisableColor()
		p.Print(c.text)

		line, _ := rb.ReadString('\n')
		if line != c.text {
			t.Errorf("Expecting %s, got '%s'\n", c.text, line)
		}
	}

	// global check
	NoColor = true
	t.Cleanup(func() {
		NoColor = false
	})

	for _, c := range testColors {
		p := New(c.code)
		p.Print(c.text)

		line, _ := rb.ReadString('\n')
		if line != c.text {
			t.Errorf("Expecting %s, got '%s'\n", c.text, line)
		}
	}
}

func TestNoColor_Env(t *testing.T) {
	rb := new(bytes.Buffer)
	Output = rb

	testColors := []struct {
		text string
		code Attribute
	}{
		{text: "black", code: FgBlack},
		{text: "red", code: FgRed},
		{text: "green", code: FgGreen},
		{text: "yellow", code: FgYellow},
		{text: "blue", code: FgBlue},
		{text: "magent", code: FgMagenta},
		{text: "cyan", code: FgCyan},
		{text: "white", code: FgWhite},
		{text: "hblack", code: FgHiBlack},
		{text: "hred", code: FgHiRed},
		{text: "hgreen", code: FgHiGreen},
		{text: "hyellow", code: FgHiYellow},
		{text: "hblue", code: FgHiBlue},
		{text: "hmagent", code: FgHiMagenta},
		{text: "hcyan", code: FgHiCyan},
		{text: "hwhite", code: FgHiWhite},
	}

	os.Setenv("NO_COLOR", "1")
	t.Cleanup(func() {
		os.Unsetenv("NO_COLOR")
	})

	for _, c := range testColors {
		p := New(c.code)
		p.Print(c.text)

		line, _ := rb.ReadString('\n')
		if line != c.text {
			t.Errorf("Expecting %s, got '%s'\n", c.text, line)
		}
	}
}

func Test_noColorIsSet(t *testing.T) {
	tests := []struct {
		name string
		act  func()
		want bool
	}{
		{
			name: "default",
			act:  func() {},
			want: false,
		},
		{
			name: "NO_COLOR=1",
			act:  func() { os.Setenv("NO_COLOR", "1") },
			want: true,
		},
		{
			name: "NO_COLOR=",
			act:  func() { os.Setenv("NO_COLOR", "") },
			want: false,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Cleanup(func() {
				os.Unsetenv("NO_COLOR")
			})
			tt.act()
			if got := noColorIsSet(); got != tt.want {
				t.Errorf("noColorIsSet() = %v, want %v", got, tt.want)
			}
		})
	}
}

func TestColorVisual(t *testing.T) {
	// First Visual Test
	Output = colorable.NewColorableStdout()

	New(FgRed).Printf("red\t")
	New(BgRed).Print("         ")
	New(FgRed, Bold).Println(" red")

	New(FgGreen).Printf("green\t")
	New(BgGreen).Print("         ")
	New(FgGreen, Bold).Println(" green")

	New(FgYellow).Printf("yellow\t")
	New(BgYellow).Print("         ")
	New(FgYellow, Bold).Println(" yellow")

	New(FgBlue).Printf("blue\t")
	New(BgBlue).Print("         ")
	New(FgBlue, Bold).Println(" blue")

	New(FgMagenta).Printf("magenta\t")
	New(BgMagenta).Print("         ")
	New(FgMagenta, Bold).Println(" magenta")

	New(FgCyan).Printf("cyan\t")
	New(BgCyan).Print("         ")
	New(FgCyan, Bold).Println(" cyan")

	New(FgWhite).Printf("white\t")
	New(BgWhite).Print("         ")
	New(FgWhite, Bold).Println(" white")
	fmt.Println("")

	// Second Visual test
	Black("black")
	Red("red")
	Green("green")
	Yellow("yellow")
	Blue("blue")
	Magenta("magenta")
	Cyan("cyan")
	White("white")
	HiBlack("hblack")
	HiRed("hred")
	HiGreen("hgreen")
	HiYellow("hyellow")
	HiBlue("hblue")
	HiMagenta("hmagenta")
	HiCyan("hcyan")
	HiWhite("hwhite")

	// Third visual test
	fmt.Println()
	Set(FgBlue)
	fmt.Println("is this blue?")
	Unset()

	Set(FgMagenta)
	fmt.Println("and this magenta?")
	Unset()

	// Fourth Visual test
	fmt.Println()
	blue := New(FgBlue).PrintlnFunc()
	blue("blue text with custom print func")

	red := New(FgRed).PrintfFunc()
	red("red text with a printf func: %d\n", 123)

	put := New(FgYellow).SprintFunc()
	warn := New(FgRed).SprintFunc()

	fmt.Fprintf(Output, "this is a %s and this is %s.\n", put("warning"), warn("error"))

	info := New(FgWhite, BgGreen).SprintFunc()
	fmt.Fprintf(Output, "this %s rocks!\n", info("package"))

	notice := New(FgBlue).FprintFunc()
	notice(os.Stderr, "just a blue notice to stderr")

	// Fifth Visual Test
	fmt.Println()

	fmt.Fprintln(Output, BlackString("black"))
	fmt.Fprintln(Output, RedString("red"))
	fmt.Fprintln(Output, GreenString("green"))
	fmt.Fprintln(Output, YellowString("yellow"))
	fmt.Fprintln(Output, BlueString("blue"))
	fmt.Fprintln(Output, MagentaString("magenta"))
	fmt.Fprintln(Output, CyanString("cyan"))
	fmt.Fprintln(Output, WhiteString("white"))
	fmt.Fprintln(Output, HiBlackString("hblack"))
	fmt.Fprintln(Output, HiRedString("hred"))
	fmt.Fprintln(Output, HiGreenString("hgreen"))
	fmt.Fprintln(Output, HiYellowString("hyellow"))
	fmt.Fprintln(Output, HiBlueString("hblue"))
	fmt.Fprintln(Output, HiMagentaString("hmagenta"))
	fmt.Fprintln(Output, HiCyanString("hcyan"))
	fmt.Fprintln(Output, HiWhiteString("hwhite"))
}

func TestNoFormat(t *testing.T) {
	fmt.Printf("%s   %%s = ", BlackString("Black"))
	Black("%s")

	fmt.Printf("%s     %%s = ", RedString("Red"))
	Red("%s")

	fmt.Printf("%s   %%s = ", GreenString("Green"))
	Green("%s")

	fmt.Printf("%s  %%s = ", YellowString("Yellow"))
	Yellow("%s")

	fmt.Printf("%s    %%s = ", BlueString("Blue"))
	Blue("%s")

	fmt.Printf("%s %%s = ", MagentaString("Magenta"))
	Magenta("%s")

	fmt.Printf("%s    %%s = ", CyanString("Cyan"))
	Cyan("%s")

	fmt.Printf("%s   %%s = ", WhiteString("White"))
	White("%s")

	fmt.Printf("%s   %%s = ", HiBlackString("HiBlack"))
	HiBlack("%s")

	fmt.Printf("%s     %%s = ", HiRedString("HiRed"))
	HiRed("%s")

	fmt.Printf("%s   %%s = ", HiGreenString("HiGreen"))
	HiGreen("%s")

	fmt.Printf("%s  %%s = ", HiYellowString("HiYellow"))
	HiYellow("%s")

	fmt.Printf("%s    %%s = ", HiBlueString("HiBlue"))
	HiBlue("%s")

	fmt.Printf("%s %%s = ", HiMagentaString("HiMagenta"))
	HiMagenta("%s")

	fmt.Printf("%s    %%s = ", HiCyanString("HiCyan"))
	HiCyan("%s")

	fmt.Printf("%s   %%s = ", HiWhiteString("HiWhite"))
	HiWhite("%s")
}

func TestNoFormatString(t *testing.T) {
	tests := []struct {
		f      func(string, ...interface{}) string
		format string
		args   []interface{}
		want   string
	}{
		{BlackString, "%s", nil, "\x1b[30m%s\x1b[0m"},
		{RedString, "%s", nil, "\x1b[31m%s\x1b[0m"},
		{GreenString, "%s", nil, "\x1b[32m%s\x1b[0m"},
		{YellowString, "%s", nil, "\x1b[33m%s\x1b[0m"},
		{BlueString, "%s", nil, "\x1b[34m%s\x1b[0m"},
		{MagentaString, "%s", nil, "\x1b[35m%s\x1b[0m"},
		{CyanString, "%s", nil, "\x1b[36m%s\x1b[0m"},
		{WhiteString, "%s", nil, "\x1b[37m%s\x1b[0m"},
		{HiBlackString, "%s", nil, "\x1b[90m%s\x1b[0m"},
		{HiRedString, "%s", nil, "\x1b[91m%s\x1b[0m"},
		{HiGreenString, "%s", nil, "\x1b[92m%s\x1b[0m"},
		{HiYellowString, "%s", nil, "\x1b[93m%s\x1b[0m"},
		{HiBlueString, "%s", nil, "\x1b[94m%s\x1b[0m"},
		{HiMagentaString, "%s", nil, "\x1b[95m%s\x1b[0m"},
		{HiCyanString, "%s", nil, "\x1b[96m%s\x1b[0m"},
		{HiWhiteString, "%s", nil, "\x1b[97m%s\x1b[0m"},
	}

	for i, test := range tests {
		s := test.f(test.format, test.args...)

		if s != test.want {
			t.Errorf("[%d] want: %q, got: %q", i, test.want, s)
		}
	}
}

func TestColor_Println_Newline(t *testing.T) {
	rb := new(bytes.Buffer)
	Output = rb

	c := New(FgRed)
	c.Println("foo")

	got := readRaw(t, rb)
	want := "\x1b[31mfoo\x1b[0m\n"

	if want != got {
		t.Errorf("Println newline error\n\nwant: %q\n got: %q", want, got)
	}
}

func TestColor_Sprintln_Newline(t *testing.T) {
	c := New(FgRed)

	got := c.Sprintln("foo")
	want := "\x1b[31mfoo\x1b[0m\n"

	if want != got {
		t.Errorf("Println newline error\n\nwant: %q\n got: %q", want, got)
	}
}

func TestColor_Fprintln_Newline(t *testing.T) {
	rb := new(bytes.Buffer)
	c := New(FgRed)
	c.Fprintln(rb, "foo")

	got := readRaw(t, rb)
	want := "\x1b[31mfoo\x1b[0m\n"

	if want != got {
		t.Errorf("Println newline error\n\nwant: %q\n got: %q", want, got)
	}
}

func TestColor_Fprint_ByteCount(t *testing.T) {
	tests := []struct {
		name       string
		setup      func(t *testing.T) *Color
		wantN      int
		wantOutput string
	}{
		{
			name: "enabled single attribute",
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = false
				return New(FgRed)
			},
			wantN:      11,
			wantOutput: "\x1b[31mhi\x1b[0m",
		},
		{
			name: "enabled multiple attributes",
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = false
				return New(FgRed, Bold)
			},
			wantN:      13,
			wantOutput: "\x1b[31;1mhi\x1b[0m",
		},
		{
			name: "disabled NO_COLOR env",
			setup: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "1")
				return New(FgRed)
			},
			wantN:      2,
			wantOutput: "hi",
		},
		{
			name: "disabled global NoColor",
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = true
				return New(FgRed)
			},
			wantN:      2,
			wantOutput: "hi",
		},
		{
			name: "disabled DisableColor",
			setup: func(t *testing.T) *Color {
				c := New(FgRed)
				c.DisableColor()
				return c
			},
			wantN:      2,
			wantOutput: "hi",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.setup(t)
			var buf bytes.Buffer

			n, err := c.Fprint(&buf, "hi")
			if err != nil {
				t.Fatalf("Fprint() unexpected error: %v", err)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if got := buf.String(); got != tt.wantOutput {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.wantOutput)
			}
		})
	}
}

func TestColor_Fprintf_ByteCount(t *testing.T) {
	tests := []struct {
		name       string
		format     string
		args       []interface{}
		setup      func(t *testing.T) *Color
		wantN      int
		wantOutput string
	}{
		{
			name:   "enabled format verbs",
			format: "%s:%d",
			args:   []interface{}{"abc", 7},
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = false
				return New(FgRed)
			},
			wantN:      14,
			wantOutput: "\x1b[31mabc:7\x1b[0m",
		},
		{
			name:   "enabled utf-8 multibyte",
			format: "%s",
			args:   []interface{}{"你好"},
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = false
				return New(FgRed)
			},
			wantN:      15,
			wantOutput: "\x1b[31m你好\x1b[0m",
		},
		{
			name:   "disabled NO_COLOR env",
			format: "%s:%d",
			args:   []interface{}{"abc", 7},
			setup: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "1")
				return New(FgRed)
			},
			wantN:      5,
			wantOutput: "abc:7",
		},
		{
			name:   "disabled global NoColor",
			format: "%s:%d",
			args:   []interface{}{"abc", 7},
			setup: func(t *testing.T) *Color {
				old := NoColor
				t.Cleanup(func() { NoColor = old })
				NoColor = true
				return New(FgRed)
			},
			wantN:      5,
			wantOutput: "abc:7",
		},
		{
			name:   "disabled DisableColor",
			format: "%s:%d",
			args:   []interface{}{"abc", 7},
			setup: func(t *testing.T) *Color {
				c := New(FgRed)
				c.DisableColor()
				return c
			},
			wantN:      5,
			wantOutput: "abc:7",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.setup(t)
			var buf bytes.Buffer

			n, err := c.Fprintf(&buf, tt.format, tt.args...)
			if err != nil {
				t.Fatalf("Fprintf() unexpected error: %v", err)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if got := buf.String(); got != tt.wantOutput {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.wantOutput)
			}
		})
	}
}

// errWriteFail is a sentinel error returned by failingWriter once its
// cumulative byte threshold has been reached.
var errWriteFail = errors.New("write fail")

// failingWriter forwards writes to an internal buffer until it has written
// failAfter total bytes, then it returns errWriteFail. The failure point is
// determined by cumulative bytes rather than the number of Write calls, so the
// tests are robust to how fmt chunks its writes.
type failingWriter struct {
	buf       bytes.Buffer
	failAfter int
	written   int
}

func (fw *failingWriter) Write(p []byte) (int, error) {
	if fw.written >= fw.failAfter {
		return 0, errWriteFail
	}

	limit := len(p)
	if remain := fw.failAfter - fw.written; remain < limit {
		limit = remain
	}

	fw.buf.Write(p[:limit])
	fw.written += limit
	if fw.written >= fw.failAfter {
		return limit, errWriteFail
	}

	return limit, nil
}

func TestColor_Fprint_ErrorPropagation(t *testing.T) {
	tests := []struct {
		name      string
		failAfter int
		wantN     int
		wantOut   string
	}{
		{name: "prefix error", failAfter: 2, wantN: 2, wantOut: "\x1b["},
		{name: "body error", failAfter: 6, wantN: 6, wantOut: "\x1b[31mh"},
		{name: "reset error", failAfter: 9, wantN: 9, wantOut: "\x1b[31mhi\x1b["},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			old := NoColor
			t.Cleanup(func() { NoColor = old })
			NoColor = false

			c := New(FgRed)
			fw := &failingWriter{failAfter: tt.failAfter}

			n, err := c.Fprint(fw, "hi")
			if err != errWriteFail {
				t.Fatalf("Fprint() error = %v, want %v", err, errWriteFail)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.buf.String(); got != tt.wantOut {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.wantOut)
			}
		})
	}
}

func TestColor_Fprintf_ErrorPropagation(t *testing.T) {
	tests := []struct {
		name      string
		failAfter int
		wantN     int
		wantOut   string
	}{
		{name: "prefix error", failAfter: 2, wantN: 2, wantOut: "\x1b["},
		{name: "body error", failAfter: 6, wantN: 6, wantOut: "\x1b[31mh"},
		{name: "reset error", failAfter: 9, wantN: 9, wantOut: "\x1b[31mhi\x1b["},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			old := NoColor
			t.Cleanup(func() { NoColor = old })
			NoColor = false

			c := New(FgRed)
			fw := &failingWriter{failAfter: tt.failAfter}

			n, err := c.Fprintf(fw, "%s", "hi")
			if err != errWriteFail {
				t.Fatalf("Fprintf() error = %v, want %v", err, errWriteFail)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.buf.String(); got != tt.wantOut {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.wantOut)
			}
		})
	}
}

// errFailOnWrite is the sentinel error returned by failOnWriteWriter on the
// configured Write call.
var errFailOnWrite = errors.New("fail on write")

// failOnWriteWriter forwards writes to an internal buffer until the failOn-th
// Write call (1-based). On that call it forwards only the first partial bytes
// of p, records them, and returns errFailOnWrite, dropping the remainder to
// simulate a partial write. All other Write calls are forwarded in full. It
// also counts every Write call it receives so tests can assert that nothing is
// written after the first error. With colors enabled, the first Write is the
// color prefix, the second is the formatted body, and the third is the reset
// sequence; with colors disabled only the single body Write is issued.
type failOnWriteWriter struct {
	buf     bytes.Buffer
	failOn  int // 1-based Write call index at which to fail
	partial int // number of bytes of p forwarded on the failing call
	calls   int // total Write calls received
}

func (w *failOnWriteWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.calls == w.failOn {
		limit := w.partial
		if limit > len(p) {
			limit = len(p)
		}

		w.buf.Write(p[:limit])
		return limit, errFailOnWrite
	}

	w.buf.Write(p)
	return len(p), nil
}

// enabledColorTest returns a color with color output enabled, restoring the
// previous global NoColor value when the test finishes.
func enabledColorTest(t *testing.T) *Color {
	t.Helper()

	old := NoColor
	t.Cleanup(func() { NoColor = old })
	NoColor = false

	return New(FgRed)
}

// disabledColorEnvTest returns a color disabled via the NO_COLOR environment
// variable.
func disabledColorEnvTest(t *testing.T) *Color {
	t.Helper()

	t.Setenv("NO_COLOR", "1")
	return New(FgRed)
}

// disabledColorGlobalTest returns a color disabled via the global NoColor flag.
func disabledColorGlobalTest(t *testing.T) *Color {
	t.Helper()

	old := NoColor
	t.Cleanup(func() { NoColor = old })
	NoColor = true

	return New(FgRed)
}

// disabledColorLocalTest returns a color disabled via DisableColor.
func disabledColorLocalTest(t *testing.T) *Color {
	t.Helper()

	c := New(FgRed)
	c.DisableColor()
	return c
}

func TestColor_Fprint_WriteOrderErrorPropagation(t *testing.T) {
	tests := []struct {
		name    string
		setup   func(t *testing.T) *Color
		failOn  int
		partial int
		wantN   int
		wantOut string
	}{
		{
			name:    "prefix error",
			setup:   enabledColorTest,
			failOn:  1,
			partial: 2,
			wantN:   2,
			wantOut: "\x1b[",
		},
		{
			name:    "body error",
			setup:   enabledColorTest,
			failOn:  2,
			partial: 1,
			wantN:   6,
			wantOut: "\x1b[31mh",
		},
		{
			name:    "reset error",
			setup:   enabledColorTest,
			failOn:  3,
			partial: 2,
			wantN:   9,
			wantOut: "\x1b[31mhi\x1b[",
		},
		{
			name:    "body error disabled NO_COLOR",
			setup:   disabledColorEnvTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
		{
			name:    "body error disabled global NoColor",
			setup:   disabledColorGlobalTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
		{
			name:    "body error disabled DisableColor",
			setup:   disabledColorLocalTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.setup(t)
			fw := &failOnWriteWriter{failOn: tt.failOn, partial: tt.partial}

			n, err := c.Fprint(fw, "hi")
			if err != errFailOnWrite {
				t.Fatalf("Fprint() error = %v, want %v", err, errFailOnWrite)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.buf.String(); got != tt.wantOut {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.wantOut)
			}
			if fw.calls != tt.failOn {
				t.Errorf("underlying writer received %d Write calls, want %d (no writes after first error)", fw.calls, tt.failOn)
			}
		})
	}
}

func TestColor_Fprintf_WriteOrderErrorPropagation(t *testing.T) {
	tests := []struct {
		name    string
		setup   func(t *testing.T) *Color
		failOn  int
		partial int
		wantN   int
		wantOut string
	}{
		{
			name:    "prefix error",
			setup:   enabledColorTest,
			failOn:  1,
			partial: 2,
			wantN:   2,
			wantOut: "\x1b[",
		},
		{
			name:    "body error",
			setup:   enabledColorTest,
			failOn:  2,
			partial: 1,
			wantN:   6,
			wantOut: "\x1b[31mh",
		},
		{
			name:    "reset error",
			setup:   enabledColorTest,
			failOn:  3,
			partial: 2,
			wantN:   9,
			wantOut: "\x1b[31mhi\x1b[",
		},
		{
			name:    "body error disabled NO_COLOR",
			setup:   disabledColorEnvTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
		{
			name:    "body error disabled global NoColor",
			setup:   disabledColorGlobalTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
		{
			name:    "body error disabled DisableColor",
			setup:   disabledColorLocalTest,
			failOn:  1,
			partial: 1,
			wantN:   1,
			wantOut: "h",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.setup(t)
			fw := &failOnWriteWriter{failOn: tt.failOn, partial: tt.partial}

			n, err := c.Fprintf(fw, "%s", "hi")
			if err != errFailOnWrite {
				t.Fatalf("Fprintf() error = %v, want %v", err, errFailOnWrite)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.buf.String(); got != tt.wantOut {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.wantOut)
			}
			if fw.calls != tt.failOn {
				t.Errorf("underlying writer received %d Write calls, want %d (no writes after first error)", fw.calls, tt.failOn)
			}
		})
	}
}

func readRaw(t *testing.T, r io.Reader) string {
	t.Helper()

	out, err := io.ReadAll(r)
	if err != nil {
		t.Fatal(err)
	}

	return string(out)
}

func TestIssue206_1(t *testing.T) {
	// visual test, go test -v .
	// to  see the string with escape codes, use go test -v . > c:\temp\test.txt
	underline := New(Underline).Sprint

	line := fmt.Sprintf("%s %s %s %s", "word1", underline("word2"), "word3", underline("word4"))

	line = CyanString(line)

	fmt.Println(line)

	result := fmt.Sprintf("%v", line)
	const expectedResult = "\x1b[36mword1 \x1b[4mword2\x1b[24m word3 \x1b[4mword4\x1b[24m\x1b[0m"

	if !bytes.Equal([]byte(result), []byte(expectedResult)) {
		t.Errorf("Expecting %v, got '%v'\n", expectedResult, result)
	}
}

func TestIssue206_2(t *testing.T) {
	underline := New(Underline).Sprint
	bold := New(Bold).Sprint

	line := fmt.Sprintf("%s %s", GreenString(underline("underlined regular green")), RedString(bold("bold red")))

	fmt.Println(line)

	result := fmt.Sprintf("%v", line)
	const expectedResult = "\x1b[32m\x1b[4munderlined regular green\x1b[24m\x1b[0m \x1b[31m\x1b[1mbold red\x1b[22m\x1b[0m"

	if !bytes.Equal([]byte(result), []byte(expectedResult)) {
		t.Errorf("Expecting %v, got '%v'\n", expectedResult, result)
	}
}

func TestIssue218(t *testing.T) {
	// Adds a newline to the end of the last string to make sure it isn't trimmed.
	params := []interface{}{"word1", "word2", "word3", "word4\n"}

	c := New(FgCyan)
	c.Println(params...)

	result := c.Sprintln(params...)
	fmt.Println(params...)
	fmt.Print(result)

	const expectedResult = "\x1b[36mword1 word2 word3 word4\n\x1b[0m\n"

	if !bytes.Equal([]byte(result), []byte(expectedResult)) {
		t.Errorf("Sprintln: Expecting %v (%v), got '%v (%v)'\n", expectedResult, []byte(expectedResult), result, []byte(result))
	}

	fn := c.SprintlnFunc()
	result = fn(params...)
	if !bytes.Equal([]byte(result), []byte(expectedResult)) {
		t.Errorf("SprintlnFunc: Expecting %v (%v), got '%v (%v)'\n", expectedResult, []byte(expectedResult), result, []byte(result))
	}

	var buf bytes.Buffer
	c.Fprintln(&buf, params...)
	result = buf.String()
	if !bytes.Equal([]byte(result), []byte(expectedResult)) {
		t.Errorf("Fprintln: Expecting %v (%v), got '%v (%v)'\n", expectedResult, []byte(expectedResult), result, []byte(result))
	}
}

func TestRGB(t *testing.T) {
	tests := []struct {
		r, g, b int
	}{
		{255, 128, 0}, // orange
		{230, 42, 42}, // red
	}

	for i, tt := range tests {
		t.Run(fmt.Sprintf("%d", i), func(t *testing.T) {
			RGB(tt.r, tt.g, tt.b).Println("foreground")
			RGB(tt.r, tt.g, tt.b).AddBgRGB(0, 0, 0).Println("with background")
			BgRGB(tt.r, tt.g, tt.b).Println("background")
			BgRGB(tt.r, tt.g, tt.b).AddRGB(255, 255, 255).Println("with foreground")
		})
	}
}
