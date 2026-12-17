package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strconv"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	// maxRecordBytesDefault is the default --max-record-bytes limit.
	maxRecordBytesDefault = 1048576
	// maxRecordBytesMax is the upper bound for --max-record-bytes.
	maxRecordBytesMax = 67108864
)

// queryAliases maps each supported --query-alias name to its exact JMESPath
// expression. Only these three aliases are supported; their mappings are taken
// verbatim from the query-alias table in this session's original message and
// are not inferred from the alias names.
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
			Usage: "Read input line by line, treating each line as an independent JSON document and writing one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "When a record fails in --jsonl mode, either \"stop\" at the first error or \"skip\" the record and continue.",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(maxRecordBytesDefault),
			Usage: "Maximum record size in bytes for --jsonl mode (1..67108864).",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "Use a predefined JMESPath expression by alias (alias_k037, alias_k081, alias_k109); only valid with --jsonl.",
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

// validateLegacyJSONLFlags reports a usage error when JSONL-only options are
// explicitly passed in legacy (non --jsonl) mode. It returns 1 if --on-error,
// --max-record-bytes, or --query-alias was set, otherwise 0.
func validateLegacyJSONLFlags(c *cli.Context, errOut io.Writer) int {
	if c.IsSet("on-error") {
		return errMsgTo(errOut, "--on-error is only valid with --jsonl")
	}
	if c.IsSet("max-record-bytes") {
		return errMsgTo(errOut, "--max-record-bytes is only valid with --jsonl")
	}
	if c.IsSet("query-alias") {
		return errMsgTo(errOut, "--query-alias is only valid with --jsonl")
	}
	return 0
}

// validateMaxRecordBytes parses the --max-record-bytes value and checks it is in
// the allowed range 1..67108864. It returns the parsed limit and 0 on success,
// otherwise reports a usage error to errOut and returns 1.
func validateMaxRecordBytes(value string, errOut io.Writer) (int, int) {
	n, err := strconv.Atoi(value)
	if err != nil || n < 1 || n > maxRecordBytesMax {
		errMsgTo(errOut, "Invalid --max-record-bytes value %q: must be an integer between 1 and %d", value, maxRecordBytesMax)
		return 0, 1
	}
	return n, 0
}

// validateJSONLUsage reports a usage error for --jsonl combinations that are
// not supported: --ast, an actually-enabled --unquoted (c.Bool("unquoted") is
// true via the flag or JP_UNQUOTED), both a positional expression and
// -e/--expr-file, an unknown --query-alias, or --query-alias combined with a
// positional expression or -e/--expr-file. These checks apply only to --jsonl
// mode; legacy mode keeps its existing priority behavior. It returns 1 for a
// disallowed combination, otherwise 0.
func validateJSONLUsage(c *cli.Context, errOut io.Writer) int {
	if c.Bool("ast") {
		return errMsgTo(errOut, "--ast is not valid with --jsonl")
	}
	if c.Bool("unquoted") {
		return errMsgTo(errOut, "--unquoted is not valid with --jsonl")
	}
	hasPos := len(c.Args()) > 0
	hasExprFile := c.String("expr-file") != ""
	hasQueryAlias := c.IsSet("query-alias")
	if hasPos && hasExprFile {
		return errMsgTo(errOut, "Cannot specify both a positional expression and --expr-file with --jsonl")
	}
	if hasQueryAlias && (hasPos || hasExprFile) {
		return errMsgTo(errOut, "Cannot combine --query-alias with a positional expression or --expr-file with --jsonl")
	}
	if hasQueryAlias {
		if _, code := resolveQueryAlias(c.String("query-alias"), errOut); code != 0 {
			return code
		}
	}
	return 0
}

// resolveQueryAlias returns the exact JMESPath expression for a supported
// --query-alias name. An unknown alias (including an empty value) reports a
// usage error to errOut and returns ("", 1).
func resolveQueryAlias(name string, errOut io.Writer) (string, int) {
	expr, ok := queryAliases[name]
	if !ok {
		errMsgTo(errOut, "Unknown --query-alias %q: must be one of alias_k037, alias_k081, alias_k109", name)
		return "", 1
	}
	return expr, 0
}

