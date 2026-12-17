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

func TestColor_Fprint_Bytes_Enabled(t *testing.T) {
	prevNoColor := NoColor
	NoColor = false
	prevEnv, hadEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")
	t.Cleanup(func() {
		NoColor = prevNoColor
		if hadEnv {
			os.Setenv("NO_COLOR", prevEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})

	tests := []struct {
		name  string
		color *Color
		args  []interface{}
		want  string
	}{
		{
			name:  "single attribute",
			color: New(FgRed),
			args:  []interface{}{"hello"},
			want:  "\x1b[31mhello\x1b[0m",
		},
		{
			name:  "multiple attributes",
			color: New(FgRed, Bold),
			args:  []interface{}{"hello"},
			want:  "\x1b[31;1mhello\x1b[0m",
		},
		{
			name:  "non-string operands",
			color: New(FgRed),
			args:  []interface{}{1, 2},
			want:  "\x1b[31m1 2\x1b[0m",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.color.Fprint(&buf, tt.args...)
			if err != nil {
				t.Fatalf("Fprint() error = %v, want nil", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprint() output = %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprint() n = %d, want %d", n, len(tt.want))
			}
			if n != buf.Len() {
				t.Errorf("Fprint() n = %d, want buf.Len() = %d", n, buf.Len())
			}
		})
	}
}

func TestColor_Fprint_Bytes_Disabled(t *testing.T) {
	t.Run("local DisableColor", func(t *testing.T) {
		var buf bytes.Buffer
		c := New(FgRed)
		c.DisableColor()

		n, err := c.Fprint(&buf, "hello")
		if err != nil {
			t.Fatalf("Fprint() error = %v, want nil", err)
		}
		if got := buf.String(); got != "hello" {
			t.Errorf("Fprint() output = %q, want %q", got, "hello")
		}
		if n != len("hello") {
			t.Errorf("Fprint() n = %d, want %d", n, len("hello"))
		}
		if n != buf.Len() {
			t.Errorf("Fprint() n = %d, want buf.Len() = %d", n, buf.Len())
		}
	})

	t.Run("global NoColor", func(t *testing.T) {
		prevNoColor := NoColor
		NoColor = true
		t.Cleanup(func() { NoColor = prevNoColor })

		var buf bytes.Buffer
		c := New(FgRed)

		n, err := c.Fprint(&buf, "hello")
		if err != nil {
			t.Fatalf("Fprint() error = %v, want nil", err)
		}
		if got := buf.String(); got != "hello" {
			t.Errorf("Fprint() output = %q, want %q", got, "hello")
		}
		if n != len("hello") {
			t.Errorf("Fprint() n = %d, want %d", n, len("hello"))
		}
		if n != buf.Len() {
			t.Errorf("Fprint() n = %d, want buf.Len() = %d", n, buf.Len())
		}
	})
}

func TestColor_Fprintf_Bytes_Enabled(t *testing.T) {
	prevNoColor := NoColor
	NoColor = false
	prevEnv, hadEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")
	t.Cleanup(func() {
		NoColor = prevNoColor
		if hadEnv {
			os.Setenv("NO_COLOR", prevEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})

	tests := []struct {
		name   string
		color  *Color
		format string
		args   []interface{}
		want   string
	}{
		{
			name:   "simple format",
			color:  New(FgRed),
			format: "hello %s",
			args:   []interface{}{"world"},
			want:   "\x1b[31mhello world\x1b[0m",
		},
		{
			name:   "complex format",
			color:  New(FgRed),
			format: "%-8s=%04d",
			args:   []interface{}{"x", 7},
			want:   "\x1b[31m" + fmt.Sprintf("%-8s=%04d", "x", 7) + "\x1b[0m",
		},
		{
			name:   "utf-8 multibyte",
			color:  New(FgRed),
			format: "%s",
			args:   []interface{}{"héllo"},
			want:   "\x1b[31mhéllo\x1b[0m",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.color.Fprintf(&buf, tt.format, tt.args...)
			if err != nil {
				t.Fatalf("Fprintf() error = %v, want nil", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprintf() output = %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprintf() n = %d, want %d", n, len(tt.want))
			}
			if n != buf.Len() {
				t.Errorf("Fprintf() n = %d, want buf.Len() = %d", n, buf.Len())
			}
		})
	}
}

func TestColor_Fprintf_Bytes_Disabled(t *testing.T) {
	t.Run("local DisableColor", func(t *testing.T) {
		var buf bytes.Buffer
		c := New(FgRed)
		c.DisableColor()

		n, err := c.Fprintf(&buf, "hi %d", 1)
		if err != nil {
			t.Fatalf("Fprintf() error = %v, want nil", err)
		}
		if got := buf.String(); got != "hi 1" {
			t.Errorf("Fprintf() output = %q, want %q", got, "hi 1")
		}
		if n != len("hi 1") {
			t.Errorf("Fprintf() n = %d, want %d", n, len("hi 1"))
		}
		if n != buf.Len() {
			t.Errorf("Fprintf() n = %d, want buf.Len() = %d", n, buf.Len())
		}
	})

	t.Run("global NoColor", func(t *testing.T) {
		prevNoColor := NoColor
		NoColor = true
		t.Cleanup(func() { NoColor = prevNoColor })

		var buf bytes.Buffer
		c := New(FgRed)

		n, err := c.Fprintf(&buf, "%s", "héllo")
		if err != nil {
			t.Fatalf("Fprintf() error = %v, want nil", err)
		}
		if got := buf.String(); got != "héllo" {
			t.Errorf("Fprintf() output = %q, want %q", got, "héllo")
		}
		if n != len("héllo") {
			t.Errorf("Fprintf() n = %d, want %d", n, len("héllo"))
		}
		if n != buf.Len() {
			t.Errorf("Fprintf() n = %d, want buf.Len() = %d", n, buf.Len())
		}
	})
}

// errSentinel is the error returned by failWriter on the Write call configured
// to fail. Tests assert that this exact error is propagated by Fprint/Fprintf.
var errSentinel = errors.New("sentinel write error")

// failWriter records Write calls and fails the call identified by failAt
// (1-based) with errSentinel after writing partial bytes. Calls before failAt
// succeed in full; writes counts the total number of Write calls received so
// tests can assert that no further segments were written after the error.
type failWriter struct {
	failAt  int // 1-based index of the Write call that fails
	partial int // bytes written by the failing Write before returning the error
	writes  int // total Write calls received
	got     bytes.Buffer
}

func (fw *failWriter) Write(p []byte) (int, error) {
	fw.writes++
	if fw.writes == fw.failAt {
		n := fw.partial
		if n > len(p) {
			n = len(p)
		}
		fw.got.Write(p[:n])
		return n, errSentinel
	}
	fw.got.Write(p)
	return len(p), nil
}

func TestColor_Fprint_ErrorStop(t *testing.T) {
	prevNoColor := NoColor
	NoColor = false
	prevEnv, hadEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")
	t.Cleanup(func() {
		NoColor = prevNoColor
		if hadEnv {
			os.Setenv("NO_COLOR", prevEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})

	tests := []struct {
		name       string
		failAt     int
		partial    int
		wantN      int
		wantGot    string
		wantWrites int
	}{
		{
			name:       "prefix error",
			failAt:     1,
			partial:    0,
			wantN:      0,
			wantGot:    "",
			wantWrites: 1,
		},
		{
			name:       "body error",
			failAt:     2,
			partial:    0,
			wantN:      5,
			wantGot:    "\x1b[31m",
			wantWrites: 2,
		},
		{
			name:       "reset error",
			failAt:     3,
			partial:    0,
			wantN:      10,
			wantGot:    "\x1b[31mhello",
			wantWrites: 3,
		},
		{
			name:       "partial prefix write",
			failAt:     1,
			partial:    2,
			wantN:      2,
			wantGot:    "\x1b[",
			wantWrites: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			fw := &failWriter{failAt: tt.failAt, partial: tt.partial}
			n, err := New(FgRed).Fprint(fw, "hello")
			if err != errSentinel {
				t.Fatalf("Fprint() err = %v, want %v", err, errSentinel)
			}
			if n != tt.wantN {
				t.Errorf("Fprint() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.got.String(); got != tt.wantGot {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.wantGot)
			}
			if fw.writes != tt.wantWrites {
				t.Errorf("Fprint() Write calls = %d, want %d", fw.writes, tt.wantWrites)
			}
		})
	}
}

func TestColor_Fprintf_ErrorStop(t *testing.T) {
	prevNoColor := NoColor
	NoColor = false
	prevEnv, hadEnv := os.LookupEnv("NO_COLOR")
	os.Unsetenv("NO_COLOR")
	t.Cleanup(func() {
		NoColor = prevNoColor
		if hadEnv {
			os.Setenv("NO_COLOR", prevEnv)
		} else {
			os.Unsetenv("NO_COLOR")
		}
	})

	tests := []struct {
		name       string
		failAt     int
		partial    int
		wantN      int
		wantGot    string
		wantWrites int
	}{
		{
			name:       "prefix error",
			failAt:     1,
			partial:    0,
			wantN:      0,
			wantGot:    "",
			wantWrites: 1,
		},
		{
			name:       "body error",
			failAt:     2,
			partial:    0,
			wantN:      5,
			wantGot:    "\x1b[31m",
			wantWrites: 2,
		},
		{
			name:       "reset error",
			failAt:     3,
			partial:    0,
			wantN:      10,
			wantGot:    "\x1b[31mhello",
			wantWrites: 3,
		},
		{
			name:       "partial prefix write",
			failAt:     1,
			partial:    2,
			wantN:      2,
			wantGot:    "\x1b[",
			wantWrites: 1,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			fw := &failWriter{failAt: tt.failAt, partial: tt.partial}
			n, err := New(FgRed).Fprintf(fw, "%s", "hello")
			if err != errSentinel {
				t.Fatalf("Fprintf() err = %v, want %v", err, errSentinel)
			}
			if n != tt.wantN {
				t.Errorf("Fprintf() n = %d, want %d", n, tt.wantN)
			}
			if got := fw.got.String(); got != tt.wantGot {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.wantGot)
			}
			if fw.writes != tt.wantWrites {
				t.Errorf("Fprintf() Write calls = %d, want %d", fw.writes, tt.wantWrites)
			}
		})
	}
}

func TestColor_Fprint_NoColor_ErrorStop(t *testing.T) {
	t.Run("local DisableColor", func(t *testing.T) {
		c := New(FgRed)
		c.DisableColor()

		fw := &failWriter{failAt: 1, partial: 2}
		n, err := c.Fprint(fw, "hello")
		if err != errSentinel {
			t.Fatalf("Fprint() err = %v, want %v", err, errSentinel)
		}
		if n != 2 {
			t.Errorf("Fprint() n = %d, want 2", n)
		}
		if got := fw.got.String(); got != "he" {
			t.Errorf("Fprint() wrote %q, want %q", got, "he")
		}
		if fw.writes != 1 {
			t.Errorf("Fprint() Write calls = %d, want 1", fw.writes)
		}
	})

	t.Run("global NoColor", func(t *testing.T) {
		prevNoColor := NoColor
		NoColor = true
		t.Cleanup(func() { NoColor = prevNoColor })

		fw := &failWriter{failAt: 1, partial: 2}
		n, err := New(FgRed).Fprint(fw, "hello")
		if err != errSentinel {
			t.Fatalf("Fprint() err = %v, want %v", err, errSentinel)
		}
		if n != 2 {
			t.Errorf("Fprint() n = %d, want 2", n)
		}
		if got := fw.got.String(); got != "he" {
			t.Errorf("Fprint() wrote %q, want %q", got, "he")
		}
		if fw.writes != 1 {
			t.Errorf("Fprint() Write calls = %d, want 1", fw.writes)
		}
	})
}

func TestColor_Fprintf_NoColor_ErrorStop(t *testing.T) {
	t.Run("local DisableColor", func(t *testing.T) {
		c := New(FgRed)
		c.DisableColor()

		fw := &failWriter{failAt: 1, partial: 2}
		n, err := c.Fprintf(fw, "%s", "hello")
		if err != errSentinel {
			t.Fatalf("Fprintf() err = %v, want %v", err, errSentinel)
		}
		if n != 2 {
			t.Errorf("Fprintf() n = %d, want 2", n)
		}
		if got := fw.got.String(); got != "he" {
			t.Errorf("Fprintf() wrote %q, want %q", got, "he")
		}
		if fw.writes != 1 {
			t.Errorf("Fprintf() Write calls = %d, want 1", fw.writes)
		}
	})

	t.Run("global NoColor", func(t *testing.T) {
		prevNoColor := NoColor
		NoColor = true
		t.Cleanup(func() { NoColor = prevNoColor })

		fw := &failWriter{failAt: 1, partial: 2}
		n, err := New(FgRed).Fprintf(fw, "%s", "hello")
		if err != errSentinel {
			t.Fatalf("Fprintf() err = %v, want %v", err, errSentinel)
		}
		if n != 2 {
			t.Errorf("Fprintf() n = %d, want 2", n)
		}
		if got := fw.got.String(); got != "he" {
			t.Errorf("Fprintf() wrote %q, want %q", got, "he")
		}
		if fw.writes != 1 {
			t.Errorf("Fprintf() Write calls = %d, want 1", fw.writes)
		}
	})
}
