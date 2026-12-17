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

func TestFprintByteCount(t *testing.T) {
	tests := []struct {
		name    string
		prepare func(t *testing.T) *Color
		text    string
		wantN   int
		wantOut string
	}{
		{
			name: "enabled single attribute counts prefix and reset",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			text:    "hi",
			wantN:   11, // "\x1b[31m" (5) + "hi" (2) + "\x1b[0m" (4)
			wantOut: "\x1b[31mhi\x1b[0m",
		},
		{
			name: "enabled multiple attributes counts prefix and reset",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				return New(FgRed, Bold)
			},
			text:    "hi",
			wantN:   13, // "\x1b[31;1m" (7) + "hi" (2) + "\x1b[0m" (4)
			wantOut: "\x1b[31;1mhi\x1b[0m",
		},
		{
			name: "disabled global NoColor counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = true
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			text:    "hi",
			wantN:   2,
			wantOut: "hi",
		},
		{
			name: "disabled NO_COLOR env counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "1")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			text:    "hi",
			wantN:   2,
			wantOut: "hi",
		},
		{
			name: "disabled DisableColor counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				c := New(FgRed)
				c.DisableColor()
				return c
			},
			text:    "hi",
			wantN:   2,
			wantOut: "hi",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.prepare(t)

			var buf bytes.Buffer
			n, err := c.Fprint(&buf, tt.text)
			if err != nil {
				t.Fatalf("Fprint() error = %v", err)
			}
			if n != buf.Len() {
				t.Errorf("Fprint() n = %d, but writer received %d bytes", n, buf.Len())
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if got := buf.String(); got != tt.wantOut {
				t.Errorf("Fprint() output = %q, want %q", got, tt.wantOut)
			}
		})
	}
}

func TestFprintfByteCount(t *testing.T) {
	enabled := func(attrs ...Attribute) func(t *testing.T) *Color {
		return func(t *testing.T) *Color {
			t.Setenv("NO_COLOR", "")
			old := NoColor
			NoColor = false
			t.Cleanup(func() { NoColor = old })
			return New(attrs...)
		}
	}

	tests := []struct {
		name    string
		prepare func(t *testing.T) *Color
		format  string
		args    []interface{}
		wantN   int
		wantOut string
	}{
		{
			name:    "enabled simple format counts prefix and reset",
			prepare: enabled(FgRed),
			format:  "%s",
			args:    []interface{}{"hi"},
			wantN:   11, // "\x1b[31m" (5) + "hi" (2) + "\x1b[0m" (4)
			wantOut: "\x1b[31mhi\x1b[0m",
		},
		{
			name:    "enabled multiple arguments counts prefix and reset",
			prepare: enabled(FgRed),
			format:  "%s=%d",
			args:    []interface{}{"hi", 42},
			wantN:   14, // "\x1b[31m" (5) + "hi=42" (5) + "\x1b[0m" (4)
			wantOut: "\x1b[31mhi=42\x1b[0m",
		},
		{
			name:    "enabled width and precision counts formatted bytes",
			prepare: enabled(FgGreen),
			format:  "%8.3f|%-6s|%05d",
			args:    []interface{}{3.14159, "ab", 42},
			wantN:   len("\x1b[32m" + fmt.Sprintf("%8.3f|%-6s|%05d", 3.14159, "ab", 42) + "\x1b[0m"),
			wantOut: "\x1b[32m" + fmt.Sprintf("%8.3f|%-6s|%05d", 3.14159, "ab", 42) + "\x1b[0m",
		},
		{
			name:    "enabled UTF-8 counts bytes not runes",
			prepare: enabled(FgRed),
			format:  "%s",
			args:    []interface{}{"你好"},
			wantN:   15, // "\x1b[31m" (5) + "你好" (6 bytes) + "\x1b[0m" (4)
			wantOut: "\x1b[31m你好\x1b[0m",
		},
		{
			name: "disabled global NoColor counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = true
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			format:  "%s=%d",
			args:    []interface{}{"hi", 42},
			wantN:   len("hi=42"),
			wantOut: "hi=42",
		},
		{
			name: "disabled NO_COLOR env counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "1")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			format:  "%s=%d",
			args:    []interface{}{"hi", 42},
			wantN:   len("hi=42"),
			wantOut: "hi=42",
		},
		{
			name: "disabled DisableColor counts body only",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = old })
				c := New(FgRed)
				c.DisableColor()
				return c
			},
			format:  "%s=%d",
			args:    []interface{}{"hi", 42},
			wantN:   len("hi=42"),
			wantOut: "hi=42",
		},
		{
			name: "disabled UTF-8 counts bytes not runes",
			prepare: func(t *testing.T) *Color {
				t.Setenv("NO_COLOR", "")
				old := NoColor
				NoColor = true
				t.Cleanup(func() { NoColor = old })
				return New(FgRed)
			},
			format:  "%s",
			args:    []interface{}{"你好"},
			wantN:   len("你好"),
			wantOut: "你好",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.prepare(t)

			var buf bytes.Buffer
			n, err := c.Fprintf(&buf, tt.format, tt.args...)
			if err != nil {
				t.Fatalf("Fprintf() error = %v", err)
			}
			if n != buf.Len() {
				t.Errorf("Fprintf() n = %d, but writer received %d bytes", n, buf.Len())
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if got := buf.String(); got != tt.wantOut {
				t.Errorf("Fprintf() output = %q, want %q", got, tt.wantOut)
			}
		})
	}
}

