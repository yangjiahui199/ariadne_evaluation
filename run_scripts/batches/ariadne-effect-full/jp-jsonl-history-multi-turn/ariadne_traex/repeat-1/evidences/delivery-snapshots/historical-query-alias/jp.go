package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	// defaultMaxRecordBytes is the default maximum size, in bytes, of a single
	// --jsonl input record. Record length is measured without the trailing LF or
	// CRLF line terminator.
	defaultMaxRecordBytes = 1024 * 1024
	// minMaxRecordBytes and maxMaxRecordBytes bound the accepted values of the
	// --max-record-bytes option (inclusive).
	minMaxRecordBytes = 1
	maxMaxRecordBytes = 64 * 1024 * 1024
	// maxRecordChunkSize is the fixed-size chunk used when reading and
	// discarding record bytes. It keeps the memory used for an oversized record
	// bounded regardless of the record's total length.
	maxRecordChunkSize = 64 * 1024
)

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions. Only these three aliases are supported; the expressions match
// the reference alias table byte-for-byte.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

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
			Usage: "Read input as newline-delimited JSON and print one compact JSON result per non-empty input line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In --jsonl mode, what to do when a record fails to parse or evaluate: \"stop\" or \"skip\". Defaults to \"stop\".",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "In --jsonl mode, the maximum record size in bytes, excluding the LF/CRLF line terminator. Defaults to 1048576.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In --jsonl mode, use a predefined query alias instead of an explicit expression. Only alias_k037, alias_k081 and alias_k109 are supported.",
		},
	}
	app.OnUsageError = func(c *cli.Context, err error, isSubcommand bool) error {
		fmt.Fprintf(os.Stderr, "Incorrect Usage. %s\n", err)
		return cli.NewExitError("", 1)
	}
	app.Action = runMainAndExit

	if err := app.Run(os.Args); err != nil {
		os.Exit(1)
	}
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")

	// --jsonl is incompatible with --ast and with an actually-enabled
	// --unquoted. These are usage errors reported before any input is read.
	// --unquoted counts as enabled only when its final boolean value is true
	// (which includes the JP_UNQUOTED environment variable); an explicit
	// --unquoted=false or an unset flag does not trigger the error.
	if jsonl {
		if c.Bool("ast") {
			return errMsg("--ast is not supported in --jsonl mode")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted is not supported in --jsonl mode")
		}
	}

	var expression string
	if c.IsSet("query-alias") {
		// --query-alias is only meaningful in --jsonl mode and provides the
		// expression in place of a positional argument or --expr-file. It is
		// mutually exclusive with both of those expression sources, and only
		// the three aliases in queryAliases are recognized.
		if !jsonl {
			return errMsg("--query-alias is only supported in --jsonl mode")
		}
		if len(c.Args()) > 0 {
			return errMsg("Cannot specify both an expression argument and --query-alias in --jsonl mode")
		}
		if c.String("expr-file") != "" {
			return errMsg("Cannot specify both --expr-file and --query-alias in --jsonl mode")
		}
		var ok bool
		expression, ok = queryAliases[c.String("query-alias")]
		if !ok {
			return errMsg("Unknown query alias: %q (must be alias_k037, alias_k081 or alias_k109)", c.String("query-alias"))
		}
	} else if c.String("expr-file") != "" {
		// In --jsonl mode the expression must come from exactly one source;
		// the old (non-jsonl) mode keeps --expr-file taking precedence.
		if jsonl && len(c.Args()) > 0 {
			return errMsg("Cannot specify both an expression argument and --expr-file in --jsonl mode")
		}
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
		expression = string(byteExpr)
	} else {
		if len(c.Args()) == 0 {
			return errMsg("Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}

	// --on-error and --max-record-bytes are only meaningful in --jsonl mode.
	// Explicitly passing either in the old (non-jsonl) mode is a usage error.
	if !jsonl {
		if c.IsSet("on-error") {
			return errMsg("--on-error is only supported in --jsonl mode")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("--max-record-bytes is only supported in --jsonl mode")
		}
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
	if jsonl {
		return runJSONL(c, expression)
	}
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

// runJSONL implements --jsonl mode. It reads input from -f/--filename or stdin
// and writes one compact JSON result per input record. The expression is
// compiled exactly once before any input is read. --on-error controls how
// per-record errors are handled and --max-record-bytes bounds the size of a
// single record.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if !validOnError(onError) {
		return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
	}
	maxRecordBytes := c.Int("max-record-bytes")
	if !validMaxRecordBytes(maxRecordBytes) {
		return errMsg("Invalid value for --max-record-bytes: %d (must be between %d and %d)", maxRecordBytes, minMaxRecordBytes, maxMaxRecordBytes)
	}

	// Compile the expression before opening the input so an expression syntax
	// error is reported as a usage error without touching the input stream.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error evaluating JMESPath expression: %s", err)
	}

	var input io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		input = f
	} else {
		input = os.Stdin
	}
	code, err := processJSONLWithOptions(compiled, input, os.Stdout, os.Stderr, onError, maxRecordBytes)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
	}
	return code
}

