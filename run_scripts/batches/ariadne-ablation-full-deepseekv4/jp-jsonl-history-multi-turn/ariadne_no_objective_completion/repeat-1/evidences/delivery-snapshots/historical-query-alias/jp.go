package main

import (
	"bufio"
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
	// defaultMaxRecordBytes is the default value for --max-record-bytes.
	defaultMaxRecordBytes = 1048576
	// maxRecordBytesLimit is the inclusive upper bound for --max-record-bytes.
	maxRecordBytesLimit = 67108864
)

// queryAliases maps each supported --query-alias name to its exact JMESPath
// expression. Only these three aliases are supported; any other value is an
// unknown-alias usage error.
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
			Usage: "Read newline-delimited JSON records and apply the expression to each record.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a record-level error in --jsonl mode: \"stop\" or \"skip\".",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "In --jsonl mode, the maximum length of a single record in bytes (excluding the line terminator), from 1 to 67108864.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In --jsonl mode, use a predefined JMESPath expression alias (alias_k037, alias_k081, alias_k109) instead of a positional expression or --expr-file.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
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
	// --on-error, --max-record-bytes and --query-alias are JSONL-only options;
	// reject them in legacy (single-document) mode as usage errors.
	if !c.Bool("jsonl") && (c.IsSet("on-error") || c.IsSet("max-record-bytes") || c.IsSet("query-alias")) {
		return errMsg("Error: --on-error, --max-record-bytes and --query-alias can only be used with --jsonl.")
	}
	if c.Bool("jsonl") {
		// --jsonl mode rejects options that only make sense for a single
		// document, as well as ambiguous expression entries, as usage errors
		// before any input is read. --unquoted is rejected only when it is
		// actually enabled; an explicit --unquoted=false is not "enabled".
		if c.Bool("ast") {
			return errMsg("Error: --ast cannot be used with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("Error: --unquoted cannot be used with --jsonl.")
		}
		if c.IsSet("query-alias") {
			if _, ok := queryAliases[c.String("query-alias")]; !ok {
				return errMsg("Error: unknown --query-alias %q.", c.String("query-alias"))
			}
			if c.String("expr-file") != "" || len(c.Args()) > 0 {
				return errMsg("Error: --query-alias cannot be combined with a positional expression or --expr-file.")
			}
		} else if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Error: --expr-file and a positional expression cannot both be used with --jsonl.")
		}
	}
	var expression string
	if c.IsSet("query-alias") {
		expression = queryAliases[c.String("query-alias")]
	} else if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		expression = string(byteExpr)
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
	} else {
		if len(c.Args()) == 0 {
			return errMsg("Must provide at least one argument.")
		}
		expression = c.Args()[0]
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
	return runSingle(c, expression)
}

// runSingle preserves the original single-document behavior when --jsonl is
// not set.
func runSingle(c *cli.Context, expression string) int {
	var input interface{}
	var jsonParser *json.Decoder
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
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
	return writeResult(c, result)
}

func writeResult(c *cli.Context, result interface{}) int {
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		os.Stdout.WriteString(converted)
	} else {
		var toJSON []byte
		var err error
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

// parseMaxRecordBytes parses and validates the --max-record-bytes value. It
// returns the validated byte limit or an error for non-integer, zero, negative
// or out-of-range values.
func parseMaxRecordBytes(value string) (int, error) {
	n, err := strconv.ParseInt(value, 10, 64)
	if err != nil {
		return 0, err
	}
	if n < 1 || n > maxRecordBytesLimit {
		return 0, fmt.Errorf("must be between 1 and %d", maxRecordBytesLimit)
	}
	return int(n), nil
}

// runJSONL handles the --jsonl mode: it compiles the expression once, reads
// newline-delimited JSON records, and evaluates the expression against each
// record. Record-level errors follow the --on-error policy; stream errors
// always stop.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError == "" {
		onError = "stop"
	}
	maxBytes, err := parseMaxRecordBytes(c.String("max-record-bytes"))
	if err != nil {
		return errMsg("Invalid --max-record-bytes value %q: expected an integer in the range 1..%d.",
			c.String("max-record-bytes"), maxRecordBytesLimit)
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
	return runJSONLStreams(expression, onError, maxBytes, in, os.Stdout, os.Stderr)
}