func getExpression(c *cli.Context) (string, int) {
	// --query-alias is only valid in --jsonl mode (legacy mode rejects it in
	// validateLegacyJSONLFlags before this is reached), and validateJSONLUsage
	// has already confirmed the alias is one of the supported names.
	if c.IsSet("query-alias") {
		return resolveQueryAlias(c.String("query-alias"), os.Stderr)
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

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")
	if jsonl {
		if code := validateJSONLUsage(c, os.Stderr); code != 0 {
			return code
		}
	} else if code := validateLegacyJSONLFlags(c, os.Stderr); code != 0 {
		return code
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
	if jsonl {
		return runJSONL(c, expression, os.Stdout)
	}
	return runJSON(c, expression)
}

func runJSON(c *cli.Context, expression string) int {
	// Compile before reading any input so a JMESPath syntax error is reported
	// (and exits 1) before stdin is read or any output is written, matching the
	// --jsonl path.
	compiled, code := compileExpression(expression, os.Stderr)
	if code != 0 {
		return code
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
	result, err := compiled.Search(input)
	if err != nil {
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

// runJSONL dispatches JSONL mode. It validates the --on-error and
// --max-record-bytes values, opens the input file when --filename is given
// (otherwise reads stdin), then processes records through the testable core
// runJSONLFrom.
func runJSONL(c *cli.Context, expression string, out io.Writer) int {
	onError := c.String("on-error")
	if code := validateOnError(onError, os.Stderr); code != 0 {
		return code
	}
	maxRecordBytes, code := validateMaxRecordBytes(c.String("max-record-bytes"), os.Stderr)
	if code != 0 {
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
	return runJSONLFrom(expression, onError, maxRecordBytes, in, out, os.Stderr)
}

// runJSONLFrom compiles the expression once, then evaluates it against each
// line of in. This is the injectable JSONL entry point used by tests.
func runJSONLFrom(expression, onError string, maxRecordBytes int, in io.Reader, out io.Writer, errOut io.Writer) int {
	compiled, code := compileExpression(expression, errOut)
	if code != 0 {
		return code
	}
	return processJSONL(onError, in, out, errOut, compiled, maxRecordBytes)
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

// processJSONL reads in record by record and, for each non-blank record,
// strictly decodes it as exactly one JSON document, evaluates the compiled
// expression, and writes one compact JSON result per line to out. Records are
// bounded by maxRecordBytes: a record whose byte length (excluding the LF or
// CRLF terminator) exceeds the limit is reported as a record error without
// accumulating its full contents in memory. Blank records are skipped but still
// counted in the physical line number (starting at 1) reported on record errors,
// and are length-checked like any other record. Record-level errors honor
// onError: "stop" returns 2 at the first error while "skip" reports the error,
// skips the record, and continues but still returns 2 if any record failed.
// Stream read/write/flush errors always stop immediately and return 3. An input
// with no errors returns 0.
func processJSONL(onError string, in io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, maxRecordBytes int) int {
	r := bufio.NewReaderSize(in, 64*1024)

	hadError := false
	lineNo := 0
	for {
		line, overlong, err := readRecordLine(r, maxRecordBytes)
		if err == io.EOF && len(line) == 0 {
			break
		}
		finalRecord := err == io.EOF && len(line) > 0
		lineNo++

		if overlong {
			if err != nil && err != io.EOF {
				errMsgTo(errOut, "Error reading input: %s", err)
				return 3
			}
			errMsgTo(errOut, "Record exceeds maximum size of %d bytes (line %d)", maxRecordBytes, lineNo)
			if onError == "stop" {
				return 2
			}
			hadError = true
			continue
		}

		if err != nil && err != io.EOF {
			errMsgTo(errOut, "Error reading input: %s", err)
			return 3
		}

		if len(bytes.TrimSpace(line)) == 0 {
			if finalRecord {
				break
			}
			continue
		}

		value, ok := decodeLine(line, errOut, lineNo)
		if !ok {
			if onError == "stop" {
				return 2
			}
			hadError = true
			if finalRecord {
				break
			}
			continue
		}

		result, searchErr := compiled.Search(value)
		if searchErr != nil {
			errMsgTo(errOut, "Error evaluating JMESPath expression: %s (line %d)", searchErr, lineNo)
			if onError == "stop" {
				return 2
			}
			hadError = true
			if finalRecord {
				break
			}
			continue
		}

		encoded, marshalErr := json.Marshal(result)
		if marshalErr != nil {
			errMsgTo(errOut, "Error marshalling result to JSON: %s (line %d)", marshalErr, lineNo)
			return 3
		}
		if writeErr := writeResult(out, encoded); writeErr != nil {
			errMsgTo(errOut, "Error writing output: %s", writeErr)
			return 3
		}

		if finalRecord {
			break
		}
	}
	if hadError {
		return 2
	}
	return 0
}

// readRecordLine reads one record from r, terminated by LF or by EOF for a
// final line without a trailing newline. The returned line excludes the LF or
// CRLF terminator and is truncated to maxRecordBytes+1 bytes so an overlong
// record is never fully accumulated in memory. It returns overlong=true when the
// record exceeds maxRecordBytes bytes, in which case the remainder of the record
// has already been read and discarded.
func readRecordLine(r *bufio.Reader, maxRecordBytes int) (line []byte, overlong bool, err error) {
	for {
		frag, err := r.ReadSlice('\n')
		if err == nil {
			line, overlong = appendBounded(line, trimLineTerminator(frag), maxRecordBytes)
			return line, overlong, nil
		}
		if err == bufio.ErrBufferFull {
			line, overlong = appendBounded(line, frag, maxRecordBytes)
			continue
		}
		// io.EOF (final partial line) or a genuine read error.
		if len(frag) > 0 {
			line, overlong = appendBounded(line, frag, maxRecordBytes)
		}
		return line, overlong, err
	}
}

// appendBounded appends frag to line while keeping at most maxRecordBytes+1
// bytes, so an overlong record is detected without retaining its full contents.
// It returns the updated line and whether the record has exceeded maxRecordBytes.
func appendBounded(line, frag []byte, maxRecordBytes int) ([]byte, bool) {
	if len(line) > maxRecordBytes {
		return line, true
	}
	room := maxRecordBytes + 1 - len(line)
	if room > len(frag) {
		room = len(frag)
	}
	line = append(line, frag[:room]...)
	return line, len(line) > maxRecordBytes
}

// trimLineTerminator removes a trailing LF or CRLF from a line fragment that
// ends with a newline, so record length is measured without the terminator.
func trimLineTerminator(b []byte) []byte {
	if len(b) > 0 && b[len(b)-1] == '\n' {
		b = b[:len(b)-1]
		if len(b) > 0 && b[len(b)-1] == '\r' {
			b = b[:len(b)-1]
		}
	}
	return b
}

// decodeLine strictly decodes line as exactly one JSON document. It returns the
// decoded value and ok=true only when the line is a single JSON value with no
// trailing data. Bad JSON, multiple JSON values on one line, and trailing
// garbage are all reported to errOut with the physical line number and return
// ok=false.
func decodeLine(line []byte, errOut io.Writer, lineNo int) (interface{}, bool) {
	dec := json.NewDecoder(bytes.NewReader(line))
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
