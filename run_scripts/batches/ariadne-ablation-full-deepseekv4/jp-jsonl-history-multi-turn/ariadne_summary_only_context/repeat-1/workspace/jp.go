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

// Exit codes used by --jsonl mode, per the JSONL error-handling contract.
const (
	exitRecord = 2
	exitIO     = 3
)

// Record length limits for the --jsonl --max-record-bytes option.
const (
	defaultMaxRecordBytes = 1048576
	maxRecordBytesLimit   = 67108864
)

// queryAliases maps the only supported --query-alias names to their JMESPath
// expressions. The expressions are taken verbatim from the legacy client query
// alias table; no other aliases (even ones present in that table) are supported.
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
			Usage: "Read input as JSON Lines (JSONL): one JSON document per line, evaluate the expression against each line, and print one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In --jsonl mode, control how per-record errors are handled: \"stop\" (default) or \"skip\".",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "In --jsonl mode, the maximum record length in bytes. Records longer than this are reported as record errors.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In --jsonl mode, resolve a predefined query alias to its JMESPath expression instead of providing one. Only alias_k037, alias_k081, and alias_k109 are supported.",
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
	// --query-alias is --jsonl-only. Reject it up front in legacy mode before any
	// expression resolution or input is read.
	queryAliasSet := c.IsSet("query-alias")
	if queryAliasSet && !c.Bool("jsonl") {
		return errMsg("--query-alias is only valid with --jsonl")
	}
	// In --jsonl mode the JMESPath expression must come from exactly one entry
	// (a positional argument, -e/--expr-file, or --query-alias), and --ast and an
	// actually enabled --unquoted are unsupported. Validate these before resolving
	// the expression or reading any input; legacy mode keeps its existing
	// semantics (-e wins over a positional expression, --ast/--unquoted behave as
	// before).
	if c.Bool("jsonl") {
		if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Cannot provide both a positional expression and -e/--expr-file with --jsonl")
		}
		if c.Bool("ast") {
			return errMsg("--ast is not valid with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted is not valid with --jsonl")
		}
		if queryAliasSet && (len(c.Args()) > 0 || c.String("expr-file") != "") {
			return errMsg("--query-alias cannot be combined with a positional expression or -e/--expr-file")
		}
	}
	var expression string
	if queryAliasSet {
		var ok bool
		expression, ok = queryAliases[c.String("query-alias")]
		if !ok {
			return errMsg("Unknown --query-alias %q: supported aliases are alias_k037, alias_k081, and alias_k109", c.String("query-alias"))
		}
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
	// --on-error and --max-record-bytes are --jsonl-only options. Reject them in
	// the legacy single-document mode when they are explicitly passed.
	if !c.Bool("jsonl") && (c.IsSet("on-error") || c.IsSet("max-record-bytes")) {
		return errMsg("--on-error and --max-record-bytes are only valid with --jsonl")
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

// runJSONL implements --jsonl mode. It reads input line-by-line from stdin or
// from the -f/--filename file, treating each line as a complete JSON document.
// The JMESPath expression is compiled exactly once and reused for every line.
// The --on-error and --max-record-bytes options are validated before any input
// is read.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Invalid --on-error value %q: must be \"stop\" or \"skip\"", onError)
	}
	rawMaxRecordBytes := c.String("max-record-bytes")
	maxRecordBytes, err := strconv.Atoi(rawMaxRecordBytes)
	if err != nil || maxRecordBytes < 1 || maxRecordBytes > maxRecordBytesLimit {
		return errMsg("Invalid --max-record-bytes value %q: must be an integer between 1 and %d", rawMaxRecordBytes, maxRecordBytesLimit)
	}
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error evaluating JMESPath expression: %s", err)
	}
	var reader *bufio.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = bufio.NewReader(f)
	} else {
		reader = bufio.NewReader(os.Stdin)
	}
	return processJSONL(reader, os.Stdout, os.Stderr, compiled, onError, maxRecordBytes)
}

