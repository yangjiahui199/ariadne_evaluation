package color

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"testing"
	"unicode/utf8"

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

func TestColor_Fprint_BytesCount(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()

	enabledMulti := New(FgRed, Bold)
	enabledMulti.EnableColor()

	disabledLocal := New(FgRed)
	disabledLocal.DisableColor()

	disabledGlobal := New(FgRed)

	tests := []struct {
		name    string
		color   *Color
		args    []interface{}
		noColor bool
		want    string
	}{
		{
			name:    "enabled counts prefix and reset",
			color:   enabled,
			args:    []interface{}{"hello"},
			noColor: false,
			want:    "\x1b[31mhello\x1b[0m",
		},
		{
			name:    "enabled multiple attributes and operands",
			color:   enabledMulti,
			args:    []interface{}{"a", 1, "b"},
			noColor: false,
			want:    "\x1b[31;1ma1b\x1b[0m",
		},
		{
			name:    "disabled via DisableColor counts body only",
			color:   disabledLocal,
			args:    []interface{}{"hello"},
			noColor: false,
			want:    "hello",
		},
		{
			name:    "disabled via global NoColor counts body only",
			color:   disabledGlobal,
			args:    []interface{}{"hello"},
			noColor: true,
			want:    "hello",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			oldNoColor := NoColor
			NoColor = tt.noColor
			t.Cleanup(func() { NoColor = oldNoColor })

			var buf bytes.Buffer
			n, err := tt.color.Fprint(&buf, tt.args...)

			if err != nil {
				t.Fatalf("Fprint() err = %v, want nil", err)
			}
			if n != len(tt.want) {
				t.Errorf("Fprint() n = %d, want %d", n, len(tt.want))
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.want)
			}
		})
	}
}

func TestColor_Fprintf_BytesCount(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()

	enabledMulti := New(FgRed, Bold)
	enabledMulti.EnableColor()

	disabledLocal := New(FgRed)
	disabledLocal.DisableColor()

	disabledGlobal := New(FgRed)

	tests := []struct {
		name       string
		color      *Color
		format     string
		args       []interface{}
		noColor    bool
		checkRunes bool
	}{
		{
			name:    "enabled counts prefix and reset",
			color:   enabled,
			format:  "hello %s",
			args:    []interface{}{"world"},
			noColor: false,
		},
		{
			name:    "enabled complex format with width and precision",
			color:   enabledMulti,
			format:  "%05.2f %d %s",
			args:    []interface{}{3.14159, 42, "abc"},
			noColor: false,
		},
		{
			name:       "enabled utf8 multibyte counts bytes not runes",
			color:      enabled,
			format:     "prefix %s suffix",
			args:       []interface{}{"héllo 世界"},
			noColor:    false,
			checkRunes: true,
		},
		{
			name:    "disabled via DisableColor counts body only",
			color:   disabledLocal,
			format:  "hello %s",
			args:    []interface{}{"world"},
			noColor: false,
		},
		{
			name:    "disabled via global NoColor counts body only",
			color:   disabledGlobal,
			format:  "hello %s",
			args:    []interface{}{"world"},
			noColor: true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			oldNoColor := NoColor
			NoColor = tt.noColor
			t.Cleanup(func() { NoColor = oldNoColor })

			body := fmt.Sprintf(tt.format, tt.args...)
			want := body
			if !tt.color.isNoColorSet() {
				want = tt.color.format() + body + "\x1b[0m"
			}

			var buf bytes.Buffer
			n, err := tt.color.Fprintf(&buf, tt.format, tt.args...)

			if err != nil {
				t.Fatalf("Fprintf() err = %v, want nil", err)
			}
			if n != len(want) {
				t.Errorf("Fprintf() n = %d, want %d", n, len(want))
			}
			if got := buf.String(); got != want {
				t.Errorf("Fprintf() wrote %q, want %q", got, want)
			}
			if tt.checkRunes && utf8.RuneCountInString(want) == len(want) {
				t.Errorf("Fprintf() n = %d equals rune count; expected byte count for multibyte content", n)
			}
		})
	}
}

// failWriter records everything written to it and can be configured to fail a
// single Write call with a partial byte count and an error. It is used to
// assert that Fprint and Fprintf propagate the first write error and stop
// writing subsequent segments.
type failWriter struct {
	buf     bytes.Buffer
	writes  int
	failOn  int // 1-based index of the Write call to fail; 0 means never fail
	failN   int // number of bytes to report as written on the failing Write
	failErr error
}

func (fw *failWriter) Write(p []byte) (int, error) {
	fw.writes++
	if fw.failOn != 0 && fw.writes == fw.failOn {
		n := fw.failN
		if n < 0 {
			n = 0
		}
		if n > len(p) {
			n = len(p)
		}
		fw.buf.Write(p[:n])
		return n, fw.failErr
	}

	fw.buf.Write(p)
	return len(p), nil
}

