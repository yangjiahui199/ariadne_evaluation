package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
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
	defaultMaxRecordBytes = 1048576
	maxRecordBytesLimit   = 67108864
)

// Exit codes used by the --jsonl mode.  Exit code 1 is the generic
// usage/argument error and is returned by errMsg.
const (
	exitOK        = 0
	exitRecordErr = 2
	exitIOErr     = 3
)

// stderr is a package-level writer so tests can capture error output without
// redirecting the process-level os.Stderr.
var stderr io.Writer = os.Stderr

func main() {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = appFlags()
	app.Action = runMainAndExit

	app.Run(os.Args)
}

func appFlags() []cli.Flag {
	return []cli.Flag{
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
			Usage: "Read newline-delimited JSON records (one JSON document per line) and apply the JMESPath expression to each record.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "For --jsonl input: what to do when a record fails (bad JSON, multiple JSON values, trailing garbage, or evaluation error). Valid values are \"stop\" (default) and \"skip\".",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(defaultMaxRecordBytes),
			Usage: "For --jsonl input: maximum record length in bytes, excluding the line terminator (LF or CRLF). Must be between 1 and 67108864.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "For --jsonl input: use a predefined query alias (alias_k037, alias_k081, or alias_k109) instead of an expression. Cannot be combined with an expression argument or --expr-file.",
		},
	}
}

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions.  The expressions are copied character-for-character from the
// old client query alias table provided in the session's first message.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(stderr, msg, a...)
	fmt.Fprintln(stderr)
	return 1
}

func reportSyntaxError(err error) int {
	if syntaxError, ok := err.(jmespath.SyntaxError); ok {
		return errMsg("%s\n%s\n",
			syntaxError,
			syntaxError.HighlightLocation())
	}
	return errMsg("%s", err)
}

func runMain(c *cli.Context) int {
	isJSONL := c.Bool("jsonl")
	exprFile := c.String("expr-file")
	queryAlias := c.String("query-alias")

	if isJSONL {
		if c.Bool("ast") {
			return errMsg("--ast cannot be combined with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be combined with --jsonl")
		}
		if exprFile != "" && len(c.Args()) > 0 {
			return errMsg("provide either an expression argument or --expr-file, not both")
		}
		if queryAlias != "" && (exprFile != "" || len(c.Args()) > 0) {
			return errMsg("--query-alias cannot be combined with an expression argument or --expr-file")
		}
	} else if queryAlias != "" {
		return errMsg("--query-alias is only valid with --jsonl")
	}

	var expression string
	if queryAlias != "" {
		var ok bool
		expression, ok = queryAliases[queryAlias]
		if !ok {
			return errMsg("unknown --query-alias %q (supported: alias_k037, alias_k081, alias_k109)", queryAlias)
		}
	} else if exprFile != "" {
		byteExpr, err := ioutil.ReadFile(exprFile)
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
			return reportSyntaxError(err)
		}
		fmt.Println("")
		fmt.Printf("%s\n", parsed)
		return 0
	}
	if isJSONL {
		onError := c.String("on-error")
		if onError != "stop" && onError != "skip" {
			return errMsg("Invalid --on-error value: %q (must be \"stop\" or \"skip\")", onError)
		}
		maxRecordBytes, err := strconv.Atoi(c.String("max-record-bytes"))
		if err != nil || maxRecordBytes < 1 || maxRecordBytes > maxRecordBytesLimit {
			return errMsg("Invalid --max-record-bytes value: %q (must be an integer between 1 and %d)", c.String("max-record-bytes"), maxRecordBytesLimit)
		}
		return runJSONL(c, expression, onError, maxRecordBytes)
	}
	if c.IsSet("on-error") {
		return errMsg("--on-error is only valid with --jsonl")
	}
	if c.IsSet("max-record-bytes") {
		return errMsg("--max-record-bytes is only valid with --jsonl")
	}
	return runSingle(c, expression)
}

// runJSONL applies the JMESPath expression to each JSON record in a
// newline-delimited stream.  The expression is compiled exactly once and each
// record is evaluated and written as soon as it is read.
func runJSONL(c *cli.Context, expression string, onError string, maxRecordBytes int) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		return reportSyntaxError(err)
	}

	var reader io.Reader
	var f *os.File
	if c.String("filename") != "" {
		f, err = os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}

	return runJSONLStream(reader, compiled, os.Stdout, onError, maxRecordBytes)
}

// decodeRecord parses a single JSON value from line and detects the two ways a
// line can fail after a valid first value: a second JSON value on the same
// line, or trailing non-JSON garbage.  The returned kind is empty on success
// and one of "bad-json", "multiple-values" or "trailing-garbage" on failure.
func decodeRecord(line []byte) (input interface{}, kind string, err error) {
	dec := json.NewDecoder(bytes.NewReader(line))
	if derr := dec.Decode(&input); derr != nil {
		return nil, "bad-json", derr
	}
	var extra interface{}
	if derr := dec.Decode(&extra); derr != io.EOF {
		if derr == nil {
			return nil, "multiple-values", errors.New("expected a single JSON value per line")
		}
		return nil, "trailing-garbage", derr
	}
	return input, "", nil
}

