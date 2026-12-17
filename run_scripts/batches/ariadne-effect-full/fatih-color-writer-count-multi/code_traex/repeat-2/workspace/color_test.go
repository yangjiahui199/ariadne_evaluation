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

func TestColorWriterN(t *testing.T) {
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	type method struct {
		name string
		body string
		run  func(c *Color, w io.Writer) (int, error)
	}

	methods := []method{
		{
			name: "Fprint",
			body: "hello",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprint(w, "hello")
			},
		},
		{
			name: "Fprintf",
			body: "hi-7",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprintf(w, "%s-%d", "hi", 7)
			},
		},
		{
			name: "Print",
			body: "hello",
			run: func(c *Color, w io.Writer) (int, error) {
				old := Output
				Output = w
				defer func() { Output = old }()
				return c.Print("hello")
			},
		},
		{
			name: "Printf",
			body: "hi-7",
			run: func(c *Color, w io.Writer) (int, error) {
				old := Output
				Output = w
				defer func() { Output = old }()
				return c.Printf("%s-%d", "hi", 7)
			},
		},
	}

	for _, enabled := range []bool{true, false} {
		state := "color-enabled"
		if !enabled {
			state = "color-disabled"
		}

		t.Run(state, func(t *testing.T) {
			oldNoColor := NoColor
			if enabled {
				NoColor = false
			}
			t.Cleanup(func() { NoColor = oldNoColor })

			for _, m := range methods {
				t.Run(m.name, func(t *testing.T) {
					var buf bytes.Buffer
					c := New(FgRed)
					if !enabled {
						c.DisableColor()
					}

					n, err := m.run(c, &buf)
					if err != nil {
						t.Fatalf("%s returned error: %v", m.name, err)
					}

					wantOut := m.body
					if enabled {
						wantOut = prefix + m.body + reset
					}

					if got := buf.String(); got != wantOut {
						t.Errorf("%s wrote %q, want %q", m.name, got, wantOut)
					}
					if n != len(wantOut) {
						t.Errorf("%s n = %d, want %d", m.name, n, len(wantOut))
					}
				})
			}
		})
	}
}

func TestColorFprintfByteCount(t *testing.T) {
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	tests := []struct {
		name   string
		format string
		args   []interface{}
	}{
		{
			name:   "complex format",
			format: "%s-%d-%05d-%.2f-%q-%x-%v",
			args:   []interface{}{"hello", 7, 42, 3.14159, "world", 255, []int{1, 2, 3}},
		},
		{
			name:   "utf8 multibyte",
			format: "%s-%s",
			args:   []interface{}{"世界", "😀"},
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			body := fmt.Sprintf(tt.format, tt.args...)

			for _, enabled := range []bool{true, false} {
				state := "color-enabled"
				if !enabled {
					state = "color-disabled"
				}

				t.Run(state, func(t *testing.T) {
					oldNoColor := NoColor
					if enabled {
						NoColor = false
					}
					t.Cleanup(func() { NoColor = oldNoColor })

					var buf bytes.Buffer
					c := New(FgRed)
					if !enabled {
						c.DisableColor()
					}

					n, err := c.Fprintf(&buf, tt.format, tt.args...)
					if err != nil {
						t.Fatalf("Fprintf returned error: %v", err)
					}

					wantOut := body
					if enabled {
						wantOut = prefix + body + reset
					}

					if got := buf.String(); got != wantOut {
						t.Errorf("Fprintf wrote %q, want %q", got, wantOut)
					}
					if n != len(wantOut) {
						t.Errorf("Fprintf n = %d bytes, want %d bytes (rune count = %d)", n, len(wantOut), len([]rune(body)))
					}
				})
			}
		})
	}
}

// errFail is the sentinel error returned by failingWriter once it has
// accepted failAt bytes.
var errFail = errors.New("failing writer error")

// failingWriter accepts at most failAt bytes and then fails, reporting the
// number of bytes written by the failing write (which may be a partial write).
type failingWriter struct {
	buf    bytes.Buffer
	failAt int
}

func (w *failingWriter) Write(p []byte) (int, error) {
	if w.buf.Len() >= w.failAt {
		return 0, errFail
	}

	n := w.failAt - w.buf.Len()
	if n > len(p) {
		n = len(p)
	}
	w.buf.Write(p[:n])

	if n < len(p) {
		return n, errFail
	}
	return n, nil
}

func TestColorWriterErrorPropagation(t *testing.T) {
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	type method struct {
		name string
		body string
		run  func(c *Color, w io.Writer) (int, error)
	}

	methods := []method{
		{
			name: "Fprint",
			body: "hello",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprint(w, "hello")
			},
		},
		{
			name: "Fprintf",
			body: "hi-7",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprintf(w, "%s-%d", "hi", 7)
			},
		},
		{
			name: "Print",
			body: "hello",
			run: func(c *Color, w io.Writer) (int, error) {
				old := Output
				Output = w
				defer func() { Output = old }()
				return c.Print("hello")
			},
		},
		{
			name: "Printf",
			body: "hi-7",
			run: func(c *Color, w io.Writer) (int, error) {
				old := Output
				Output = w
				defer func() { Output = old }()
				return c.Printf("%s-%d", "hi", 7)
			},
		},
	}

	for _, m := range methods {
		t.Run(m.name, func(t *testing.T) {
			scenarios := []struct {
				name    string
				noColor bool
				failAt  int
				wantN   int
				wantOut string
			}{
				{
					name:    "prefix error",
					failAt:  2,
					wantN:   2,
					wantOut: prefix[:2],
				},
				{
					name:    "body error",
					failAt:  len(prefix) + 2,
					wantN:   len(prefix) + 2,
					wantOut: prefix + m.body[:2],
				},
				{
					name:    "reset error",
					failAt:  len(prefix) + len(m.body) + 2,
					wantN:   len(prefix) + len(m.body) + 2,
					wantOut: prefix + m.body + reset[:2],
				},
				{
					name:    "nocolor body error",
					noColor: true,
					failAt:  2,
					wantN:   2,
					wantOut: m.body[:2],
				},
			}

			for _, sc := range scenarios {
				t.Run(sc.name, func(t *testing.T) {
					oldNoColor := NoColor
					NoColor = false
					t.Cleanup(func() { NoColor = oldNoColor })

					w := &failingWriter{failAt: sc.failAt}
					c := New(FgRed)
					if sc.noColor {
						c.DisableColor()
					}

					n, err := m.run(c, w)
					if err != errFail {
						t.Fatalf("%s returned error %v, want %v", m.name, err, errFail)
					}
					if n != sc.wantN {
						t.Errorf("%s n = %d, want %d", m.name, n, sc.wantN)
					}
					if got := w.buf.String(); got != sc.wantOut {
						t.Errorf("%s wrote %q, want %q", m.name, got, sc.wantOut)
					}
				})
			}
		})
	}
}

