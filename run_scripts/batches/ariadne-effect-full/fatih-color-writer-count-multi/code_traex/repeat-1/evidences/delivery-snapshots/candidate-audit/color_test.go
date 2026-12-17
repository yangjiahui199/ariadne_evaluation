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

func TestColorWriteCount(t *testing.T) {
	// The methods under test write to Output or a caller-provided writer, and
	// this test mutates the global NoColor/Output state. Preserve and restore
	// them so the test is deterministic and does not interfere with others.
	oldNoColor := NoColor
	oldOutput := Output
	t.Cleanup(func() {
		NoColor = oldNoColor
		Output = oldOutput
	})
	NoColor = false

	// FgRed renders as "\x1b[31m" (5 bytes) and resets with "\x1b[0m" (4 bytes).
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	t.Run("enabled", func(t *testing.T) {
		// Instance-level control keeps this test robust against the NO_COLOR
		// environment variable.
		c := New(FgRed)
		c.EnableColor()

		var buf bytes.Buffer
		n, err := c.Fprint(&buf, "hello")
		if err != nil {
			t.Fatalf("Fprint: %v", err)
		}
		if want := len(prefix) + len("hello") + len(reset); n != want {
			t.Errorf("Fprint n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"hello"+reset {
			t.Errorf("Fprint output = %q, want %q", got, prefix+"hello"+reset)
		}

		buf.Reset()
		n, err = c.Fprintf(&buf, "%d", 123)
		if err != nil {
			t.Fatalf("Fprintf: %v", err)
		}
		if want := len(prefix) + len("123") + len(reset); n != want {
			t.Errorf("Fprintf n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"123"+reset {
			t.Errorf("Fprintf output = %q, want %q", got, prefix+"123"+reset)
		}

		buf.Reset()
		Output = &buf
		n, err = c.Print("hello")
		if err != nil {
			t.Fatalf("Print: %v", err)
		}
		if want := len(prefix) + len("hello") + len(reset); n != want {
			t.Errorf("Print n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"hello"+reset {
			t.Errorf("Print output = %q, want %q", got, prefix+"hello"+reset)
		}

		buf.Reset()
		n, err = c.Printf("%d", 123)
		if err != nil {
			t.Fatalf("Printf: %v", err)
		}
		if want := len(prefix) + len("123") + len(reset); n != want {
			t.Errorf("Printf n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"123"+reset {
			t.Errorf("Printf output = %q, want %q", got, prefix+"123"+reset)
		}
	})

	t.Run("fprintf complex format", func(t *testing.T) {
		c := New(FgRed)
		c.EnableColor()

		tests := []struct {
			format string
			args   []interface{}
		}{
			{"%08.2f", []interface{}{3.14159}},
			{"%-10s", []interface{}{"ab"}},
			{"%#v", []interface{}{[]int{1, 2}}},
			{"%x", []interface{}{255}},
			{"%q", []interface{}{"héllo"}},
		}

		for _, tt := range tests {
			var buf bytes.Buffer
			n, err := c.Fprintf(&buf, tt.format, tt.args...)
			if err != nil {
				t.Fatalf("Fprintf(%q): %v", tt.format, err)
			}
			// fmt.Fprintf counts the formatted body in bytes; the colored
			// writer must add only the prefix and reset byte counts on top.
			body := fmt.Sprintf(tt.format, tt.args...)
			if want := len(prefix) + len(body) + len(reset); n != want {
				t.Errorf("Fprintf(%q) n = %d, want %d", tt.format, n, want)
			}
			if got := buf.String(); got != prefix+body+reset {
				t.Errorf("Fprintf(%q) output = %q, want %q", tt.format, got, prefix+body+reset)
			}
		}
	})

	t.Run("fprintf utf8 bytes not runes", func(t *testing.T) {
		c := New(FgRed)
		c.EnableColor()

		// byteLen is the byte length of the body; runeLen is documented only
		// to make clear that n must track bytes, never runes.
		tests := []struct {
			name    string
			s       string
			byteLen int
			runeLen int
		}{
			{"ascii", "hello", 5, 5},
			{"accent", "héllo", 6, 5},
			{"cjk", "中", 3, 1},
			{"emoji", "😀", 4, 1},
		}

		for _, tt := range tests {
			t.Run(tt.name, func(t *testing.T) {
				var buf bytes.Buffer
				n, err := c.Fprintf(&buf, "%s", tt.s)
				if err != nil {
					t.Fatalf("Fprintf(%q): %v", tt.s, err)
				}
				if want := len(prefix) + tt.byteLen + len(reset); n != want {
					t.Errorf("Fprintf(%q) n = %d, want %d (body %d bytes / %d runes)", tt.s, n, want, tt.byteLen, tt.runeLen)
				}
				if got := buf.String(); got != prefix+tt.s+reset {
					t.Errorf("Fprintf(%q) output = %q, want %q", tt.s, got, prefix+tt.s+reset)
				}
			})
		}
	})

	t.Run("disabled", func(t *testing.T) {
		c := New(FgRed)
		c.DisableColor()

		var buf bytes.Buffer
		n, err := c.Fprint(&buf, "hello")
		if err != nil {
			t.Fatalf("Fprint: %v", err)
		}
		if want := len("hello"); n != want {
			t.Errorf("Fprint n = %d, want %d", n, want)
		}
		if got := buf.String(); got != "hello" {
			t.Errorf("Fprint output = %q, want %q", got, "hello")
		}

		buf.Reset()
		n, err = c.Fprintf(&buf, "%d", 123)
		if err != nil {
			t.Fatalf("Fprintf: %v", err)
		}
		if want := len("123"); n != want {
			t.Errorf("Fprintf n = %d, want %d", n, want)
		}
		if got := buf.String(); got != "123" {
			t.Errorf("Fprintf output = %q, want %q", got, "123")
		}

		buf.Reset()
		Output = &buf
		n, err = c.Print("hello")
		if err != nil {
			t.Fatalf("Print: %v", err)
		}
		if want := len("hello"); n != want {
			t.Errorf("Print n = %d, want %d", n, want)
		}
		if got := buf.String(); got != "hello" {
			t.Errorf("Print output = %q, want %q", got, "hello")
		}

		buf.Reset()
		n, err = c.Printf("%d", 123)
		if err != nil {
			t.Fatalf("Printf: %v", err)
		}
		if want := len("123"); n != want {
			t.Errorf("Printf n = %d, want %d", n, want)
		}
		if got := buf.String(); got != "123" {
			t.Errorf("Printf output = %q, want %q", got, "123")
		}
	})

	t.Run("println regression", func(t *testing.T) {
		c := New(FgRed)
		c.EnableColor()

		var buf bytes.Buffer
		n, err := c.Fprintln(&buf, "foo")
		if err != nil {
			t.Fatalf("Fprintln: %v", err)
		}
		if want := len(prefix) + len("foo") + len(reset) + 1; n != want {
			t.Errorf("Fprintln n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"foo"+reset+"\n" {
			t.Errorf("Fprintln output = %q, want %q", got, prefix+"foo"+reset+"\n")
		}

		buf.Reset()
		Output = &buf
		n, err = c.Println("foo")
		if err != nil {
			t.Fatalf("Println: %v", err)
		}
		if want := len(prefix) + len("foo") + len(reset) + 1; n != want {
			t.Errorf("Println n = %d, want %d", n, want)
		}
		if got := buf.String(); got != prefix+"foo"+reset+"\n" {
			t.Errorf("Println output = %q, want %q", got, prefix+"foo"+reset+"\n")
		}
	})
}

// errWrite is the error injected by failWriter.
var errWrite = errors.New("injected write error")

// failWriter records everything written to it and fails the failAt-th Write
// call (1-indexed), reporting failN bytes as written before returning errWrite.
// A failAt of zero means it never fails.
type failWriter struct {
	buf    bytes.Buffer
	failAt int
	failN  int
	calls  int
}

func (w *failWriter) Write(p []byte) (int, error) {
	w.calls++
	if w.failAt != 0 && w.calls == w.failAt {
		if w.failN > len(p) {
			w.failN = len(p)
		}
		w.buf.Write(p[:w.failN])
		return w.failN, errWrite
	}
	return w.buf.Write(p)
}

func TestColorWriteErrorPropagation(t *testing.T) {
	oldNoColor := NoColor
	t.Cleanup(func() {
		NoColor = oldNoColor
	})
	NoColor = false

	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	// fmt.Fprint and fmt.Fprintf each issue exactly one Write per fragment, so
	// the writer observes the color prefix, body and reset as Write calls 1, 2
	// and 3 respectively. Each entry fails the k-th call after failN bytes.
	tests := []struct {
		name    string
		failAt  int
		failN   int
		wantN   int
		wantOut string
	}{
		{"prefix", 1, 2, 2, prefix[:2]},
		{"body", 2, 3, len(prefix) + 3, prefix + "hel"},
		{"reset", 3, 2, len(prefix) + len("hello") + 2, prefix + "hello" + reset[:2]},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Run("Fprint", func(t *testing.T) {
				c := New(FgRed)
				c.EnableColor()

				w := &failWriter{failAt: tt.failAt, failN: tt.failN}
				n, err := c.Fprint(w, "hello")
				if err != errWrite {
					t.Fatalf("Fprint err = %v, want %v", err, errWrite)
				}
				if n != tt.wantN {
					t.Errorf("Fprint n = %d, want %d", n, tt.wantN)
				}
				if got := w.buf.String(); got != tt.wantOut {
					t.Errorf("Fprint output = %q, want %q", got, tt.wantOut)
				}
			})

			t.Run("Fprintf", func(t *testing.T) {
				c := New(FgRed)
				c.EnableColor()

				w := &failWriter{failAt: tt.failAt, failN: tt.failN}
				n, err := c.Fprintf(w, "%s", "hello")
				if err != errWrite {
					t.Fatalf("Fprintf err = %v, want %v", err, errWrite)
				}
				if n != tt.wantN {
					t.Errorf("Fprintf n = %d, want %d", n, tt.wantN)
				}
				if got := w.buf.String(); got != tt.wantOut {
					t.Errorf("Fprintf output = %q, want %q", got, tt.wantOut)
				}
			})
		})
	}

	t.Run("disabled propagates body error only", func(t *testing.T) {
		c := New(FgRed)
		c.DisableColor()

		// Disabled colors write neither prefix nor reset, so the single Write
		// call is the body itself.
		w := &failWriter{failAt: 1, failN: 3}
		n, err := c.Fprint(w, "hello")
		if err != errWrite {
			t.Fatalf("Fprint err = %v, want %v", err, errWrite)
		}
		if want := 3; n != want {
			t.Errorf("Fprint n = %d, want %d", n, want)
		}
		if got := w.buf.String(); got != "hel" {
			t.Errorf("Fprint output = %q, want %q", got, "hel")
		}
	})
}

// TestFprintFprintfRegression is the automated regression for Color.Fprint and
// Color.Fprintf. It covers both print entry points, both enabled and disabled
// color, and an injected write error at each write stage (color prefix, body,
// reset sequence). It uses only in-memory writers and never skips a path.
func TestFprintFprintfRegression(t *testing.T) {
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
		body   = "hello"
	)

	type printFn func(c *Color, w io.Writer) (int, error)

	entries := []struct {
		name string
		fn   printFn
	}{
		{
			name: "Fprint",
			fn: func(c *Color, w io.Writer) (int, error) {
				return c.Fprint(w, body)
			},
		},
		{
			name: "Fprintf",
			fn: func(c *Color, w io.Writer) (int, error) {
				return c.Fprintf(w, "%s", body)
			},
		},
	}

	for _, e := range entries {
		t.Run(e.name, func(t *testing.T) {
			t.Run("enabled", func(t *testing.T) {
				c := New(FgRed)
				c.EnableColor()

				var buf bytes.Buffer
				n, err := e.fn(c, &buf)
				if err != nil {
					t.Fatalf("err = %v", err)
				}
				if want := len(prefix) + len(body) + len(reset); n != want {
					t.Errorf("n = %d, want %d", n, want)
				}
				if got := buf.String(); got != prefix+body+reset {
					t.Errorf("output = %q, want %q", got, prefix+body+reset)
				}
			})

			t.Run("disabled", func(t *testing.T) {
				c := New(FgRed)
				c.DisableColor()

				var buf bytes.Buffer
				n, err := e.fn(c, &buf)
				if err != nil {
					t.Fatalf("err = %v", err)
				}
				if want := len(body); n != want {
					t.Errorf("n = %d, want %d", n, want)
				}
				if got := buf.String(); got != body {
					t.Errorf("output = %q, want %q", got, body)
				}
			})

			stages := []struct {
				name    string
				failAt  int
				failN   int
				wantN   int
				wantOut string
			}{
				{"prefix", 1, 2, 2, prefix[:2]},
				{"body", 2, 3, len(prefix) + 3, prefix + "hel"},
				{"reset", 3, 2, len(prefix) + len(body) + 2, prefix + body + reset[:2]},
			}

			for _, s := range stages {
				t.Run("error/"+s.name, func(t *testing.T) {
					c := New(FgRed)
					c.EnableColor()

					w := &failWriter{failAt: s.failAt, failN: s.failN}
					n, err := e.fn(c, w)
					if err != errWrite {
						t.Fatalf("err = %v, want %v", err, errWrite)
					}
					if n != s.wantN {
						t.Errorf("n = %d, want %d", n, s.wantN)
					}
					if got := w.buf.String(); got != s.wantOut {
						t.Errorf("output = %q, want %q", got, s.wantOut)
					}
					if w.calls != s.failAt {
						t.Errorf("Write calls = %d, want %d (no writes after the failing stage)", w.calls, s.failAt)
					}
				})
			}

			t.Run("error/disabled", func(t *testing.T) {
				c := New(FgRed)
				c.DisableColor()

				w := &failWriter{failAt: 1, failN: 3}
				n, err := e.fn(c, w)
				if err != errWrite {
					t.Fatalf("err = %v, want %v", err, errWrite)
				}
				if want := 3; n != want {
					t.Errorf("n = %d, want %d", n, want)
				}
				if got := w.buf.String(); got != "hel" {
					t.Errorf("output = %q, want %q", got, "hel")
				}
			})
		})
	}
}