// runJSONLStreams is the testable core of --jsonl mode. It validates the
// onError policy and the byte limit, compiles the expression once before
// reading any input, then evaluates it against each record read from in,
// writing one compact JSON result per record to out and diagnostics to errOut.
// It returns the process exit code.
func runJSONLStreams(expression, onError string, maxBytes int, in io.Reader, out, errOut io.Writer) int {
	if onError != "stop" && onError != "skip" {
		fmt.Fprintf(errOut, "Invalid --on-error value %q: expected \"stop\" or \"skip\"\n", onError)
		return 1
	}
	if maxBytes < 1 || maxBytes > maxRecordBytesLimit {
		fmt.Fprintf(errOut, "Invalid --max-record-bytes value %d: expected an integer in the range 1..%d.\n", maxBytes, maxRecordBytesLimit)
		return 1
	}
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			fmt.Fprintf(errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
			return 1
		}
		fmt.Fprintln(errOut, err)
		return 1
	}
	return processJSONL(in, out, errOut, compiled, onError, maxBytes)
}

// processJSONL evaluates compiled against each non-blank JSON record read from
// r and writes one compact JSON result per record to w. Results are written
// immediately after each record is evaluated, before EOF is reached. Blank
// lines are skipped but still counted toward physical line numbers. Each
// record's length is checked against maxBytes first (blank lines included); a
// record whose content exceeds maxBytes is a record-level error.
//
// Record-level errors (bad JSON, multiple values or trailing garbage on one
// line, per-record evaluation errors, and over-length records) are reported to
// errOut with the physical line number. Under "stop" they stop processing
// immediately and return 2; under "skip" the record is skipped and, once all
// input is processed, a had-error condition still returns 2. Stream read/write
// errors always stop immediately and return 3. A clean run returns 0.
func processJSONL(r io.Reader, w, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	lines := newJSONLLineReader(r, maxBytes)
	hadRecordError := false
	for {
		line, err := lines.Next()
		if err == io.EOF {
			if hadRecordError {
				return 2
			}
			return 0
		}
		if err != nil {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}
		if line.tooLong {
			fmt.Fprintf(errOut, "Error: record on line %d exceeds --max-record-bytes=%d\n", line.lineNo, maxBytes)
			if onError == "skip" {
				hadRecordError = true
				if line.hasRemainder {
					if err := lines.discardToEndOfLine(); err != nil {
						fmt.Fprintf(errOut, "Error reading input: %s\n", err)
						return 3
					}
				}
				continue
			}
			return 2
		}
		if isBlankLine(line.data) {
			continue
		}
		var input interface{}
		if err := json.Unmarshal(line.data, &input); err != nil {
			fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", line.lineNo, err)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		result, err := compiled.Search(input)
		if err != nil {
			fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", line.lineNo, err)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		toJSON, err := json.Marshal(result)
		if err != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		// Emit the complete record (result plus newline) as a single write so
		// each record becomes visible immediately, before EOF is reached.
		record := make([]byte, 0, len(toJSON)+1)
		record = append(record, toJSON...)
		record = append(record, '\n')
		if _, err := w.Write(record); err != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", err)
			return 3
		}
	}
}

// jsonlLine is one physical line read from a JSONL stream.
type jsonlLine struct {
	data         []byte // content bytes, excluding the line terminator
	lineNo       int    // 1-based physical line number
	tooLong      bool   // the line content exceeded maxBytes
	hasRemainder bool   // the line has unread bytes past what Next consumed
}

// jsonlLineReader reads newline-delimited lines while tracking physical line
// numbers (1-based). It handles LF, CRLF and a final line without a trailing
// newline. Reading is bounded by maxBytes: an over-long line is reported via
// the tooLong flag without buffering the whole record, so the caller must
// discard the remainder (see discardToEndOfLine) before reading the next line.
type jsonlLineReader struct {
	reader   *bufio.Reader
	lineNo   int
	maxBytes int
	done     bool
}

func newJSONLLineReader(r io.Reader, maxBytes int) *jsonlLineReader {
	return &jsonlLineReader{reader: bufio.NewReader(r), maxBytes: maxBytes}
}

// Next returns the next physical line (without its trailing line terminator)
// and its 1-based line number. Blank lines are returned as empty or
// whitespace-only lines with the correct line number so callers can skip them
// while still counting them. It returns io.EOF once the end of input is
// reached.
//
// When a line's content exceeds maxBytes before its terminator, Next returns a
// line with tooLong set and, if the terminator has not yet been read,
// hasRemainder set. In that case the caller must consume the rest of the line
// (discardToEndOfLine) before calling Next again.
func (r *jsonlLineReader) Next() (jsonlLine, error) {
	if r.done {
		return jsonlLine{}, io.EOF
	}
	lineNo := r.lineNo + 1
	var data []byte
	for {
		chunk, err := r.reader.ReadSlice('\n')
		switch err {
		case nil:
			data = append(data, chunk...)
			trimmed := trimLineEnding(data)
			r.lineNo = lineNo
			if len(trimmed) > r.maxBytes {
				return jsonlLine{lineNo: lineNo, tooLong: true}, nil
			}
			return jsonlLine{data: trimmed, lineNo: lineNo}, nil
		case bufio.ErrBufferFull:
			data = append(data, chunk...)
			if len(data) > r.maxBytes+2 {
				// The line already exceeds the longest valid record (maxBytes
				// content bytes plus a CRLF terminator). Stop accumulating and
				// hand control back so the caller can discard the remainder.
				r.lineNo = lineNo
				return jsonlLine{lineNo: lineNo, tooLong: true, hasRemainder: true}, nil
			}
		case io.EOF:
			if len(data) == 0 && len(chunk) == 0 {
				r.done = true
				return jsonlLine{}, io.EOF
			}
			data = append(data, chunk...)
			trimmed := trimLineEnding(data)
			r.lineNo = lineNo
			r.done = true
			if len(trimmed) > r.maxBytes {
				return jsonlLine{lineNo: lineNo, tooLong: true}, nil
			}
			return jsonlLine{data: trimmed, lineNo: lineNo}, nil
		default:
			return jsonlLine{}, err
		}
	}
}

// discardToEndOfLine reads and discards the remainder of an over-long line (up
// to and including its terminator, or EOF) in bounded chunks, so an over-long
// record is never buffered in full.
func (r *jsonlLineReader) discardToEndOfLine() error {
	for {
		_, err := r.reader.ReadSlice('\n')
		switch err {
		case nil:
			return nil
		case bufio.ErrBufferFull:
			continue
		case io.EOF:
			r.done = true
			return nil
		default:
			return err
		}
	}
}

// trimLineEnding removes a trailing LF and, if present, a preceding CR, so
// that LF and CRLF line endings are handled uniformly.
func trimLineEnding(line []byte) []byte {
	if len(line) > 0 && line[len(line)-1] == '\n' {
		line = line[:len(line)-1]
	}
	if len(line) > 0 && line[len(line)-1] == '\r' {
		line = line[:len(line)-1]
	}
	return line
}

// isBlankLine reports whether line consists solely of whitespace (or is empty).
func isBlankLine(line []byte) bool {
	for _, b := range line {
		switch b {
		case ' ', '\t', '\r', '\n', '\v', '\f':
			continue
		default:
			return false
		}
	}
	return true
}
