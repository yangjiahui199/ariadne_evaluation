package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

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

// runJSONL handles the --jsonl mode: it compiles the expression once, reads
// newline-delimited JSON records, and evaluates the expression against each
// record. Record-level errors follow the --on-error policy; stream errors
// always stop.
func runJSONL(c *cli.Context, expression string) int {
	onError := c.String("on-error")
	if onError == "" {
		onError = "stop"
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
	return runJSONLStreams(expression, onError, in, os.Stdout, os.Stderr)
}

// runJSONLStreams is the testable core of --jsonl mode. It validates the
// onError policy, compiles the expression once before reading any input, then
// evaluates it against each record read from in, writing one compact JSON
// result per record to out and diagnostics to errOut. It returns the process
// exit code.
func runJSONLStreams(expression, onError string, in io.Reader, out, errOut io.Writer) int {
	if onError != "stop" && onError != "skip" {
		fmt.Fprintf(errOut, "Invalid --on-error value %q: expected \"stop\" or \"skip\"\n", onError)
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
	return processJSONL(in, out, errOut, compiled, onError)
}

// processJSONL evaluates compiled against each non-blank JSON record read from
// r and writes one compact JSON result per record to w. Results are written
// immediately after each record is evaluated, before EOF is reached. Blank
// lines are skipped but still counted toward physical line numbers.
//
// Record-level errors (bad JSON, multiple values or trailing garbage on one
// line, and per-record evaluation errors) are reported to errOut with the
// physical line number. Under "stop" they stop processing immediately and
// return 2; under "skip" the record is skipped and, once all input is
// processed, a had-error condition still returns 2. Stream read/write errors
// always stop immediately and return 3. A clean run returns 0.
func processJSONL(r io.Reader, w, errOut io.Writer, compiled *jmespath.JMESPath, onError string) int {
	lines := newJSONLLineReader(r)
	hadRecordError := false
	for {
		line, lineNo, err := lines.Next()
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
		if isBlankLine(line) {
			continue
		}
		var input interface{}
		if err := json.Unmarshal(line, &input); err != nil {
			fmt.Fprintf(errOut, "Error parsing input json on line %d: %s\n", lineNo, err)
			if onError == "skip" {
				hadRecordError = true
				continue
			}
			return 2
		}
		result, err := compiled.Search(input)
		if err != nil {
			fmt.Fprintf(errOut, "Error evaluating JMESPath expression on line %d: %s\n", lineNo, err)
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

// jsonlLineReader reads newline-delimited lines while tracking physical line
// numbers (1-based). It handles LF, CRLF and a final line without a trailing
// newline, and never imposes a per-line length limit.
type jsonlLineReader struct {
	reader *bufio.Reader
	lineNo int
	done   bool
}

func newJSONLLineReader(r io.Reader) *jsonlLineReader {
	return &jsonlLineReader{reader: bufio.NewReader(r)}
}

// Next returns the next physical line (without its trailing line terminator)
// and its 1-based line number. Blank lines are returned as empty or
// whitespace-only lines with the correct line number so callers can skip them
// while still counting them. It returns io.EOF once the end of input is
// reached.
func (r *jsonlLineReader) Next() ([]byte, int, error) {
	if r.done {
		return nil, r.lineNo, io.EOF
	}
	line, err := r.reader.ReadBytes('\n')
	if err == io.EOF && len(line) == 0 {
		r.done = true
		return nil, r.lineNo, io.EOF
	}
	r.lineNo++
	line = trimLineEnding(line)
	if err == io.EOF {
		r.done = true
		return line, r.lineNo, nil
	}
	if err != nil {
		return nil, r.lineNo, err
	}
	return line, r.lineNo, nil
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
