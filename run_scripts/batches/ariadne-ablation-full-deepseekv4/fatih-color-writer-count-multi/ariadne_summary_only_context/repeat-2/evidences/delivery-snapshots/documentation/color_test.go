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

func TestColor_Fprint_CountsEscapes(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()
	disabled := New(FgRed)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled includes ANSI prefix and reset", c: enabled, want: "\x1b[31mfoo\x1b[0m"},
		{name: "color disabled counts content only", c: disabled, want: "foo"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.c.Fprint(&buf, "foo")
			if err != nil {
				t.Fatalf("Fprint() error = %v", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprint() n = %d, want %d", n, len(tt.want))
			}
		})
	}
}

func TestColor_Fprintf_CountsEscapes(t *testing.T) {
	enabled := New(FgRed)
	enabled.EnableColor()
	disabled := New(FgRed)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled includes ANSI prefix and reset", c: enabled, want: "\x1b[31mfoo bar\x1b[0m"},
		{name: "color disabled counts content only", c: disabled, want: "foo bar"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.c.Fprintf(&buf, "foo %s", "bar")
			if err != nil {
				t.Fatalf("Fprintf() error = %v", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprintf() n = %d, want %d", n, len(tt.want))
			}
		})
	}
}

func TestColor_Print_CountsEscapes(t *testing.T) {
	prevOutput := Output
	prevNoColor := NoColor
	rb := new(bytes.Buffer)
	Output = rb
	NoColor = false
	t.Cleanup(func() {
		Output = prevOutput
		NoColor = prevNoColor
	})

	enabled := New(FgRed)
	enabled.EnableColor()
	disabled := New(FgRed)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled includes ANSI prefix and reset", c: enabled, want: "\x1b[31mfoo\x1b[0m"},
		{name: "color disabled counts content only", c: disabled, want: "foo"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rb.Reset()
			n, err := tt.c.Print("foo")
			if err != nil {
				t.Fatalf("Print() error = %v", err)
			}
			if got := rb.String(); got != tt.want {
				t.Errorf("Print() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Print() n = %d, want %d", n, len(tt.want))
			}
		})
	}
}

func TestColor_Printf_CountsEscapes(t *testing.T) {
	prevOutput := Output
	prevNoColor := NoColor
	rb := new(bytes.Buffer)
	Output = rb
	NoColor = false
	t.Cleanup(func() {
		Output = prevOutput
		NoColor = prevNoColor
	})

	enabled := New(FgRed)
	enabled.EnableColor()
	disabled := New(FgRed)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled includes ANSI prefix and reset", c: enabled, want: "\x1b[31mfoo bar\x1b[0m"},
		{name: "color disabled counts content only", c: disabled, want: "foo bar"},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rb.Reset()
			n, err := tt.c.Printf("foo %s", "bar")
			if err != nil {
				t.Fatalf("Printf() error = %v", err)
			}
			if got := rb.String(); got != tt.want {
				t.Errorf("Printf() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Printf() n = %d, want %d", n, len(tt.want))
			}
		})
	}
}

// assertMultiByte guards UTF-8 test data so the byte-vs-rune distinction is
// actually exercised: if the content has no multi-byte runes the test data is
// wrong and fails loudly.
func assertMultiByte(t *testing.T, content string) {
	t.Helper()
	if len(content) == utf8.RuneCountInString(content) {
		t.Fatalf("test data %q has no multi-byte runes", content)
	}
}

func TestColor_Fprint_CountsBytesUTF8(t *testing.T) {
	args := []interface{}{"héllo 世界 🎨"}
	content := fmt.Sprint(args...)
	assertMultiByte(t, content)

	enabled := New(FgGreen)
	enabled.EnableColor()
	disabled := New(FgGreen)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled counts content and ANSI bytes", c: enabled, want: "\x1b[32m" + content + "\x1b[0m"},
		{name: "color disabled counts content bytes only", c: disabled, want: content},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.c.Fprint(&buf, args...)
			if err != nil {
				t.Fatalf("Fprint() error = %v", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprint() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprint() n = %d, want %d (bytes)", n, len(tt.want))
			}
			if n == utf8.RuneCountInString(content) {
				t.Errorf("Fprint() n = %d equals content rune count; want byte count", n)
			}
		})
	}
}

func TestColor_Fprintf_CountsBytesComplexFormat(t *testing.T) {
	format := "%-8s|%+05d|%.3f|%q|%#x|%t"
	args := []interface{}{"世界", 42, 3.14159, "héllo", 255, true}
	content := fmt.Sprintf(format, args...)

	enabled := New(FgGreen)
	enabled.EnableColor()
	disabled := New(FgGreen)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled wraps fmt.Fprintf output in ANSI sequences", c: enabled, want: "\x1b[32m" + content + "\x1b[0m"},
		{name: "color disabled matches fmt.Fprintf output only", c: disabled, want: content},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.c.Fprintf(&buf, format, args...)
			if err != nil {
				t.Fatalf("Fprintf() error = %v", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprintf() n = %d, want %d (bytes)", n, len(tt.want))
			}
			if n != buf.Len() {
				t.Errorf("Fprintf() n = %d, want %d (bytes written)", n, buf.Len())
			}
		})
	}
}

func TestColor_Fprintf_CountsBytesUTF8(t *testing.T) {
	format := "%s %s %s"
	args := []interface{}{"héllo", "世界", "🎨"}
	content := fmt.Sprintf(format, args...)
	assertMultiByte(t, content)

	enabled := New(FgGreen)
	enabled.EnableColor()
	disabled := New(FgGreen)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled counts content and ANSI bytes", c: enabled, want: "\x1b[32m" + content + "\x1b[0m"},
		{name: "color disabled counts content bytes only", c: disabled, want: content},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var buf bytes.Buffer
			n, err := tt.c.Fprintf(&buf, format, args...)
			if err != nil {
				t.Fatalf("Fprintf() error = %v", err)
			}
			if got := buf.String(); got != tt.want {
				t.Errorf("Fprintf() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Fprintf() n = %d, want %d (bytes)", n, len(tt.want))
			}
			if n == utf8.RuneCountInString(content) {
				t.Errorf("Fprintf() n = %d equals content rune count; want byte count", n)
			}
		})
	}
}

