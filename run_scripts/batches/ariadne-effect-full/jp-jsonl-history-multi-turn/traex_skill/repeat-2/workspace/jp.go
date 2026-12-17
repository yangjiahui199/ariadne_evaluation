package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"
	"strconv"
	"strings"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

const (
	maxRecordBytesDefault = 1048576
	maxRecordBytesMax     = 67108864
)

// queryAliases maps the supported legacy query aliases to their JMESPath
// expressions, taken verbatim from the legacy alias table.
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
			Usage: "Read input as newline-delimited JSON (JSONL), evaluate the expression against each line, and print one compact JSON result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "In JSONL mode, how to handle a record-level error (bad JSON, multiple JSON values, trailing garbage, or an expression evaluation error): \"stop\" (default) stops at the first error, \"skip\" skips the offending record and continues.",
		},
		cli.StringFlag{
			Name:  "max-record-bytes",
			Value: strconv.Itoa(maxRecordBytesDefault),
			Usage: "In JSONL mode, the maximum record size in bytes, not counting the LF or CRLF line terminator. Must be an integer between 1 and 67108864.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In JSONL mode, use a predefined query alias instead of providing an expression. Supported: alias_k037, alias_k081, alias_k109.",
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
	isJSONL := c.Bool("jsonl")
	queryAlias := c.String("query-alias")

	if isJSONL {
		if c.Bool("ast") {
			return errMsg("The --ast option cannot be used with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("The --unquoted option cannot be used with --jsonl.")
		}

		if queryAlias != "" {
			expr, ok := queryAliases[queryAlias]
			if !ok {
				return errMsg("Unknown query alias: %q (supported: alias_k037, alias_k081, alias_k109)", queryAlias)
			}
			if c.String("expr-file") != "" || len(c.Args()) > 0 {
				return errMsg("The --query-alias option cannot be combined with an expression argument or --expr-file.")
			}
			return runJSONL(c, expr)
		}

		if c.String("expr-file") != "" && len(c.Args()) > 0 {
			return errMsg("Cannot provide both an expression argument and --expr-file.")
		}
	} else if c.IsSet("on-error") || c.IsSet("max-record-bytes") || queryAlias != "" {
		return errMsg("The --on-error, --max-record-bytes, and --query-alias options can only be used with --jsonl.")
	}

	var expression string
	if c.String("expr-file") != "" {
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
	if isJSONL {
		return runJSONL(c, expression)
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

// runJSONL evaluates a single compiled JMESPath expression against every line
// of newline-delimited JSON (JSONL) input.  The expression is compiled exactly
// once and reused for each record.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError != "stop" && onError != "skip" {
		return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\")", onError)
	}

	maxBytes, err := strconv.Atoi(c.String("max-record-bytes"))
	if err != nil || maxBytes < 1 || maxBytes > maxRecordBytesMax {
		return errMsg("Invalid value for --max-record-bytes: %q (must be an integer between 1 and %d)", c.String("max-record-bytes"), maxRecordBytesMax)
	}

	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("%s", err)
	}

	var reader io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		reader = f
	} else {
		reader = os.Stdin
	}
	return processJSONL(reader, os.Stdout, os.Stderr, compiled, onError, maxBytes)
}