// TestColorFprintFprintfRegression is the automated regression for the
// Fprint/Fprintf writer entry points. It is a plain Test* function with no
// skip/short/build-tag gating, so it is discovered and run by:
//
//	env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
//
// It covers the two print entry points (Fprint/Fprintf) x {color enabled,
// color disabled} x {prefix, body, reset} write-stage errors using only
// in-memory doubles (bytes.Buffer and failingWriter).
func TestColorFprintFprintfRegression(t *testing.T) {
	const (
		prefix = "\x1b[31m"
		reset  = "\x1b[0m"
	)

	type entrypoint struct {
		name string
		body string
		run  func(c *Color, w io.Writer) (int, error)
	}

	entrypoints := []entrypoint{
		{
			name: "Fprint",
			body: "hello",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprint(w, "hello")
			},
		},
		{
			name: "Fprintf",
			body: "hi-7",
			run: func(c *Color, w io.Writer) (int, error) {
				return c.Fprintf(w, "%s-%d", "hi", 7)
			},
		},
	}

	for _, ep := range entrypoints {
		ep := ep
		t.Run(ep.name, func(t *testing.T) {
			t.Run("color enabled writes prefix body reset and counts bytes", func(t *testing.T) {
				oldNoColor := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = oldNoColor })

				var buf bytes.Buffer
				n, err := ep.run(New(FgRed), &buf)
				if err != nil {
					t.Fatalf("%s returned error: %v", ep.name, err)
				}

				want := prefix + ep.body + reset
				if got := buf.String(); got != want {
					t.Errorf("%s wrote %q, want %q", ep.name, got, want)
				}
				if n != len(want) {
					t.Errorf("%s n = %d, want %d", ep.name, n, len(want))
				}
			})

			t.Run("color disabled writes body only and counts bytes", func(t *testing.T) {
				oldNoColor := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = oldNoColor })

				var buf bytes.Buffer
				c := New(FgRed)
				c.DisableColor()
				n, err := ep.run(c, &buf)
				if err != nil {
					t.Fatalf("%s returned error: %v", ep.name, err)
				}

				if got := buf.String(); got != ep.body {
					t.Errorf("%s wrote %q, want %q", ep.name, got, ep.body)
				}
				if n != len(ep.body) {
					t.Errorf("%s n = %d, want %d", ep.name, n, len(ep.body))
				}
			})

			stageErrors := []struct {
				name    string
				failAt  int
				wantN   int
				wantOut string
			}{
				{
					name:    "prefix error",
					failAt:  2,
					wantN:   2,
					wantOut: prefix[:2],
				},
				{
					name:    "body error",
					failAt:  len(prefix) + 2,
					wantN:   len(prefix) + 2,
					wantOut: prefix + ep.body[:2],
				},
				{
					name:    "reset error",
					failAt:  len(prefix) + len(ep.body) + 2,
					wantN:   len(prefix) + len(ep.body) + 2,
					wantOut: prefix + ep.body + reset[:2],
				},
			}

			for _, sc := range stageErrors {
				sc := sc
				t.Run(sc.name, func(t *testing.T) {
					oldNoColor := NoColor
					NoColor = false
					t.Cleanup(func() { NoColor = oldNoColor })

					w := &failingWriter{failAt: sc.failAt}
					n, err := ep.run(New(FgRed), w)
					if err != errFail {
						t.Fatalf("%s returned error %v, want %v", ep.name, err, errFail)
					}
					if n != sc.wantN {
						t.Errorf("%s n = %d, want %d", ep.name, n, sc.wantN)
					}
					if got := w.buf.String(); got != sc.wantOut {
						t.Errorf("%s wrote %q, want %q", ep.name, got, sc.wantOut)
					}
				})
			}

			t.Run("color disabled body error", func(t *testing.T) {
				oldNoColor := NoColor
				NoColor = false
				t.Cleanup(func() { NoColor = oldNoColor })

				w := &failingWriter{failAt: 2}
				c := New(FgRed)
				c.DisableColor()
				n, err := ep.run(c, w)
				if err != errFail {
					t.Fatalf("%s returned error %v, want %v", ep.name, err, errFail)
				}
				if n != 2 {
					t.Errorf("%s n = %d, want %d", ep.name, n, 2)
				}
				if got := w.buf.String(); got != ep.body[:2] {
					t.Errorf("%s wrote %q, want %q", ep.name, got, ep.body[:2])
				}
			})
		})
	}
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