func TestColor_Print_CountsBytesUTF8(t *testing.T) {
	prevOutput := Output
	prevNoColor := NoColor
	rb := new(bytes.Buffer)
	Output = rb
	NoColor = false
	t.Cleanup(func() {
		Output = prevOutput
		NoColor = prevNoColor
	})

	args := []interface{}{"héllo 世界 🎨"}
	content := fmt.Sprint(args...)
	assertMultiByte(t, content)

	enabled := New(FgGreen)
	enabled.EnableColor()
	disabled := New(FgGreen)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled counts content and ANSI bytes", c: enabled, want: "\x1b[32m" + content + "\x1b[0m"},
		{name: "color disabled counts content bytes only", c: disabled, want: content},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rb.Reset()
			n, err := tt.c.Print(args...)
			if err != nil {
				t.Fatalf("Print() error = %v", err)
			}
			if got := rb.String(); got != tt.want {
				t.Errorf("Print() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Print() n = %d, want %d (bytes)", n, len(tt.want))
			}
			if n == utf8.RuneCountInString(content) {
				t.Errorf("Print() n = %d equals content rune count; want byte count", n)
			}
		})
	}
}

func TestColor_Printf_CountsBytesComplexFormat(t *testing.T) {
	prevOutput := Output
	prevNoColor := NoColor
	rb := new(bytes.Buffer)
	Output = rb
	NoColor = false
	t.Cleanup(func() {
		Output = prevOutput
		NoColor = prevNoColor
	})

	format := "%-8s|%+05d|%.3f|%q|%#x|%t"
	args := []interface{}{"世界", 42, 3.14159, "héllo", 255, true}
	content := fmt.Sprintf(format, args...)

	enabled := New(FgGreen)
	enabled.EnableColor()
	disabled := New(FgGreen)
	disabled.DisableColor()

	tests := []struct {
		name string
		c    *Color
		want string
	}{
		{name: "color enabled wraps fmt.Fprintf output in ANSI sequences", c: enabled, want: "\x1b[32m" + content + "\x1b[0m"},
		{name: "color disabled matches fmt.Fprintf output only", c: disabled, want: content},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			rb.Reset()
			n, err := tt.c.Printf(format, args...)
			if err != nil {
				t.Fatalf("Printf() error = %v", err)
			}
			if got := rb.String(); got != tt.want {
				t.Errorf("Printf() wrote %q, want %q", got, tt.want)
			}
			if n != len(tt.want) {
				t.Errorf("Printf() n = %d, want %d (bytes)", n, len(tt.want))
			}
			if n != rb.Len() {
				t.Errorf("Printf() n = %d, want %d (bytes written)", n, rb.Len())
			}
		})
	}
}

// failWriter records written bytes and fails once at the write whose index is
// failWrite (0-based), writing only the first partial bytes before returning
// err. All other writes succeed, which lets tests detect whether a method
// incorrectly continued writing after the first error.
type failWriter struct {
	buf       bytes.Buffer
	failWrite int
	partial   int
	err       error
	writeIdx  int
}

func (w *failWriter) Write(p []byte) (int, error) {
	if w.writeIdx == w.failWrite {
		w.writeIdx++
		if w.partial > len(p) {
			w.partial = len(p)
		}
		n, _ := w.buf.Write(p[:w.partial])
		return n, w.err
	}
	w.writeIdx++
	return w.buf.Write(p)
}

// writeErrWant returns the expected accumulated byte count and written content
// for a write failure at fragment failAt (0=prefix, 1=body, 2=reset) after
// partial bytes of that fragment were written.
func writeErrWant(prefix, reset, body string, failAt, partial int) (int, string) {
	switch failAt {
	case 0:
		return partial, prefix[:partial]
	case 1:
		return len(prefix) + partial, prefix + body[:partial]
	case 2:
		return len(prefix) + len(body) + partial, prefix + body + reset[:partial]
	}
	return 0, ""
}

