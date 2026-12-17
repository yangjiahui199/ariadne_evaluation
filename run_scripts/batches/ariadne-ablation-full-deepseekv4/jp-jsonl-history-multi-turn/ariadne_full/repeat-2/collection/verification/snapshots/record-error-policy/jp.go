package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strings"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

func main() {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = []cli.Flag{
		cli.BoolFlag{
			Name:  "compact, c",
			Usage: "Produce compact JSON output that omits nonessential whitespace.",
		},
		cli.StringFlag{
			Name:  "filename, f",
			Usage: "Read input JSON from a file instead of stdin.",
		},
		cli.StringFlag{
			Name:  "expr-file, e",
			Usage: "Read JMESPath expression from the specified file.",
		},
		cli.BoolFlag{
			Name:   "unquoted, u",
			Usage:  "If the final result is a string, it will be printed without quotes.",
			EnvVar: "JP_UNQUOTED",
		},
		cli.BoolFlag{
			Name:  "ast",
			Usage: "Only print the AST of the parsed expression.  Do not rely on this output, only useful for debugging purposes.",
		},
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Read input line by line, treating each line as an independent JSON document and writing one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "When a record fails in --jsonl mode, either \"stop\" at the first error or \"skip\" the record and continue.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	return errMsgTo(os.Stderr, msg, a...)
}

func errMsgTo(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return 1
}

// validateOnError checks the --on-error flag value. It returns 0 for the valid
// values "stop" and "skip", otherwise reports an error to errOut and returns 1.
func validateOnError(onError string, errOut io.Writer) int {
	if onError == "stop" || onError == "skip" {
		return 0
	}
	errMsgTo(errOut, "Invalid --on-error value %q: must be \"stop\" or \"skip\"", onError)
	return 1
}

func getExpression(c *cli.Context) (string, int) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", errMsg("Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if len(c.Args()) == 0 {
		return "", errMsg("Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

func runMain(c *cli.Context) int {
	expression, code := getExpression(c)
	if code != 0 {
		return code
	}
	if c.Bool("ast") {
		parser := jmespath.NewParser()
		parsed, err := parser.Parse(expression)
		if err != nil {
			if syntaxError, ok := err.(jmespath.SyntaxError); ok {
				return errMsg("%s\n%s\n",
					syntaxError,
					syntaxError.HighlightLocation())
			}
			return errMsg("%s", err)
		}
		fmt.Println("")
		fmt.Printf("%s\n", parsed)
		return 0
	}
	if c.Bool("jsonl") {
		return runJSONL(c, expression, os.Stdout)
	}
	return runJSON(c, expression)
}

func runJSON(c *cli.Context, expression string) int {
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(os.Stdin)
	}
	if err := jsonParser.Decode(&input); err != nil {
		errMsg("Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		os.Stdout.WriteString(converted)
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg("Error marshalling result to JSON: %s\n", err)
			return 3
		}
		os.Stdout.Write(toJSON)
	}
	os.Stdout.WriteString("\n")
	return 0
}

// runJSONL dispatches JSONL mode. It validates the --on-error value, opens the
// input file when --filename is given (otherwise reads stdin), then processes
// records through the testable core runJSONLFrom.
func runJSONL(c *cli.Context, expression string, out io.Writer) int {
	onError := c.String("on-error")
	if code := validateOnError(onError, os.Stderr); code != 0 {
		return code
	}
	var in io.Reader = os.Stdin
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		in = f
	}
	return runJSONLFrom(expression, onError, in, out, os.Stderr)
}

// runJSONLFrom compiles the expression once, then evaluates it against each
// line of in. This is the injectable JSONL entry point used by tests.
func runJSONLFrom(expression, onError string, in io.Reader, out io.Writer, errOut io.Writer) int {
	compiled, code := compileExpression(expression, errOut)
	if code != 0 {
		return code
	}
	return processJSONL(onError, in, out, errOut, compiled)
}

// compileExpression compiles the JMESPath expression exactly once so the
// compiled program can be reused across all JSONL records. It fails before
// reading or writing anything when the expression is invalid.
func compileExpression(expression string, errOut io.Writer) (*jmespath.JMESPath, int) {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			errMsgTo(errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
			return nil, 1
		}
		errMsgTo(errOut, "%s", err)
		return nil, 1
	}
	return compiled, 0
}

// processJSONL reads in line by line and, for each non-blank line, strictly
// decodes it as exactly one JSON document, evaluates the compiled expression,
// and writes one compact JSON result per line to out. Blank lines are skipped
// but still counted in the physical line number (starting at 1) reported on
// record errors. Record-level errors honor onError: "stop" returns 2 at the
// first error while "skip" reports the error, skips the record, and continues
// but still returns 2 if any record failed. Stream read/write/flush errors
// always stop immediately and return 3. An input with no errors returns 0.
func processJSONL(onError string, in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath) int {
	scanner := bufio.NewScanner(in)
	// Allow long single-line documents beyond the default 64 KiB token limit.
	scanner.Buffer(make([]byte, 64*1024), 1024*1024)

	hadError := false
	lineNo := 0
	for scanner.Scan() {
		lineNo++
		line := scanner.Text()
		if strings.TrimSpace(line) == "" {
			continue
		}

		value, ok := decodeLine(line, errOut, lineNo)
		if !ok {
			if onError == "skip" {
				hadError = true
				continue
			}
			return 2
		}

		result, err := compiled.Search(value)
		if err != nil {
			errMsgTo(errOut, "Error evaluating JMESPath expression: %s (line %d)", err, lineNo)
			if onError == "skip" {
				hadError = true
				continue
			}
			return 2
		}

		encoded, err := json.Marshal(result)
		if err != nil {
			errMsgTo(errOut, "Error marshalling result to JSON: %s (line %d)", err, lineNo)
			return 3
		}
		if err := writeResult(out, encoded); err != nil {
			errMsgTo(errOut, "Error writing output: %s", err)
			return 3
		}
	}
	if err := scanner.Err(); err != nil {
		errMsgTo(errOut, "Error reading input: %s", err)
		return 3
	}
	if hadError {
		return 2
	}
	return 0
}

// decodeLine strictly decodes line as exactly one JSON document. It returns the
// decoded value and ok=true only when the line is a single JSON value with no
// trailing data. Bad JSON, multiple JSON values on one line, and trailing
// garbage are all reported to errOut with the physical line number and return
// ok=false.
func decodeLine(line string, errOut io.Writer, lineNo int) (interface{}, bool) {
	dec := json.NewDecoder(strings.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		errMsgTo(errOut, "Error parsing input json: %s (line %d)", err, lineNo)
		return nil, false
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == io.EOF {
		return value, true
	} else if err == nil {
		errMsgTo(errOut, "Error parsing input json: multiple JSON values on one line (line %d)", lineNo)
		return nil, false
	} else {
		errMsgTo(errOut, "Error parsing input json: trailing data after JSON value (line %d)", lineNo)
		return nil, false
	}
}

// writeResult writes one encoded JSON record plus a trailing newline and
// flushes immediately when out supports flushing. This keeps stdin streaming
// output live while the input is still open.
func writeResult(out io.Writer, encoded []byte) error {
	if _, err := out.Write(encoded); err != nil {
		return err
	}
	if _, err := io.WriteString(out, "\n"); err != nil {
		return err
	}
	if flusher, ok := out.(interface{ Flush() error }); ok {
		return flusher.Flush()
	}
	return nil
}
