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

	// Clear the NO_COLOR environment variable so New() does not disable the
	// colors under test; it is restored when the test finishes.
	prevNoColorEnv, hadNoColorEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")
	t.Cleanup(func() {
		if hadNoColorEnv {
			os.Setenv("NO_COLOR", prevNoColorEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})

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

// restoreGlobals saves and restores the package-level globals and NO_COLOR
// environment variable so byte-counting tests are not affected by (or leaking
// into) the rest of the test run.
func restoreGlobals(t *testing.T) {
	t.Helper()

	prevNoColor := NoColor
	prevOutput := Output
	prevEnv, hadEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")

	t.Cleanup(func() {
		NoColor = prevNoColor
		Output = prevOutput
		if hadEnv {
			os.Setenv("NO_COLOR", prevEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})
}

func TestColorWriterCount_Enabled(t *testing.T) {
	restoreGlobals(t)
	NoColor = false

	c := New(FgRed)
	const prefix = "\x1b[31m"
	const reset = "\x1b[0m"

	tests := []struct {
		name string
		run  func() (n int, out string, err error)
		want string
	}{
		{
			name: "Fprint single",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				n, err := c.Fprint(&buf, "foo")
				return n, buf.String(), err
			},
			want: prefix + "foo" + reset,
		},
		{
			name: "Fprint multiple args",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				n, err := c.Fprint(&buf, "foo", " ", "bar")
				return n, buf.String(), err
			},
			want: prefix + "foo bar" + reset,
		},
		{
			name: "Fprintf",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				n, err := c.Fprintf(&buf, "%s-%d", "x", 2)
				return n, buf.String(), err
			},
			want: prefix + "x-2" + reset,
		},
		{
			name: "Print",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				Output = &buf
				n, err := c.Print("foo")
				return n, buf.String(), err
			},
			want: prefix + "foo" + reset,
		},
		{
			name: "Printf",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				Output = &buf
				n, err := c.Printf("%d", 42)
				return n, buf.String(), err
			},
			want: prefix + "42" + reset,
		},
		{
			name: "Fprintln",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				n, err := c.Fprintln(&buf, "foo")
				return n, buf.String(), err
			},
			want: prefix + "foo" + reset + "\n",
		},
		{
			name: "Println",
			run: func() (int, string, error) {
				var buf bytes.Buffer
				Output = &buf
				n, err := c.Println("foo")
				return n, buf.String(), err
			},
			want: prefix + "foo" + reset + "\n",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			n, got, err := tt.run()
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if got != tt.want {
				t.Errorf("written bytes = %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("n = %d, want %d", n, len(tt.want))
			}
		})
	}
}

func TestColorWriterCount_Disabled(t *testing.T) {
	restoreGlobals(t)

	tests := []struct {
		name   string
		enable func() *Color
	}{
		{
			name: "global NoColor",
			enable: func() *Color {
				NoColor = true
				return New(FgRed)
			},
		},
		{
			name: "DisableColor",
			enable: func() *Color {
				NoColor = false
				c := New(FgRed)
				c.DisableColor()
				return c
			},
		},
		{
			name: "NO_COLOR env",
			enable: func() *Color {
				NoColor = false
				os.Setenv("NO_COLOR", "1")
				return New(FgRed)
			},
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			c := tt.enable()

			var buf bytes.Buffer
			n, err := c.Fprint(&buf, "foo")
			if err != nil {
				t.Fatalf("Fprint: unexpected error: %v", err)
			}
			if got := buf.String(); got != "foo" {
				t.Errorf("Fprint written bytes = %q, want %q", got, "foo")
			}
			if n != len("foo") {
				t.Errorf("Fprint n = %d, want %d", n, len("foo"))
			}

			buf.Reset()
			n, err = c.Fprintf(&buf, "%s-%d", "x", 2)
			if err != nil {
				t.Fatalf("Fprintf: unexpected error: %v", err)
			}
			if got := buf.String(); got != "x-2" {
				t.Errorf("Fprintf written bytes = %q, want %q", got, "x-2")
			}
			if n != len("x-2") {
				t.Errorf("Fprintf n = %d, want %d", n, len("x-2"))
			}

			buf.Reset()
			Output = &buf
			n, err = c.Print("foo")
			if err != nil {
				t.Fatalf("Print: unexpected error: %v", err)
			}
			if got := buf.String(); got != "foo" {
				t.Errorf("Print written bytes = %q, want %q", got, "foo")
			}
			if n != len("foo") {
				t.Errorf("Print n = %d, want %d", n, len("foo"))
			}

			buf.Reset()
			n, err = c.Printf("%d", 42)
			if err != nil {
				t.Fatalf("Printf: unexpected error: %v", err)
			}
			if got := buf.String(); got != "42" {
				t.Errorf("Printf written bytes = %q, want %q", got, "42")
			}
			if n != len("42") {
				t.Errorf("Printf n = %d, want %d", n, len("42"))
			}
		})
	}
}

