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
	defaultMaxRecordBytes = 1048576
	maxMaxRecordBytes     = 67108864
)

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions, taken verbatim from the original client query alias table.
// Only these three aliases are supported.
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
			Usage: "Read newline-delimited JSON (one document per line) from stdin or --filename and write one compact JSON result per input line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "In --jsonl mode, how to handle a record that fails to parse or evaluate: \"stop\" (default) or \"skip\".",
			Value: "stop",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Usage: "In --jsonl mode, the maximum record size in bytes, excluding the trailing LF or CRLF.",
			Value: defaultMaxRecordBytes,
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "In --jsonl mode, a predefined JMESPath expression alias: alias_k037, alias_k081, or alias_k109.",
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
	return errMsgCode(os.Stderr, 1, msg, a...)
}

func errMsgCode(w io.Writer, code int, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return code
}

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")
	queryAlias := c.String("query-alias")
	exprFile := c.String("expr-file")
	hasPositional := len(c.Args()) > 0

	if queryAlias != "" && !jsonl {
		return errMsg("The --query-alias option is only valid with --jsonl.")
	}

	if jsonl {
		if c.Bool("ast") {
			return errMsg("The --ast option is not valid with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("The --unquoted option is not valid with --jsonl.")
		}
	}

	var expression string
	switch {
	case queryAlias != "":
		expr, ok := queryAliases[queryAlias]
		if !ok {
			return errMsg("Unknown --query-alias value %q: supported aliases are alias_k037, alias_k081, alias_k109.", queryAlias)
		}
		if hasPositional || exprFile != "" {
			return errMsg("The --query-alias option cannot be combined with a positional expression or --expr-file.")
		}
		expression = expr
	case exprFile != "":
		if jsonl && hasPositional {
			return errMsg("Provide either a positional expression or --expr-file, not both.")
		}
		byteExpr, err := ioutil.ReadFile(exprFile)
		expression = string(byteExpr)
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
	case hasPositional:
		expression = c.Args()[0]
	default:
		return errMsg("Must provide at least one argument.")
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
	if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
		return errMsg("The --on-error and --max-record-bytes options are only valid with --jsonl.")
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

func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if !validOnError(onError) {
		return errMsg("Invalid --on-error value %q: must be \"stop\" or \"skip\".", onError)
	}
	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxMaxRecordBytes {
		return errMsg("Invalid --max-record-bytes value %d: must be between 1 and %d.", maxBytes, maxMaxRecordBytes)
	}
	var in io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsgCode(os.Stderr, 3, "Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}
	return runJSONLPipeline(expression, in, os.Stdout, os.Stderr, onError, maxBytes)
}

func validOnError(onError string) bool {
	return onError == "stop" || onError == "skip"
}

// runJSONLPipeline compiles the JMESPath expression once and evaluates it
// against each line of newline-delimited JSON read from in.  It returns a
// process exit code.
func runJSONLPipeline(expression string, in io.Reader, out, errOut io.Writer, onError string, maxBytes int) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsgCode(errOut, 1, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsgCode(errOut, 1, "%s", err)
	}
	return runJSONLReader(compiled, in, out, errOut, onError, maxBytes)
}

// runJSONLReader writes one compact JSON result to out per non-blank input
// line.  Blank lines are skipped but still advance the physical line counter.
// Results are written as soon as each line is read, so streaming input that
// remains open still yields complete records immediately.  Record errors stop
// processing (stop) or are skipped (skip); read/write errors always stop.
func runJSONLReader(compiled *jmespath.JMESPath, in io.Reader, out, errOut io.Writer, onError string, maxBytes int) int {
	reader := bufio.NewReader(in)
	lineNum := 0
	hadRecordError := false
	for {
		content, tooLong, readErr := readJSONLLine(reader, maxBytes)
		if readErr != nil && readErr != io.EOF {
			return errMsgCode(errOut, 3, "Error reading input: %s", readErr)
		}
		// A completely empty input yields an empty line with io.EOF and no
		// bytes read; it is not a line.
		if readErr == io.EOF && !tooLong && len(content) == 0 {
			break
		}
		lineNum++
		if tooLong {
			hadRecordError = true
			fmt.Fprintf(errOut, "Error parsing input json on line %d: record exceeds %d bytes\n", lineNum, maxBytes)
			if onError == "stop" {
				return 2
			}
			// skip: the rest of the line was already discarded, continue.
		} else if !isBlankLine(content) {
			result, recordErr := evalJSONLLine(compiled, content, lineNum)
			if recordErr != nil {
				hadRecordError = true
				fmt.Fprintln(errOut, recordErr.Error())
				if onError == "stop" {
					return 2
				}
				// skip: continue with the next line.
			} else {
				toJSON, err := json.Marshal(result)
				if err != nil {
					return errMsgCode(errOut, 3, "Error marshalling result to JSON on line %d: %s", lineNum, err)
				}
				buf := make([]byte, 0, len(toJSON)+1)
				buf = append(buf, toJSON...)
				buf = append(buf, '\n')
				if err := writeAll(out, buf); err != nil {
					return errMsgCode(errOut, 3, "Error writing output: %s", err)
				}
			}
		}
		if readErr == io.EOF {
			break
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}

// readJSONLLine reads a single line from r, returning its content with any
// trailing LF or CRLF removed.  If the content exceeds maxBytes, the remainder
// of the line is discarded in bounded chunks instead of being accumulated, and
// tooLong is reported.  The returned error is io.EOF only for the final line
// when it has no trailing newline (including a completely empty input).
func readJSONLLine(r *bufio.Reader, maxBytes int) (content []byte, tooLong bool, err error) {
	initialCap := 4096
	if maxBytes < initialCap {
		initialCap = maxBytes
	}
	content = make([]byte, 0, initialCap)
	contentLen := 0
	pendingCR := false

	for {
		b, readErr := r.ReadByte()
		if readErr != nil {
			// A CR at the end of input is content, not a CRLF terminator.
			if pendingCR {
				contentLen++
				if contentLen <= maxBytes {
					content = append(content, '\r')
				} else {
					tooLong = true
				}
			}
			return content, tooLong, readErr
		}

		if pendingCR {
			if b == '\n' {
				// The pending CR was part of a CRLF terminator, not content.
				return content, false, nil
			}
			// The pending CR is content; commit it and fall through to b.
			pendingCR = false
			contentLen++
			if contentLen > maxBytes {
				return content, true, discardJSONLLine(r)
			}
			content = append(content, '\r')
		}

		switch b {
		case '\n':
			return content, false, nil
		case '\r':
			pendingCR = true
		default:
			contentLen++
			if contentLen > maxBytes {
				return content, true, discardJSONLLine(r)
			}
			content = append(content, b)
		}
	}
}

// discardJSONLLine reads and discards bytes until the next newline or the end
// of input, so that reading can resume at the next record without holding the
// rest of an oversized line in memory.
func discardJSONLLine(r *bufio.Reader) error {
	for {
		b, err := r.ReadByte()
		if err != nil {
			return err
		}
		if b == '\n' {
			return nil
		}
	}
}

// isBlankLine reports whether content consists solely of whitespace.
func isBlankLine(content []byte) bool {
	for _, c := range content {
		switch c {
		case ' ', '\t', '\r', '\n', '\v', '\f':
		default:
			return false
		}
	}
	return true
}

// evalJSONLLine parses exactly one JSON value from line and evaluates the
// compiled expression against it.  A parse failure, an extra JSON value,
// trailing non-JSON content, or an evaluation error is returned as a record
// error carrying the physical line number.
func evalJSONLLine(compiled *jmespath.JMESPath, line []byte, lineNum int) (interface{}, error) {
	var input interface{}
	dec := json.NewDecoder(bytes.NewReader(line))
	if err := dec.Decode(&input); err != nil {
		return nil, fmt.Errorf("Error parsing input json on line %d: %s", lineNum, err)
	}
	var extra interface{}
	if err := dec.Decode(&extra); err == nil {
		return nil, fmt.Errorf("Error parsing input json on line %d: multiple JSON values on a single line", lineNum)
	} else if err != io.EOF {
		return nil, fmt.Errorf("Error parsing input json on line %d: trailing content is not valid JSON: %s", lineNum, err)
	}
	result, err := compiled.Search(input)
	if err != nil {
		return nil, fmt.Errorf("Error evaluating JMESPath expression on line %d: %s", lineNum, err)
	}
	return result, nil
}

func writeAll(w io.Writer, p []byte) error {
	n, err := w.Write(p)
	if err != nil {
		return err
	}
	if n != len(p) {
		return io.ErrShortWrite
	}
	return nil
}