func TestColor_Fprint_Fprintf_StopOnFirstError(t *testing.T) {
	c := New(FgRed)
	c.EnableColor()

	prefix := c.format()
	reset := unsetSequence()

	prefixErr := errors.New("prefix write error")
	bodyErr := errors.New("body write error")
	resetErr := errors.New("reset write error")

	tests := []struct {
		name    string
		body    string
		failAt  int // 0=prefix, 1=body, 2=reset
		partial int // bytes written by the failing fragment before returning err
		wantErr error
		call    func(w io.Writer) (int, error)
	}{
		{name: "Fprint prefix fails immediately", body: "foo", failAt: 0, partial: 0, wantErr: prefixErr, call: func(w io.Writer) (int, error) { return c.Fprint(w, "foo") }},
		{name: "Fprint prefix fails after 2 bytes", body: "foo", failAt: 0, partial: 2, wantErr: prefixErr, call: func(w io.Writer) (int, error) { return c.Fprint(w, "foo") }},
		{name: "Fprint body fails after 1 byte", body: "foo", failAt: 1, partial: 1, wantErr: bodyErr, call: func(w io.Writer) (int, error) { return c.Fprint(w, "foo") }},
		{name: "Fprint reset fails after 1 byte", body: "foo", failAt: 2, partial: 1, wantErr: resetErr, call: func(w io.Writer) (int, error) { return c.Fprint(w, "foo") }},
		{name: "Fprintf prefix fails immediately", body: "foo bar", failAt: 0, partial: 0, wantErr: prefixErr, call: func(w io.Writer) (int, error) { return c.Fprintf(w, "foo %s", "bar") }},
		{name: "Fprintf prefix fails after 2 bytes", body: "foo bar", failAt: 0, partial: 2, wantErr: prefixErr, call: func(w io.Writer) (int, error) { return c.Fprintf(w, "foo %s", "bar") }},
		{name: "Fprintf body fails after 3 bytes", body: "foo bar", failAt: 1, partial: 3, wantErr: bodyErr, call: func(w io.Writer) (int, error) { return c.Fprintf(w, "foo %s", "bar") }},
		{name: "Fprintf reset fails after 2 bytes", body: "foo bar", failAt: 2, partial: 2, wantErr: resetErr, call: func(w io.Writer) (int, error) { return c.Fprintf(w, "foo %s", "bar") }},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			w := &failWriter{failWrite: tt.failAt, partial: tt.partial, err: tt.wantErr}
			n, err := tt.call(w)
			wantN, wantBuf := writeErrWant(prefix, reset, tt.body, tt.failAt, tt.partial)
			if !errors.Is(err, tt.wantErr) {
				t.Errorf("err = %v, want %v", err, tt.wantErr)
			}
			if n != wantN {
				t.Errorf("n = %d, want %d", n, wantN)
			}
			if got := w.buf.String(); got != wantBuf {
				t.Errorf("wrote %q, want %q", got, wantBuf)
			}
		})
	}
}

func TestColor_Print_Printf_StopOnFirstError(t *testing.T) {
	prevOutput := Output
	prevNoColor := NoColor
	t.Cleanup(func() {
		Output = prevOutput
		NoColor = prevNoColor
	})
	NoColor = false

	c := New(FgRed)
	c.EnableColor()

	prefix := c.format()
	reset := unsetSequence()

	prefixErr := errors.New("prefix write error")
	bodyErr := errors.New("body write error")
	resetErr := errors.New("reset write error")

	tests := []struct {
		name    string
		body    string
		failAt  int // 0=prefix, 1=body, 2=reset
		partial int // bytes written by the failing fragment before returning err
		wantErr error
		call    func() (int, error)
	}{
		{name: "Print prefix fails after 2 bytes", body: "foo", failAt: 0, partial: 2, wantErr: prefixErr, call: func() (int, error) { return c.Print("foo") }},
		{name: "Print body fails after 1 byte", body: "foo", failAt: 1, partial: 1, wantErr: bodyErr, call: func() (int, error) { return c.Print("foo") }},
		{name: "Print reset fails after 1 byte", body: "foo", failAt: 2, partial: 1, wantErr: resetErr, call: func() (int, error) { return c.Print("foo") }},
		{name: "Printf body fails after 3 bytes", body: "foo bar", failAt: 1, partial: 3, wantErr: bodyErr, call: func() (int, error) { return c.Printf("foo %s", "bar") }},
		{name: "Printf reset fails after 2 bytes", body: "foo bar", failAt: 2, partial: 2, wantErr: resetErr, call: func() (int, error) { return c.Printf("foo %s", "bar") }},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			w := &failWriter{failWrite: tt.failAt, partial: tt.partial, err: tt.wantErr}
			Output = w
			n, err := tt.call()
			wantN, wantBuf := writeErrWant(prefix, reset, tt.body, tt.failAt, tt.partial)
			if !errors.Is(err, tt.wantErr) {
				t.Errorf("err = %v, want %v", err, tt.wantErr)
			}
			if n != wantN {
				t.Errorf("n = %d, want %d", n, wantN)
			}
			if got := w.buf.String(); got != wantBuf {
				t.Errorf("wrote %q, want %q", got, wantBuf)
			}
		})
	}
}