// TestColorFprintf_ByteCount verifies that Color.Fprintf reports the actual
// number of bytes written (not the rune count) for complex format verbs and
// UTF-8 multibyte content, and that the formatted output is neither truncated
// nor lost. The expected body is derived from fmt.Sprintf so only the returned
// byte count and the exact written bytes are asserted here.
func TestColorFprintf_ByteCount(t *testing.T) {
	restoreGlobals(t)
	NoColor = false

	c := New(FgRed)
	const prefix = "\x1b[31m"
	const reset = "\x1b[0m"

	tests := []struct {
		name   string
		format string
		args   []interface{}
	}{
		{name: "multibyte utf8", format: "%s", args: []interface{}{"héllo"}},
		{name: "cjk characters", format: "%s: %d", args: []interface{}{"你好", 42}},
		{name: "emoji", format: "%s!", args: []interface{}{"🎉"}},
		{name: "string width precision", format: "%5.3s", args: []interface{}{"héllo"}},
		{name: "float precision", format: "%.2f", args: []interface{}{3.14159}},
		{name: "signed width padding", format: "%+05d", args: []interface{}{42}},
		{name: "positional arguments", format: "%[2]s %[1]d", args: []interface{}{7, "café"}},
		{name: "quoted string", format: "%q", args: []interface{}{"héllo\n"}},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := c.Fprintf(&buf, tt.format, tt.args...)
			if err != nil {
				t.Fatalf("Fprintf: unexpected error: %v", err)
			}

			body := fmt.Sprintf(tt.format, tt.args...)
			want := prefix + body + reset

			if got := buf.String(); got != want {
				t.Errorf("written content = %q, want %q", got, want)
			}
			if n != len(want) {
				t.Errorf("n = %d bytes, want %d bytes (body = %q, %d bytes / %d runes)",
					n, len(want), body, len(body), len([]rune(body)))
			}
		})
	}
}

// TestColorFprintf_ByteCount_Disabled verifies that the no-color path keeps
// UTF-8 multibyte content intact and reports the byte count of the body only.
func TestColorFprintf_ByteCount_Disabled(t *testing.T) {
	restoreGlobals(t)
	NoColor = true

	c := New(FgRed)

	var buf bytes.Buffer
	n, err := c.Fprintf(&buf, "%s: %d", "你好", 42)
	if err != nil {
		t.Fatalf("Fprintf: unexpected error: %v", err)
	}

	want := "你好: 42"
	if got := buf.String(); got != want {
		t.Errorf("written content = %q, want %q", got, want)
	}
	if n != len(want) {
		t.Errorf("n = %d bytes, want %d bytes (body = %q, %d bytes / %d runes)",
			n, len(want), want, len(want), len([]rune(want)))
	}
}

// errTestWrite is the sentinel error returned by failWriter on a failing Write.
var errTestWrite = errors.New("test write error")

// failWriter records every byte it receives and fails on the failOn-th Write
// call (1-based) after writing failAt bytes of that call. failOn == 0 disables
// failure so the writer always succeeds.
type failWriter struct {
	buf    bytes.Buffer
	failOn int
	failAt int
	calls  int
}

func (w *failWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.failOn != 0 && w.calls == w.failOn {
		if w.failAt > len(p) {
			w.failAt = len(p)
		}
		w.buf.Write(p[:w.failAt])
		return w.failAt, errTestWrite
	}
	w.buf.Write(p)
	return len(p), nil
}

