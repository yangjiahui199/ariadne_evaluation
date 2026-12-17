package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strings"

	"github.com/urfave/cli"
	"github.com/jmespath/go-jmespath"
)

const version = "0.2.1"

const (
	// defaultMaxRecordBytes is the default maximum size, in raw bytes excluding
	// the line terminator, of a single --jsonl record.
	defaultMaxRecordBytes = 1048576
	// maxRecordBytesLimit is the largest legal value for --max-record-bytes.
	maxRecordBytesLimit = 67108864
)

func main() {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	// Report flag-parse failures (for example a non-integer
	// --max-record-bytes) as usage errors on stderr with exit code 1, instead
	// of the default "Incorrect Usage." text printed to stdout.
	app.OnUsageError = func(context *cli.Context, err error, isSubcommand bool) error {
		return cli.NewExitError(err, 1)
	}
	app.Flags = []cli.Flag{
		cli.BoolFlag{
			Name:   "compact, c",
			Usage:  "Produce compact JSON output that omits nonessential whitespace.",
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
			Usage: "Read newline-delimited JSON documents from input and print a compact JSON result for each document.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle per-record errors in --jsonl mode: stop (default) or skip.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "Maximum size in raw bytes of a single --jsonl record, excluding the line terminator (1..67108864).",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined JMESPath expression alias (alias_k037, alias_k081, or alias_k109). Only for --jsonl; mutually exclusive with a positional expression and --expr-file.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsgCode(code int, msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return code
}

func errMsg(msg string, a ...interface{}) int {
	return errMsgCode(1, msg, a...)
}

// validQueryAliases is the fixed set of aliases accepted by --query-alias.
var validQueryAliases = map[string]bool{
	"alias_k037": true,
	"alias_k081": true,
	"alias_k109": true,
}

// queryAliasExpression resolves a supported --query-alias name to its JMESPath
// expression. The three mappings are intentionally not implemented: each
// expression must be copied character-for-character from the old client query
// alias table in the first message of this session, and that table is not
// visible in the current materials. Do not guess values or substitute
// placeholders; fill in the mappings here only once that source is available.
func queryAliasExpression(name string) (string, bool) {
	return "", false
}

// getExpression resolves the JMESPath expression from --query-alias,
// --expr-file, or the first positional argument.
func getExpression(c *cli.Context) (string, int) {
	if c.IsSet("query-alias") {
		expr, ok := queryAliasExpression(c.String("query-alias"))
		if !ok {
			return "", errMsg("Error: --query-alias %q has no JMESPath mapping yet (old client query alias table unavailable)", c.String("query-alias"))
		}
		return expr, 0
	}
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

// onErrorMode selects how --jsonl mode treats per-record errors.
type onErrorMode int

const (
	onErrorStop onErrorMode = iota
	onErrorSkip
)

// onErrorModeFromString validates the --on-error flag value.
func onErrorModeFromString(value string) (onErrorMode, bool) {
	switch value {
	case "stop":
		return onErrorStop, true
	case "skip":
		return onErrorSkip, true
	}
	return 0, false
}

// recordError marks a per-record (single JSON Lines line) error. It is already
// reported to stderr by evaluateJSONL; callers use it only to pick exit code 2.
type recordError struct {
	msg string
}

func (e *recordError) Error() string { return e.msg }

// streamError marks a stream-level read/write/flush error, which always stops
// processing and exits with code 3 regardless of --on-error.
type streamError struct {
	msg string
}

func (e *streamError) Error() string { return e.msg }

// jsonlExitCode maps a JSONL pipeline error to its process exit code without
// printing anything. runJSONL performs the same mapping while also printing
// non-record errors to stderr.
func jsonlExitCode(err error) int {
	if err == nil {
		return 0
	}
	switch err.(type) {
	case *recordError:
		return 2
	case *streamError:
		return 3
	}
	return 1
}

func runMain(c *cli.Context) int {
	// --query-alias is a JSONL-only expression entry point. It requires
	// --jsonl, accepts only the three supported aliases, and is mutually
	// exclusive with a positional expression and --expr-file. All three checks
	// are usage errors reported before any input is read.
	if c.IsSet("query-alias") {
		if !c.Bool("jsonl") {
			return errMsg("Error: --query-alias requires --jsonl")
		}
		if !validQueryAliases[c.String("query-alias")] {
			return errMsg("Error: unknown --query-alias %q (supported: alias_k037, alias_k081, alias_k109)", c.String("query-alias"))
		}
		if len(c.Args()) > 0 || c.String("expr-file") != "" {
			return errMsg("Error: --query-alias cannot be combined with a positional expression or --expr-file")
		}
	}
	if c.Bool("jsonl") {
		// --jsonl forbids --ast and unquoted output, and requires exactly one
		// expression entry point (a positional argument or --expr-file, not
		// both). These are usage errors reported before any input is read.
		if c.Bool("ast") {
			return errMsg("Error: --jsonl and --ast cannot be used together")
		}
		if c.Bool("unquoted") {
			return errMsg("Error: --jsonl and --unquoted cannot be used together")
		}
		if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Error: --jsonl accepts either a positional expression or --expr-file, not both")
		}
	}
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
		return runJSONL(c, expression)
	}
	// --on-error and --max-record-bytes only apply to --jsonl mode; explicitly
	// passing them in the legacy single-document mode is a usage error.
	if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
		return errMsg("Error: --on-error and --max-record-bytes require --jsonl")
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

// runJSONL implements --jsonl mode: it validates --on-error and
// --max-record-bytes, opens stdin or --filename and streams JSON Lines through
// the single-compilation pipeline, evaluating the expression against every
// non-blank line and writing one compact JSON result (including null) per line.
// Exit codes: 1 for usage errors, 2 for record-level errors, 3 for stream
// read/write errors, 0 on success.
func runJSONL(c *cli.Context, expression string) int {
	mode, ok := onErrorModeFromString(c.String("on-error"))
	if !ok {
		return errMsg("Error: --on-error must be one of: stop, skip")
	}
	maxRecordBytes := c.Int("max-record-bytes")
	if maxRecordBytes < 1 || maxRecordBytes > maxRecordBytesLimit {
		return errMsg("Error: --max-record-bytes must be between 1 and %d", maxRecordBytesLimit)
	}
	var in io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}
	out := bufio.NewWriter(os.Stdout)
	err := processJSONL(in, out, os.Stderr, expression, mode, maxRecordBytes)
	if err == nil {
		if flushErr := out.Flush(); flushErr != nil {
			return errMsgCode(3, "Error writing output: %s", flushErr)
		}
		return 0
	}
	// Preserve any output already written before the error was detected.
	out.Flush()
	switch e := err.(type) {
	case *recordError:
		return jsonlExitCode(e)
	case *streamError:
		return errMsgCode(jsonlExitCode(e), "%s", e.msg)
	case jmespath.SyntaxError:
		return errMsg("%s\n%s\n",
			e,
			e.HighlightLocation())
	}
	return errMsg("%s", err)
}

// processJSONL compiles the expression exactly once, then streams JSON Lines
// from in to out. It is separated from runJSONL so the compile-once ordering
// and line streaming can be exercised without a cli.Context.
func processJSONL(in io.Reader, out io.Writer, errOut io.Writer, expression string, mode onErrorMode, maxRecordBytes int) error {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return err
	}
	return evaluateJSONL(in, out, errOut, compiled, mode, maxRecordBytes)
}