func TestColor_Fprint_WriteError(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()

	disabled := New(FgRed)
	disabled.DisableColor()

	prefix := "\x1b[31m"
	reset := "\x1b[0m"
	body := "hello"

	errPrefix := errors.New("prefix write error")
	errBody := errors.New("body write error")
	errReset := errors.New("reset write error")

	tests := []struct {
		name       string
		color      *Color
		args       []interface{}
		failOn     int
		failN      int
		wantN      int
		wantWrites int
		want       string
		wantErr    error
	}{
		{
			name:       "prefix error stops before body and reset",
			color:      enabled,
			args:       []interface{}{body},
			failOn:     1,
			failN:      2,
			wantN:      2,
			wantWrites: 1,
			want:       prefix[:2],
			wantErr:    errPrefix,
		},
		{
			name:       "body error stops before reset",
			color:      enabled,
			args:       []interface{}{body},
			failOn:     2,
			failN:      3,
			wantN:      len(prefix) + 3,
			wantWrites: 2,
			want:       prefix + body[:3],
			wantErr:    errBody,
		},
		{
			name:       "reset error counts prefix and body",
			color:      enabled,
			args:       []interface{}{body},
			failOn:     3,
			failN:      1,
			wantN:      len(prefix) + len(body) + 1,
			wantWrites: 3,
			want:       prefix + body + reset[:1],
			wantErr:    errReset,
		},
		{
			name:       "disabled body error propagates",
			color:      disabled,
			args:       []interface{}{body},
			failOn:     1,
			failN:      3,
			wantN:      3,
			wantWrites: 1,
			want:       body[:3],
			wantErr:    errBody,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			fw := &failWriter{failOn: tt.failOn, failN: tt.failN, failErr: tt.wantErr}

			n, err := tt.color.Fprint(fw, tt.args...)

			if !errors.Is(err, tt.wantErr) {
				t.Errorf("Fprint() err = %v, want %v", err, tt.wantErr)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if fw.writes != tt.wantWrites {
				t.Errorf("Fprint() wrote %d segment(s), want %d", fw.writes, tt.wantWrites)
			}
			if got := fw.buf.String(); got != tt.want {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.want)
			}
		})
	}
}

func TestColor_Fprintf_WriteError(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()

	disabled := New(FgRed)
	disabled.DisableColor()

	prefix := "\x1b[31m"
	reset := "\x1b[0m"
	format := "hello %s"
	arg := "world"
	body := fmt.Sprintf(format, arg)

	errPrefix := errors.New("prefix write error")
	errBody := errors.New("body write error")
	errReset := errors.New("reset write error")

	tests := []struct {
		name       string
		color      *Color
		format     string
		args       []interface{}
		failOn     int
		failN      int
		wantN      int
		wantWrites int
		want       string
		wantErr    error
	}{
		{
			name:       "prefix error stops before body and reset",
			color:      enabled,
			format:     format,
			args:       []interface{}{arg},
			failOn:     1,
			failN:      2,
			wantN:      2,
			wantWrites: 1,
			want:       prefix[:2],
			wantErr:    errPrefix,
		},
		{
			name:       "body error stops before reset",
			color:      enabled,
			format:     format,
			args:       []interface{}{arg},
			failOn:     2,
			failN:      3,
			wantN:      len(prefix) + 3,
			wantWrites: 2,
			want:       prefix + body[:3],
			wantErr:    errBody,
		},
		{
			name:       "reset error counts prefix and body",
			color:      enabled,
			format:     format,
			args:       []interface{}{arg},
			failOn:     3,
			failN:      1,
			wantN:      len(prefix) + len(body) + 1,
			wantWrites: 3,
			want:       prefix + body + reset[:1],
			wantErr:    errReset,
		},
		{
			name:       "disabled body error propagates",
			color:      disabled,
			format:     format,
			args:       []interface{}{arg},
			failOn:     1,
			failN:      3,
			wantN:      3,
			wantWrites: 1,
			want:       body[:3],
			wantErr:    errBody,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			fw := &failWriter{failOn: tt.failOn, failN: tt.failN, failErr: tt.wantErr}

			n, err := tt.color.Fprintf(fw, tt.format, tt.args...)

			if !errors.Is(err, tt.wantErr) {
				t.Errorf("Fprintf() err = %v, want %v", err, tt.wantErr)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if fw.writes != tt.wantWrites {
				t.Errorf("Fprintf() wrote %d segment(s), want %d", fw.writes, tt.wantWrites)
			}
			if got := fw.buf.String(); got != tt.want {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.want)
			}
		})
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
