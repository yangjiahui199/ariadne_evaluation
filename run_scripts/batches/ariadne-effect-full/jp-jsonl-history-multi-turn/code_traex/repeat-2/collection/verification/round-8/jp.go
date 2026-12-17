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

// queryAliases maps each supported --query-alias name to its JMESPath
// expression. The expressions are copied verbatim from the alias table in the
// first message of this session; only these three aliases are supported.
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
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Process newline-delimited JSON records, one record per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a per-record error in --jsonl mode: \"stop\" (default) or \"skip\".",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: 1048576,
			Usage: "Maximum record size in bytes for --jsonl mode (1..67108864).",
		},
		cli.StringFlag{
			Name:  "filename, f",
			Usage: "Read input JSON from a file instead of stdin.",
		},
		cli.StringFlag{
			Name:  "expr-file, e",
			Usage: "Read JMESPath expression from the specified file.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In --jsonl mode, select a predefined JMESPath expression by alias (alias_k037, alias_k081 or alias_k109).",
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
	queryAlias := c.String("query-alias")
	if !jsonl {
		if c.IsSet("on-error") {
			return errMsg("Error: --on-error is only valid in --jsonl mode.")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("Error: --max-record-bytes is only valid in --jsonl mode.")
		}
		if c.IsSet("query-alias") {
			return errMsg("Error: --query-alias is only valid in --jsonl mode.")
		}
	}
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Error: invalid value %q for --on-error: must be \"stop\" or \"skip\".", onError)
	}
	maxRecordBytes := c.Int("max-record-bytes")
	if maxRecordBytes < 1 || maxRecordBytes > 67108864 {
		return errMsg("Error: invalid value %d for --max-record-bytes: must be between 1 and 67108864.", maxRecordBytes)
	}
	if jsonl {
		// --jsonl accepts exactly one expression source: a positional argument,
		// -e/--expr-file or --query-alias, but never more than one.
		if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Error: --expr-file and a positional expression cannot be used together.")
		}
		if queryAlias != "" {
			if c.String("expr-file") != "" {
				return errMsg("Error: --query-alias and --expr-file cannot be used together.")
			}
			if len(c.Args()) > 0 {
				return errMsg("Error: --query-alias and a positional expression cannot be used together.")
			}
		}
		// --ast and --unquoted conflict with --jsonl's per-line compact JSON
		// output. --unquoted conflicts only when it is actually enabled, so an
		// explicit --unquoted=false keeps --jsonl working unchanged.
		if c.Bool("ast") {
			return errMsg("Error: --ast cannot be used together with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("Error: --unquoted cannot be used together with --jsonl.")
		}
	}
	var expression string
	if queryAlias != "" {
		var ok bool
		expression, ok = queryAliases[queryAlias]
		if !ok {
			return errMsg("Error: unknown value %q for --query-alias: only alias_k037, alias_k081 and alias_k109 are supported.", queryAlias)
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

// runJSONL handles the --jsonl mode: read newline-delimited JSON records one
// line at a time, apply the compiled expression to each, and write one compact
// JSON line per record in input order. The expression is compiled exactly once
// before any input is read.
func runJSONL(c *cli.Context, expression string) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("Error compiling JMESPath expression: %s", err)
	}
	var reader io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			errMsg("Error opening input file: %s\n", err)
			return 3
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}
	return processJSONL(compiled, reader, os.Stdout, os.Stderr, c.String("on-error") == "skip", c.Int("max-record-bytes"))
}