// processJSONL reads records line by line from r, evaluates compiled against
// each non-blank line, and writes one compact JSON result per line to out.
// Blank lines are skipped but still advance the physical line counter used in
// error messages.  LF, CRLF, and a final line without a trailing newline are
// all supported.  An empty input produces no output and returns 0.
//
// onError controls how record-level errors are handled: "stop" aborts at the
// first record error, "skip" logs it and continues.  In either case a record
// error yields exit code 2.  Stream read/write errors always abort with exit
// code 3.
func processJSONL(r io.Reader, out io.Writer, errOut io.Writer, compiled *jmespath.JMESPath, onError string, maxBytes int) int {
	reader := bufio.NewReader(r)
	lineNum := 0
	hadRecordError := false
	for {
		content, overLimit, err := readRecord(reader, maxBytes)

		if err != nil && err != io.EOF {
			fmt.Fprintf(errOut, "Error reading input: %s\n", err)
			return 3
		}

		// A clean end of input reports nil content and overLimit == false.
		if content == nil && !overLimit {
			break
		}

		lineNum++

		if overLimit {
			fmt.Fprintf(errOut, "Error: record on line %d exceeds max-record-bytes (%d)\n", lineNum, maxBytes)
			hadRecordError = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		if strings.TrimSpace(string(content)) == "" {
			continue
		}

		var input interface{}
		if jsonErr := json.Unmarshal(content, &input); jsonErr != nil {
			fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNum, jsonErr)
			hadRecordError = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		result, searchErr := compiled.Search(input)
		if searchErr != nil {
			fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNum, searchErr)
			hadRecordError = true
			if onError == "stop" {
				return 2
			}
			continue
		}

		toJSON, marshalErr := json.Marshal(result)
		if marshalErr != nil {
			fmt.Fprintf(errOut, "Error marshalling result to JSON: %s\n", marshalErr)
			return 3
		}
		if _, writeErr := out.Write(toJSON); writeErr != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", writeErr)
			return 3
		}
		if _, writeErr := out.Write([]byte("\n")); writeErr != nil {
			fmt.Fprintf(errOut, "Error writing output: %s\n", writeErr)
			return 3
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// readRecord reads a single physical line from r, returning its content with
// the LF or CRLF terminator removed.  The content length is measured in raw
// bytes excluding the terminator.  If that length exceeds maxBytes, overLimit
// is true and the remainder of the line is consumed and discarded in bounded
// chunks rather than accumulated in memory.
//
// err is io.EOF when the underlying stream is exhausted.  A clean end of input
// returns (nil, false, io.EOF); a final line without a trailing newline is
// still returned (with err set to io.EOF) so the caller can process it.
func readRecord(r *bufio.Reader, maxBytes int) (content []byte, overLimit bool, err error) {
	// Buffer at most maxBytes+1 raw bytes: a line that long could still be
	// within the limit once a trailing CR (part of a CRLF terminator) is
	// stripped.  Anything longer is provably over the limit.  Start empty and
	// grow on demand so a large limit does not pre-allocate per line.
	limit := maxBytes + 1
	kept := make([]byte, 0, 0)
	rawCount := 0
	prevByte := byte(0)
	hasPrev := false

	for {
		chunk, readErr := r.ReadSlice('\n')

		newlineIdx := -1
		for i := 0; i < len(chunk); i++ {
			if chunk[i] == '\n' {
				newlineIdx = i
				break
			}
		}

		if newlineIdx >= 0 {
			crlf := false
			if newlineIdx > 0 {
				crlf = chunk[newlineIdx-1] == '\r'
			} else if hasPrev {
				crlf = prevByte == '\r'
			}

			contentLen := rawCount + newlineIdx
			if crlf {
				contentLen--
			}
			if contentLen > maxBytes {
				return nil, true, nil
			}

			content = append(kept, chunk[:newlineIdx]...)
			if crlf && len(content) > 0 && content[len(content)-1] == '\r' {
				content = content[:len(content)-1]
			}
			return content, false, nil
		}

		// No newline in this chunk.
		rawCount += len(chunk)
		if len(kept) < limit {
			if remaining := limit - len(kept); len(chunk) > remaining {
				kept = append(kept, chunk[:remaining]...)
			} else {
				kept = append(kept, chunk...)
			}
		}
		if len(chunk) > 0 {
			prevByte = chunk[len(chunk)-1]
			hasPrev = true
		}

		if readErr == bufio.ErrBufferFull {
			continue
		}
		if readErr == io.EOF {
			// Final line without a trailing newline.  No CRLF stripping applies.
			if rawCount == 0 {
				return nil, false, io.EOF
			}
			if rawCount > maxBytes {
				return nil, true, io.EOF
			}
			return kept, false, io.EOF
		}
		return nil, rawCount > maxBytes, readErr
	}
}