// validOnError reports whether mode is a supported --on-error value.
func validOnError(mode string) bool {
	return mode == "stop" || mode == "skip"
}

// validMaxRecordBytes reports whether n is an accepted --max-record-bytes value.
func validMaxRecordBytes(n int) bool {
	return n >= minMaxRecordBytes && n <= maxMaxRecordBytes
}

// evaluateJSONL compiles the JMESPath expression once and then evaluates it
// against every record of input, writing compact JSON results to output in
// input order. Record errors stop processing and are reported to the caller.
func evaluateJSONL(expression string, input io.Reader, output io.Writer) (int, error) {
	return evaluateJSONLWithCompiler(expression, input, output, jmespath.Compile)
}

// evaluateJSONLWithCompiler is the testable core of evaluateJSONL. compile is
// invoked exactly once, before any input is read, and the resulting compiled
// expression is reused for every record.
func evaluateJSONLWithCompiler(expression string, input io.Reader, output io.Writer, compile func(string) (*jmespath.JMESPath, error)) (int, error) {
	return evaluateJSONLWithOptions(expression, input, output, os.Stderr, "stop", defaultMaxRecordBytes, compile)
}

// evaluateJSONLWithOptions compiles the expression once and then processes input
// records using the given on-error policy, maximum record size, and error
// writer. compile is invoked exactly once, before any input is read.
func evaluateJSONLWithOptions(expression string, input io.Reader, output io.Writer, errOut io.Writer, onError string, maxRecordBytes int, compile func(string) (*jmespath.JMESPath, error)) (int, error) {
	compiled, err := compile(expression)
	if err != nil {
		return 1, err
	}
	return processJSONLWithOptions(compiled, input, output, errOut, onError, maxRecordBytes)
}

// processJSONL evaluates the already-compiled expression against each record of
// input in stop mode (the default --on-error value) using the default maximum
// record size. It writes the compact JSON result (json.Marshal) followed by a
// newline to output, stopping at the first record error and returning it to the
// caller. Stream read, output write, and result marshal errors are fatal and
// returned to the caller.
func processJSONL(compiled *jmespath.JMESPath, input io.Reader, output io.Writer) (int, error) {
	return processJSONLWithOnError(compiled, input, output, os.Stderr, "stop")
}

// processJSONLWithOnError is processJSONL with an explicit on-error policy and
// error writer, using the default maximum record size.
func processJSONLWithOnError(compiled *jmespath.JMESPath, input io.Reader, output io.Writer, errOut io.Writer, onError string) (int, error) {
	return processJSONLWithOptions(compiled, input, output, errOut, onError, defaultMaxRecordBytes)
}