// readRecord reads one logical line from br and returns its content with the
// line terminator (LF or CRLF) removed.  At most maxBytes+1 bytes of a record
// are retained, so an oversized record is never accumulated in full: the excess
// is consumed and discarded in bounded chunks.  The overlong return reports
// whether the record content (excluding the terminator) exceeds maxBytes.  done
// is true when the stream is exhausted with no further data.  Any read error
// other than EOF or ErrBufferFull is returned in err.
func readRecord(br *bufio.Reader, maxBytes int) (content []byte, overlong, done bool, err error) {
	total := 0
	discarded := false
	for {
		chunk, rerr := br.ReadSlice('\n')
		if len(chunk) > 0 {
			hasNL := chunk[len(chunk)-1] == '\n'
			data := chunk
			if hasNL {
				data = chunk[:len(chunk)-1]
			}
			if !discarded {
				remaining := maxBytes + 1 - len(content)
				if len(data) > remaining {
					content = append(content, data[:remaining]...)
					discarded = true
				} else {
					content = append(content, data...)
				}
			}
			total += len(data)
			if hasNL {
				// Strip the CR of a CRLF terminator.
				if len(content) > 0 && content[len(content)-1] == '\r' {
					content = content[:len(content)-1]
				}
				return content, discarded || len(content) > maxBytes, false, nil
			}
		}
		if rerr == bufio.ErrBufferFull {
			continue
		}
		if rerr == io.EOF {
			if len(chunk) == 0 && total == 0 {
				return nil, false, true, nil
			}
			return content, discarded || len(content) > maxBytes, false, nil
		}
		if rerr != nil {
			return content, discarded || len(content) > maxBytes, false, rerr
		}
	}
}

// runJSONLStream reads newline-delimited JSON records from reader, evaluates
// compiled against each record, and writes a compact JSON result per input
// line to out.  Blank lines are skipped for output but still count toward the
// physical line number reported on errors.  LF, CRLF and a final line without
// a trailing newline are all handled.  Empty input produces no output and
// returns exitOK.
//
// onError controls what happens when a record fails (bad JSON, multiple JSON
// values, trailing garbage, evaluation error, or an overlong record): "stop"
// keeps any output already produced, stops at the first failing record and
// returns exitRecordErr; "skip" skips the failing record and keeps going but
// still returns exitRecordErr once the whole stream is consumed if any record
// failed.  Stream read/write errors always stop immediately and return
// exitIOErr.
func runJSONLStream(reader io.Reader, compiled *jmespath.JMESPath, out io.Writer, onError string, maxRecordBytes int) int {
	br := bufio.NewReader(reader)
	lineNo := 0
	hadRecordError := false
	for {
		line, overlong, done, readErr := readRecord(br, maxRecordBytes)
		if readErr != nil {
			errMsg("Error reading input: %s", readErr)
			return exitIOErr
		}
		if done {
			break
		}
		lineNo++

		// The length check happens before the blank-line skip so that an
		// overlong blank line is also reported as a record error.
		if overlong {
			errMsg("Error on line %d: record exceeds %d bytes", lineNo, maxRecordBytes)
			hadRecordError = true
			if onError == "stop" {
				return exitRecordErr
			}
			continue
		}

		// Skip blank lines but keep counting them toward the physical line
		// number.
		if len(bytes.TrimSpace(line)) == 0 {
			continue
		}

		input, parseKind, parseErr := decodeRecord(line)
		if parseErr != nil {
			switch parseKind {
			case "bad-json":
				errMsg("Error parsing input json on line %d: %s", lineNo, parseErr)
			case "multiple-values":
				errMsg("Error parsing input json on line %d: multiple JSON values", lineNo)
			case "trailing-garbage":
				errMsg("Error parsing input json on line %d: trailing data after JSON value: %s", lineNo, parseErr)
			}
			hadRecordError = true
			if onError == "stop" {
				return exitRecordErr
			}
			continue
		}

		result, evalErr := compiled.Search(input)
		if evalErr != nil {
			errMsg("Error evaluating JMESPath expression on line %d: %s", lineNo, evalErr)
			hadRecordError = true
			if onError == "stop" {
				return exitRecordErr
			}
			continue
		}

		toJSON, err := json.Marshal(result)
		if err != nil {
			errMsg("Error marshalling result to JSON on line %d: %s", lineNo, err)
			return exitIOErr
		}
		if _, err := out.Write(toJSON); err != nil {
			errMsg("Error writing output: %s", err)
			return exitIOErr
		}
		if _, err := out.Write([]byte("\n")); err != nil {
			errMsg("Error writing output: %s", err)
			return exitIOErr
		}
	}
	if hadRecordError {
		return exitRecordErr
	}
	return exitOK
}

// runSingle implements the legacy (non --jsonl) mode: decode one JSON value
// and apply the JMESPath expression to it.
func runSingle(c *cli.Context, expression string) int {
	var reader io.Reader
	var f *os.File
	if c.String("filename") != "" {
		var err error
		f, err = os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}
	return runSingleStream(reader, expression, c.Bool("unquoted"), c.Bool("compact"), os.Stdout)
}

func runSingleStream(reader io.Reader, expression string, unquoted, compact bool, out io.Writer) int {
	var input interface{}
	jsonParser := json.NewDecoder(reader)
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
	if unquoted && isString {
		out.Write([]byte(converted))
	} else {
		var toJSON []byte
		if compact {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg("Error marshalling result to JSON: %s\n", err)
			return 3
		}
		out.Write(toJSON)
	}
	out.Write([]byte("\n"))
	return 0
}