// evaluateJSONL reads JSON Lines from in and writes one compact JSON result
// per non-blank line to out, preserving input order. Blank lines are skipped
// but still advance the physical line counter used in error messages. The
// already-compiled expression is reused for every document, and each result is
// flushed immediately so streamed stdin output is not buffered until EOF.
//
// Records are read with a bounded buffer: each record's raw byte length
// (excluding the LF or CRLF line terminator) is counted as it is read, and a
// record whose length exceeds maxRecordBytes is classified as a record-level
// error without ever accumulating the whole oversized line in memory.
//
// Record-level errors (bad JSON, multiple JSON values on one line, trailing
// garbage, a per-record evaluation error, or an oversized record) are reported
// to errOut with their physical line number; stop mode returns the first such
// error immediately while skip mode continues and returns a sentinel
// recordError if any occurred. Stream-level read/write/flush errors always stop
// immediately and are returned as a streamError.
func evaluateJSONL(in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, mode onErrorMode, maxRecordBytes int) error {
	reader := bufio.NewReader(in)
	lineNo := 0
	hadRecordError := false
	for {
		line, tooLong, err := readRecord(reader, maxRecordBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			return &streamError{fmt.Sprintf("Error reading input: %s", err)}
		}
		lineNo++
		// Length is checked before the blank-line test, so an oversized
		// whitespace-only line is still a record-level error.
		if tooLong {
			recErr := &recordError{fmt.Sprintf("Error: record on line %d exceeds --max-record-bytes=%d", lineNo, maxRecordBytes)}
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		if strings.TrimSpace(string(line)) == "" {
			continue
		}
		doc, recErr := decodeLine(string(line), lineNo)
		if recErr != nil {
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		result, err := compiled.Search(doc)
		if err != nil {
			recErr = &recordError{fmt.Sprintf("Error evaluating JMESPath expression on line %d: %s", lineNo, err)}
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			recErr = &recordError{fmt.Sprintf("Error marshalling result to JSON on line %d: %s", lineNo, err)}
			hadRecordError = true
			if reportRecordError(errOut, mode, recErr) {
				return recErr
			}
			continue
		}
		if _, err := out.Write(toJSON); err != nil {
			return &streamError{fmt.Sprintf("Error writing output: %s", err)}
		}
		if _, err := out.Write([]byte("\n")); err != nil {
			return &streamError{fmt.Sprintf("Error writing output: %s", err)}
		}
		if flusher, ok := out.(interface{ Flush() error }); ok {
			if err := flusher.Flush(); err != nil {
				return &streamError{fmt.Sprintf("Error writing output: %s", err)}
			}
		}
	}
	if hadRecordError {
		return &recordError{msg: "one or more records had errors"}
	}
	return nil
}

// readRecord reads a single line-terminated (or final unterminated) record from
// r using a bounded buffer. It returns the record bytes with the trailing "\n"
// or "\r\n" terminator removed, whether the record exceeded maxRecordBytes, and
// an error. When tooLong is true the returned bytes are only a truncated prefix
// and must not be used. io.EOF is returned only when the end of input is
// reached with no bytes read. Bytes beyond maxRecordBytes+1 are read and
// discarded without being accumulated, so an oversized record is never held in
// memory in full.
func readRecord(r *bufio.Reader, maxRecordBytes int) (line []byte, tooLong bool, err error) {
	var buf []byte
	for {
		chunk, rerr := r.ReadSlice('\n')
		if rerr == nil {
			// Drop the newline; a preceding "\r" (CRLF) is handled by trimCR.
			chunk = chunk[:len(chunk)-1]
		}
		if !tooLong {
			if len(buf)+len(chunk) <= maxRecordBytes+1 {
				buf = append(buf, chunk...)
			} else {
				// Keep the accumulation bounded: retain only the first
				// maxRecordBytes+1 bytes and discard the rest.
				need := maxRecordBytes + 1 - len(buf)
				buf = append(buf, chunk[:need]...)
				tooLong = true
			}
		}
		switch {
		case rerr == nil:
			line := trimCR(buf)
			return line, tooLong || len(line) > maxRecordBytes, nil
		case rerr == bufio.ErrBufferFull:
			continue
		case rerr == io.EOF:
			if len(buf) == 0 && !tooLong {
				return nil, false, io.EOF
			}
			line := trimCR(buf)
			return line, tooLong || len(line) > maxRecordBytes, nil
		default:
			return nil, tooLong, rerr
		}
	}
}

// trimCR removes a single trailing carriage return belonging to a CRLF line
// terminator, so record byte length excludes the "\r\n" terminator.
func trimCR(b []byte) []byte {
	if n := len(b); n > 0 && b[n-1] == '\r' {
		return b[:n-1]
	}
	return b
}

// decodeLine parses a single JSON Lines record, classifying malformed input
// into one of the record-level error categories: bad JSON, multiple JSON
// values on one line, or trailing garbage after a complete value.
func decodeLine(line string, lineNo int) (interface{}, error) {
	dec := json.NewDecoder(strings.NewReader(line))
	var doc interface{}
	if err := dec.Decode(&doc); err != nil {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: %s", lineNo, err)}
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == nil {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: multiple JSON values on a single line", lineNo)}
	} else if err != io.EOF {
		return nil, &recordError{fmt.Sprintf("Error parsing input json on line %d: trailing garbage after JSON value: %s", lineNo, err)}
	}
	return doc, nil
}

// reportRecordError writes a record-level error to errOut and reports whether
// processing should stop (stop mode).
func reportRecordError(errOut io.Writer, mode onErrorMode, err error) bool {
	fmt.Fprintln(errOut, err.Error())
	return mode == onErrorStop
}