// processJSONLWithOptions evaluates the already-compiled expression against each
// record of input and writes the compact JSON result (json.Marshal) followed by
// a newline to output. Records are read with bounded memory: a record longer
// than maxRecordBytes is never accumulated in full; once it is detected as
// oversized its remainder is read and discarded in fixed-size chunks.
//
// Record errors are reported with the physical line number. In stop mode the
// first record error stops processing immediately; in skip mode it is written
// to errOut and the remaining records are still processed, but any record error
// results in exit code 2. Stream read errors, output write errors, and result
// marshal errors are always fatal regardless of onError.
func processJSONLWithOptions(compiled *jmespath.JMESPath, input io.Reader, output io.Writer, errOut io.Writer, onError string, maxRecordBytes int) (int, error) {
	skip := onError == "skip"
	hadRecordError := false
	reader := newBoundedLineReader(input, maxRecordBytes)
	lineNum := 0
	for {
		line, tooLong, err := reader.next()
		if err == io.EOF {
			break
		}
		if err != nil {
			return 3, fmt.Errorf("Error reading input: %s", err)
		}
		lineNum++

		if tooLong {
			recordErr := fmt.Errorf("Error reading input on line %d: record exceeds maximum size of %d bytes", lineNum, maxRecordBytes)
			if skip {
				fmt.Fprintln(errOut, recordErr)
				hadRecordError = true
				continue
			}
			return 2, recordErr
		}

		if len(bytes.TrimSpace(line)) == 0 {
			continue
		}

		var data interface{}
		if err := json.Unmarshal(line, &data); err != nil {
			recordErr := fmt.Errorf("Error parsing input json on line %d: %s", lineNum, err)
			if skip {
				fmt.Fprintln(errOut, recordErr)
				hadRecordError = true
				continue
			}
			return 2, recordErr
		}

		result, err := compiled.Search(data)
		if err != nil {
			recordErr := fmt.Errorf("Error evaluating JMESPath expression on line %d: %s", lineNum, err)
			if skip {
				fmt.Fprintln(errOut, recordErr)
				hadRecordError = true
				continue
			}
			return 2, recordErr
		}

		toJSON, err := json.Marshal(result)
		if err != nil {
			return 3, fmt.Errorf("Error marshalling result to JSON on line %d: %s", lineNum, err)
		}
		toJSON = append(toJSON, '\n')
		if _, err := output.Write(toJSON); err != nil {
			return 3, fmt.Errorf("Error writing output: %s", err)
		}
	}
	if hadRecordError {
		return 2, nil
	}
	return 0, nil
}

// boundedLineReader reads newline-delimited records from an io.Reader while
// enforcing a maximum record size. It never buffers more than max+2 bytes of a
// single record (the two extra bytes account for a CRLF terminator); the
// remainder of an oversized record is discarded in fixed-size chunks so memory
// use does not grow with the record's total length.
type boundedLineReader struct {
	r   *bufio.Reader
	max int
	buf []byte
}

// newBoundedLineReader returns a boundedLineReader that reads from input and
// enforces max as the maximum record size in bytes.
func newBoundedLineReader(input io.Reader, max int) *boundedLineReader {
	return &boundedLineReader{
		r:   bufio.NewReaderSize(input, maxRecordChunkSize),
		max: max,
	}
}

// next returns the content of the next record without its trailing LF or CRLF.
// It returns io.EOF when input is exhausted. tooLong reports that the record
// content exceeded max bytes; in that case content is nil and the remainder of
// the oversized record has already been read and discarded.
func (b *boundedLineReader) next() (content []byte, tooLong bool, err error) {
	b.buf = b.buf[:0]
	for {
		fragment, ferr := b.r.ReadSlice('\n')
		switch {
		case ferr == nil:
			b.buf = append(b.buf, fragment...)
			b.buf = stripEOL(b.buf)
			if len(b.buf) > b.max {
				return nil, true, nil
			}
			return b.buf, false, nil
		case ferr == bufio.ErrBufferFull:
			if len(b.buf)+len(fragment) > b.max+1 {
				return nil, true, b.discardRest()
			}
			b.buf = append(b.buf, fragment...)
		case ferr == io.EOF:
			if len(fragment) == 0 {
				return nil, false, io.EOF
			}
			b.buf = append(b.buf, fragment...)
			b.buf = stripEOL(b.buf)
			if len(b.buf) > b.max {
				return nil, true, nil
			}
			return b.buf, false, nil
		default:
			return nil, false, ferr
		}
	}
}

// discardRest reads and discards the remainder of the current record in
// fixed-size chunks, returning the first non-EOF error encountered.
func (b *boundedLineReader) discardRest() error {
	for {
		_, ferr := b.r.ReadSlice('\n')
		switch ferr {
		case nil, io.EOF:
			return nil
		case bufio.ErrBufferFull:
			continue
		default:
			return ferr
		}
	}
}

// stripEOL removes a trailing newline and, when present, the preceding carriage
// return, so record length is measured without the LF or CRLF terminator.
func stripEOL(b []byte) []byte {
	if n := len(b); n > 0 && b[n-1] == '\n' {
		b = b[:n-1]
	}
	if n := len(b); n > 0 && b[n-1] == '\r' {
		b = b[:n-1]
	}
	return b
}