// failWriter is an io.Writer that accepts at most limit bytes in total. A
// Write that would exceed the limit writes only the still-allowed prefix of p
// and returns err, so callers can observe partial writes and the first error.
// It also records the number of Write calls so tests can assert that writing
// stops immediately after the first error.
type failWriter struct {
	buf   bytes.Buffer
	limit int
	err   error
	calls int
}

func (w *failWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.buf.Len() >= w.limit {
		return 0, w.err
	}
	if n := w.limit - w.buf.Len(); len(p) > n {
		w.buf.Write(p[:n])
		return n, w.err
	}
	w.buf.Write(p)
	return len(p), nil
}

func TestFprintWriteError(t *testing.T) {
	old := NoColor
	NoColor = false
	t.Cleanup(func() { NoColor = old })
	t.Setenv("NO_COLOR", "")

	errBoom := errors.New("boom")

	tests := []struct {
		name      string
		limit     int
		text      string
		wantN     int
		wantCalls int
		wantOut   string
	}{
		{
			name:      "prefix fails after partial write",
			limit:     2,
			text:      "hello",
			wantN:     2,
			wantCalls: 1,
			wantOut:   "\x1b[",
		},
		{
			name:      "body fails after partial write",
			limit:     8,
			text:      "hello",
			wantN:     8,
			wantCalls: 2,
			wantOut:   "\x1b[31mhel",
		},
		{
			name:      "reset fails after partial write",
			limit:     9,
			text:      "hi",
			wantN:     9,
			wantCalls: 3,
			wantOut:   "\x1b[31mhi\x1b[",
		},
		{
			name:      "prefix fails with no bytes written",
			limit:     0,
			text:      "hello",
			wantN:     0,
			wantCalls: 1,
			wantOut:   "",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			w := &failWriter{limit: tt.limit, err: errBoom}
			n, err := New(FgRed).Fprint(w, tt.text)
			if err != errBoom {
				t.Fatalf("Fprint() error = %v, want %v", err, errBoom)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if n != w.buf.Len() {
				t.Errorf("Fprint() n = %d, but writer received %d bytes", n, w.buf.Len())
			}
			if w.calls != tt.wantCalls {
				t.Errorf("Fprint() Write calls = %d, want %d", w.calls, tt.wantCalls)
			}
			if got := w.buf.String(); got != tt.wantOut {
				t.Errorf("Fprint() output = %q, want %q", got, tt.wantOut)
			}
		})
	}
}

func TestFprintfWriteError(t *testing.T) {
	old := NoColor
	NoColor = false
	t.Cleanup(func() { NoColor = old })
	t.Setenv("NO_COLOR", "")

	errBoom := errors.New("boom")

	tests := []struct {
		name      string
		limit     int
		format    string
		arg       string
		wantN     int
		wantCalls int
		wantOut   string
	}{
		{
			name:      "prefix fails after partial write",
			limit:     2,
			format:    "%s",
			arg:       "hello",
			wantN:     2,
			wantCalls: 1,
			wantOut:   "\x1b[",
		},
		{
			name:      "body fails after partial write",
			limit:     8,
			format:    "%s",
			arg:       "hello",
			wantN:     8,
			wantCalls: 2,
			wantOut:   "\x1b[31mhel",
		},
		{
			name:      "reset fails after partial write",
			limit:     9,
			format:    "%s",
			arg:       "hi",
			wantN:     9,
			wantCalls: 3,
			wantOut:   "\x1b[31mhi\x1b[",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			w := &failWriter{limit: tt.limit, err: errBoom}
			n, err := New(FgRed).Fprintf(w, tt.format, tt.arg)
			if err != errBoom {
				t.Fatalf("Fprintf() error = %v, want %v", err, errBoom)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if n != w.buf.Len() {
				t.Errorf("Fprintf() n = %d, but writer received %d bytes", n, w.buf.Len())
			}
			if w.calls != tt.wantCalls {
				t.Errorf("Fprintf() Write calls = %d, want %d", w.calls, tt.wantCalls)
			}
			if got := w.buf.String(); got != tt.wantOut {
				t.Errorf("Fprintf() output = %q, want %q", got, tt.wantOut)
			}
		})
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