// processJSONL reads newline-delimited JSON documents from reader, evaluates the
// already-compiled expression against each non-blank line, and writes one compact
// JSON result per line to out, in input order. Blank lines produce no output but
// still advance the physical line number.
//
// Records are read in a bounded fashion: a record whose content (excluding the
// line terminator) exceeds maxRecordBytes is never fully buffered. Per-record
// errors (an overlong record, malformed JSON, multiple JSON values on one line,
// trailing garbage, or a failed evaluation) are reported to errOut with the
// physical line number. In "stop" mode the first such error aborts processing; in
// "skip" mode the offending record is skipped and processing continues, but any
// record error still yields a non-zero result. Stream read/write errors always
// abort processing.
// The returned int is the process exit code: 0 for success, exitRecord for record
// errors, and exitIO for stream read/write errors.
func processJSONL(reader *bufio.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxRecordBytes int) int {
	lineNo := 0
	hadRecordError := false
	for {
		line, overlong, err := readRecord(reader, maxRecordBytes)
		if err != nil && err != io.EOF {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return exitIO
		}
		if err == io.EOF && !overlong && len(line) == 0 {
			// No more records.
			if hadRecordError {
				return exitRecord
			}
			return 0
		}
		lineNo++
		if overlong {
			hadRecordError = true
			fmt.Fprintf(errOut, "Error parsing input json on line %d: record length exceeds %d bytes\n", lineNo, maxRecordBytes)
			if onError == "stop" {
				return exitRecord
			}
		} else if len(bytes.TrimSpace(line)) > 0 {
			code := processJSONLRecord(line, lineNo, out, errOut, compiled)
			if code == exitIO {
				return exitIO
			}
			if code == exitRecord {
				hadRecordError = true
				if onError == "stop" {
					return exitRecord
				}
			}
		}
		if err == io.EOF {
			if hadRecordError {
				return exitRecord
			}
			return 0
		}
	}
}

// processJSONLRecord parses a single input line, evaluates the compiled expression
// against it, and writes one compact JSON result to out. Record errors are reported
// to errOut with the physical line number and return exitRecord; a failure writing
// to out returns exitIO. A clean record returns 0.
func processJSONLRecord(line []byte, lineNo int, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath) int {
	var doc interface{}
	if err := json.Unmarshal(line, &doc); err != nil {
		fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	result, err := compiled.Search(doc)
	if err != nil {
		fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	encoded, err := json.Marshal(result)
	if err != nil {
		fmt.Fprintf(errOut, "Error marshalling result to JSON on line %d: %s\n", lineNo, err)
		return exitRecord
	}
	if _, err := out.Write(encoded); err != nil {
		fmt.Fprintf(errOut, "Error writing output: %s\n", err)
		return exitIO
	}
	if _, err := out.Write([]byte("\n")); err != nil {
		fmt.Fprintf(errOut, "Error writing output: %s\n", err)
		return exitIO
	}
	return 0
}

// readRecord reads one record from r, bounded by maxBytes. A record is the bytes
// up to (but not including) a trailing '\n', a CRLF terminator, or EOF. The line
// terminator ('\n', or the '\r' of CRLF, or a lone trailing '\r' at EOF) is not
// counted toward the record length and not included in the returned content.
//
// If the record content exceeds maxBytes it reports overlong=true, stops
// accumulating the record, and discards the remainder of the line in bounded
// fashion so the caller can continue with the next record. err is io.EOF when the
// input is exhausted (line holds the final, unterminated record, if any), or a
// non-EOF read error otherwise.
func readRecord(r *bufio.Reader, maxBytes int) (line []byte, overlong bool, err error) {
	buf := make([]byte, 0, 4096)
	for {
		b, readErr := r.ReadByte()
		if readErr != nil {
			if readErr == io.EOF {
				// Final record without a trailing newline. A lone trailing '\r'
				// is handled by the '\r' case below, so no stripping is needed.
				return buf, false, io.EOF
			}
			return nil, false, readErr
		}
		switch b {
		case '\n':
			return buf, false, nil
		case '\r':
			// A '\r' may be the CR of a CRLF terminator, a lone terminator at
			// EOF, or ordinary content. Peek at the next byte to decide without
			// counting a CRLF terminator's CR toward the record length.
			next, peekErr := r.Peek(1)
			if peekErr == io.EOF {
				// Lone trailing CR at EOF: a line terminator, excluded.
				return buf, false, io.EOF
			}
			if peekErr != nil {
				return nil, false, peekErr
			}
			if next[0] == '\n' {
				// CRLF terminator: consume the LF and finish the record.
				if _, consumeErr := r.ReadByte(); consumeErr != nil {
					return nil, false, consumeErr
				}
				return buf, false, nil
			}
			// The CR is ordinary content.
			buf = append(buf, b)
		default:
			buf = append(buf, b)
		}
		if len(buf) > maxBytes {
			// Overlong record: stop accumulating and discard the rest of the
			// line without buffering the whole record.
			eof, discardErr := discardToLineEnd(r)
			if discardErr != nil {
				return nil, true, discardErr
			}
			if eof {
				return nil, true, io.EOF
			}
			return nil, true, nil
		}
	}
}

// discardToLineEnd reads and discards bytes from r until it reaches a newline or
// EOF. It consumes one byte at a time so no bytes past the line terminator are
// lost, keeping memory use independent of the discarded record's length. It
// reports whether the discarded remainder ended at EOF rather than a newline.
func discardToLineEnd(r *bufio.Reader) (bool, error) {
	for {
		b, err := r.ReadByte()
		if err != nil {
			if err == io.EOF {
				return true, nil
			}
			return false, err
		}
		if b == '\n' {
			return false, nil
		}
	}
}