// processJSONL processes newline-delimited JSON records from in. Each record is
// written as one compact JSON line to out in input order, including null
// results. Blank lines are skipped but still advance the physical line number.
// It supports LF, CRLF and a final line without a trailing newline. Empty input
// produces no output and returns 0.
//
// Each record's byte length (excluding the LF or CRLF terminator) is checked
// against maxRecordBytes before it is parsed or classified as blank: exactly
// maxRecordBytes bytes are allowed, while one more byte is a record error. An
// overlong line never accumulates more than maxRecordBytes content bytes in
// memory.
//
// skipErrors controls how a per-record error is handled: when false ("stop"),
// processing stops at the first bad record and returns 2, keeping whatever has
// already been written; when true ("skip"), the bad record is skipped and the
// remaining records are still processed, but the final status is 2 if any
// record error occurred. Stream read/write errors always stop processing and
// return 3, regardless of skipErrors. A clean run returns 0.
func processJSONL(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer, skipErrors bool, maxRecordBytes int) int {
	report := func(code int, msg string, a ...interface{}) int {
		fmt.Fprintf(errOut, msg, a...)
		fmt.Fprintln(errOut)
		return code
	}
	reader := bufio.NewReader(in)
	lineNumber := 0
	sawRecordError := false
	for {
		line, overlong, readErr := readRecordLine(reader, maxRecordBytes)
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			return report(3, "Error reading input: %s", readErr)
		}
		lineNumber++
		if overlong {
			sawRecordError = true
			report(2, "Error parsing input json (line %d): record exceeds --max-record-bytes (%d)", lineNumber, maxRecordBytes)
			if !skipErrors {
				return 2
			}
			continue
		}
		if strings.TrimSpace(string(line)) == "" {
			// Blank line: no output, but still counted above.
			continue
		}
		var record interface{}
		if err := json.Unmarshal(line, &record); err != nil {
			sawRecordError = true
			report(2, "Error parsing input json (line %d): %s", lineNumber, err)
		} else {
			result, err := compiled.Search(record)
			if err != nil {
				sawRecordError = true
				report(2, "Error evaluating JMESPath expression (line %d): %s", lineNumber, err)
			} else {
				marshaled, err := json.Marshal(result)
				if err != nil {
					return report(3, "Error marshalling result to JSON (line %d): %s", lineNumber, err)
				}
				if _, err := out.Write(marshaled); err != nil {
					return report(3, "Error writing output: %s", err)
				}
				if _, err := out.Write([]byte("\n")); err != nil {
					return report(3, "Error writing output: %s", err)
				}
			}
		}
		if sawRecordError && !skipErrors {
			return 2
		}
	}
	if sawRecordError {
		return 2
	}
	return 0
}

// readRecordLine reads one physical line from reader and returns its content
// with a single trailing LF or CRLF terminator removed. The content is measured
// in raw bytes; a '\r' immediately before '\n' (or a lone trailing '\r' on a
// final unterminated line) belongs to the terminator and is not counted. Only
// up to maxLen content bytes are retained: once a line grows beyond maxLen,
// overlong is set and the rest of the line is read and discarded in bounded
// chunks (never accumulated), so the next call starts at the next line.
//
// The returned err is io.EOF only when the end of input is reached without
// reading any bytes for a new line; a final unterminated line is returned with
// a nil error. A non-EOF error aborts reading and should stop processing.
func readRecordLine(reader *bufio.Reader, maxLen int) (content []byte, overlong bool, err error) {
	var buf []byte
	overlong = false
	pendingCR := false
	readAny := false
	for {
		b, err := reader.ReadByte()
		if err != nil {
			if err == io.EOF {
				if !readAny {
					return nil, false, io.EOF
				}
				// A pending '\r' at EOF is the trailing CR of the final line
				// and is dropped, matching the CRLF terminator stripping.
				return buf, overlong, nil
			}
			return buf, overlong, err
		}
		readAny = true
		if b == '\n' {
			// A pending '\r' belongs to the CRLF terminator and is dropped.
			return buf, overlong, nil
		}
		if pendingCR {
			// The previous '\r' was real content, not a CRLF terminator.
			pendingCR = false
			if !overlong {
				if len(buf) < maxLen {
					buf = append(buf, '\r')
				} else {
					overlong = true
				}
			}
		}
		if b == '\r' {
			pendingCR = true
			continue
		}
		if !overlong {
			if len(buf) < maxLen {
				buf = append(buf, b)
			} else {
				overlong = true
			}
		}
	}
}