// TestColorWriter_ErrorPropagation verifies that when the SGR prefix, the body,
// or the reset sequence fails to write, the first error is propagated, the
// returned n is the accumulated number of bytes actually written (including the
// partial bytes of the failing segment), and no further segments are written.
func TestColorWriter_ErrorPropagation(t *testing.T) {
	restoreGlobals(t)
	NoColor = false

	c := New(FgRed)
	const prefix = "\x1b[31m" // 5 bytes
	const reset = "\x1b[0m"   // 4 bytes

	tests := []struct {
		name      string
		failOn    int // 1 = prefix, 2 = body, 3 = reset
		failAt    int
		run       func(w *failWriter) (int, error)
		wantN     int
		want      string
		wantCalls int
	}{
		{
			name:   "Fprint prefix partial failure",
			failOn: 1, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 2, want: "\x1b[", wantCalls: 1,
		},
		{
			name:   "Fprint prefix full failure",
			failOn: 1, failAt: 0,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 0, want: "", wantCalls: 1,
		},
		{
			name:   "Fprint body failure",
			failOn: 2, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 6, want: prefix + "f", wantCalls: 2,
		},
		{
			name:   "Fprint reset failure",
			failOn: 3, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 10, want: prefix + "foo" + "\x1b[", wantCalls: 3,
		},
		{
			name:   "Fprintf body failure",
			failOn: 2, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 6, want: prefix + "x", wantCalls: 2,
		},
		{
			name:   "Fprintf reset failure",
			failOn: 3, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 10, want: prefix + "x-2" + "\x1b[", wantCalls: 3,
		},
		{
			name:   "Print prefix partial failure",
			failOn: 1, failAt: 2,
			run: func(w *failWriter) (int, error) {
				Output = w
				return c.Print("foo")
			},
			wantN: 2, want: "\x1b[", wantCalls: 1,
		},
		{
			name:   "Print body failure",
			failOn: 2, failAt: 1,
			run: func(w *failWriter) (int, error) {
				Output = w
				return c.Print("foo")
			},
			wantN: 6, want: prefix + "f", wantCalls: 2,
		},
		{
			name:   "Print reset failure",
			failOn: 3, failAt: 2,
			run: func(w *failWriter) (int, error) {
				Output = w
				return c.Print("foo")
			},
			wantN: 10, want: prefix + "foo" + "\x1b[", wantCalls: 3,
		},
		{
			name:   "Printf body failure",
			failOn: 2, failAt: 1,
			run: func(w *failWriter) (int, error) {
				Output = w
				return c.Printf("%d", 42)
			},
			wantN: 6, want: prefix + "4", wantCalls: 2,
		},
		{
			name:   "Printf reset failure",
			failOn: 3, failAt: 2,
			run: func(w *failWriter) (int, error) {
				Output = w
				return c.Printf("%d", 42)
			},
			wantN: 9, want: prefix + "42" + "\x1b[", wantCalls: 3,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			w := &failWriter{failOn: tt.failOn, failAt: tt.failAt}
			n, err := tt.run(w)
			if err != errTestWrite {
				t.Fatalf("err = %v, want %v", err, errTestWrite)
			}
			if n != tt.wantN {
				t.Errorf("n = %d, want %d", n, tt.wantN)
			}
			if got := w.buf.String(); got != tt.want {
				t.Errorf("written bytes = %q, want %q", got, tt.want)
			}
			if w.calls != tt.wantCalls {
				t.Errorf("Write calls = %d, want %d (no write after failed segment)", w.calls, tt.wantCalls)
			}
		})
	}
}

// TestColorFprintFprintf_ErrorPropagation covers the Fprint/Fprintf regression
// matrix: both entry points, color enabled and disabled, and a write failure at
// every stage. With colors enabled the stages are prefix, body and reset; with
// colors disabled only the body is written. Each case asserts that the first
// error is propagated, that n equals the accumulated number of bytes actually
// written (including the failing segment's partial bytes), and that no further
// segment reaches the writer after the failing one.
func TestColorFprintFprintf_ErrorPropagation(t *testing.T) {
	restoreGlobals(t)

	c := New(FgRed)
	const prefix = "\x1b[31m" // 5 bytes
	const reset = "\x1b[0m"   // 4 bytes

	tests := []struct {
		name      string
		noColor   bool
		failOn    int // enabled: 1=prefix, 2=body, 3=reset; disabled: 1=body
		failAt    int
		run       func(w *failWriter) (int, error)
		wantN     int
		want      string
		wantCalls int
	}{
		{
			name:    "Fprint enabled prefix failure",
			noColor: false, failOn: 1, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 2, want: "\x1b[", wantCalls: 1,
		},
		{
			name:    "Fprint enabled body failure",
			noColor: false, failOn: 2, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 6, want: prefix + "f", wantCalls: 2,
		},
		{
			name:    "Fprint enabled reset failure",
			noColor: false, failOn: 3, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 10, want: prefix + "foo" + "\x1b[", wantCalls: 3,
		},
		{
			name:    "Fprintf enabled prefix failure",
			noColor: false, failOn: 1, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 2, want: "\x1b[", wantCalls: 1,
		},
		{
			name:    "Fprintf enabled body failure",
			noColor: false, failOn: 2, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 6, want: prefix + "x", wantCalls: 2,
		},
		{
			name:    "Fprintf enabled reset failure",
			noColor: false, failOn: 3, failAt: 2,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 10, want: prefix + "x-2" + "\x1b[", wantCalls: 3,
		},
		{
			name:    "Fprint disabled body failure",
			noColor: true, failOn: 1, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprint(w, "foo") },
			wantN: 1, want: "f", wantCalls: 1,
		},
		{
			name:    "Fprintf disabled body failure",
			noColor: true, failOn: 1, failAt: 1,
			run:   func(w *failWriter) (int, error) { return c.Fprintf(w, "%s-%d", "x", 2) },
			wantN: 1, want: "x", wantCalls: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			NoColor = tt.noColor
			w := &failWriter{failOn: tt.failOn, failAt: tt.failAt}
			n, err := tt.run(w)
			if err != errTestWrite {
				t.Fatalf("err = %v, want %v", err, errTestWrite)
			}
			if n != tt.wantN {
				t.Errorf("n = %d, want %d", n, tt.wantN)
			}
			if got := w.buf.String(); got != tt.want {
				t.Errorf("written bytes = %q, want %q", got, tt.want)
			}
			if w.calls != tt.wantCalls {
				t.Errorf("Write calls = %d, want %d (no write after failed segment)", w.calls, tt.wantCalls)
			}
		})
	}
}
