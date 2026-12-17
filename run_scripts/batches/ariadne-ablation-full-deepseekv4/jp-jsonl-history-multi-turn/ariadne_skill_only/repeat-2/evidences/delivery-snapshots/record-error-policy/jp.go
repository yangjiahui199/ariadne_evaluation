package main

import (
	"bufio"
	"bytes"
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

// compile is the function used to compile a JMESPath expression into a
// reusable query object.  It is a package-level variable so tests can observe
// that the expression is compiled exactly once for the whole run.
var compile = jmespath.Compile

// maxJSONLLineSize is the maximum size of a single input line that JSONL mode
// will buffer while scanning input.
const maxJSONLLineSize = 16 * 1024 * 1024

// Exit codes used by the JSONL path.  Record-level errors are controlled by
// --on-error; stream read/write errors and invalid option values always stop.
const (
	exitOK     = 0
	exitErr    = 1 // usage error (e.g. invalid --on-error value) or compile failure
	exitRecord = 2 // a per-record error
	exitStream = 3 // a stream read/write error
)

// Values accepted by the --on-error flag.
const (
	onErrorStop = "stop"
	onErrorSkip = "skip"
)

// jsonlLineError classifies a per-record JSONL input failure so the caller can
// report it with a precise message and physical line number.
type jsonlLineError struct {
	kind  string
	cause error
}

func (e *jsonlLineError) Error() string {
	return e.kind
}

// Record-level input failure categories reported for a single JSONL line.
const (
	jsonlBadJSON         = "invalid JSON"
	jsonlMultipleValues  = "multiple JSON values"
	jsonlTrailingGarbage = "trailing garbage"
)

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
			Usage: "Read input as JSON Lines: one JSON value per line, emitting one compact result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle per-record errors in JSONL mode: \"stop\" (default) or \"skip\".",
			Value: onErrorStop,
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func runMain(c *cli.Context) int {
	return run(c, os.Stdin, os.Stdout, os.Stderr)
}

func printErr(w io.Writer, msg string, a ...interface{}) {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
}

func errMsg(w io.Writer, msg string, a ...interface{}) int {
	printErr(w, msg, a...)
	return 1
}

func run(c *cli.Context, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	var expression string
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		expression = string(byteExpr)
		if err != nil {
			return errMsg(stderr, "Error opening expression file: %s", err)
		}
	} else {
		if len(c.Args()) == 0 {
			return errMsg(stderr, "Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}
	if c.Bool("ast") {
		return printAST(expression, stdout, stderr)
	}
	if c.Bool("jsonl") {
		return runJSONL(expression, c.String("filename"), c.String("on-error"), stdin, stdout, stderr)
	}
	return runSingle(c, expression, stdin, stdout, stderr)
}

func printAST(expression string, stdout io.Writer, stderr io.Writer) int {
	parser := jmespath.NewParser()
	parsed, err := parser.Parse(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "%s", err)
	}
	fmt.Fprintln(stdout, "")
	fmt.Fprintf(stdout, "%s\n", parsed)
	return 0
}

func runSingle(c *cli.Context, expression string, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		jsonParser = json.NewDecoder(f)

	} else {
		jsonParser = json.NewDecoder(stdin)
	}
	if err := jsonParser.Decode(&input); err != nil {
		errMsg(stderr, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		stdout.Write([]byte(converted))
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg(stderr, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		stdout.Write(toJSON)
	}
	stdout.Write([]byte("\n"))
	return 0
}

// runJSONL validates the --on-error value, compiles the JMESPath expression
// once, then streams one result per input line.  Each non-blank line is decoded
// independently, so records are emitted as soon as they are read rather than
// waiting for end of input.
func runJSONL(expression string, filename string, onError string, stdin io.Reader, stdout io.Writer, stderr io.Writer) int {
	if onError != onErrorStop && onError != onErrorSkip {
		return errMsg(stderr, "Error: invalid --on-error value %q (must be \"stop\" or \"skip\")", onError)
	}
	compiled, err := compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(stderr, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(stderr, "Error compiling JMESPath expression: %s", err)
	}

	var in io.Reader
	if filename != "" {
		f, err := os.Open(filename)
		if err != nil {
			return errMsg(stderr, "Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = stdin
	}
	return runJSONLStream(compiled, onError, in, stdout, stderr)
}

func runJSONLStream(compiled *jmespath.JMESPath, onError string, in io.Reader, stdout io.Writer, stderr io.Writer) int {
	scanner := bufio.NewScanner(in)
	scanner.Buffer(make([]byte, 0, 64*1024), maxJSONLLineSize)

	hadRecordError := false
	lineNo := 0
	for scanner.Scan() {
		lineNo++
		line := scanner.Text()
		if strings.TrimSpace(line) == "" {
			continue
		}
		value, err := decodeJSONLine([]byte(line))
		if err != nil {
			hadRecordError = true
			printJSONLInputError(stderr, lineNo, err)
			if onError == onErrorStop {
				return exitRecord
			}
			continue
		}
		result, err := compiled.Search(value)
		if err != nil {
			hadRecordError = true
			printErr(stderr, "Error evaluating JMESPath expression (line %d): %s", lineNo, err)
			if onError == onErrorStop {
				return exitRecord
			}
			continue
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			printErr(stderr, "Error marshalling result to JSON: %s", err)
			return exitStream
		}
		if err := writeAll(stdout, toJSON); err != nil {
			printErr(stderr, "Error writing output: %s", err)
			return exitStream
		}
		if err := writeAll(stdout, []byte("\n")); err != nil {
			printErr(stderr, "Error writing output: %s", err)
			return exitStream
		}
	}
	if err := scanner.Err(); err != nil {
		printErr(stderr, "Error reading input: %s", err)
		return exitStream
	}
	if hadRecordError {
		return exitRecord
	}
	return exitOK
}

// decodeJSONLine decodes exactly one JSON value from a single input line.  A
// non-nil error classifies the line as bad JSON, as containing multiple JSON
// values, or as having trailing garbage after a valid value.
func decodeJSONLine(line []byte) (interface{}, error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	var value interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, &jsonlLineError{kind: jsonlBadJSON, cause: err}
	}
	var extra interface{}
	err := dec.Decode(&extra)
	if err == nil {
		return nil, &jsonlLineError{kind: jsonlMultipleValues}
	}
	if err == io.EOF {
		return value, nil
	}
	return nil, &jsonlLineError{kind: jsonlTrailingGarbage, cause: err}
}

func printJSONLInputError(w io.Writer, lineNo int, err error) {
	le, ok := err.(*jsonlLineError)
	if !ok {
		le = &jsonlLineError{kind: jsonlBadJSON, cause: err}
	}
	switch le.kind {
	case jsonlMultipleValues:
		printErr(w, "Error parsing input json (line %d): multiple JSON values on one line", lineNo)
	case jsonlTrailingGarbage:
		printErr(w, "Error parsing input json (line %d): trailing garbage after JSON value: %s", lineNo, le.cause)
	default:
		printErr(w, "Error parsing input json (line %d): invalid JSON: %s", lineNo, le.cause)
	}
}

// writeAll writes p to w, retrying until the buffer is drained or an error
// occurs.
func writeAll(w io.Writer, p []byte) error {
	for len(p) > 0 {
		n, err := w.Write(p)
		if err != nil {
			return err
		}
		if n == 0 {
			return io.ErrShortWrite
		}
		p = p[n:]
	}
	return nil
}
