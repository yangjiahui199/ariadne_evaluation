package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strings"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

// runJSONL implements the --jsonl mode: read one JSON document per line from
// stdin or -f/--filename, evaluate a single compiled JMESPath expression
// against every document, and emit one compact JSON result per line in input
// order. It is the JSONL counterpart of runMain's single-document path.
func runJSONL(c *cli.Context, expression string) int {
	// Compile the JMESPath expression exactly once and reuse it for every
	// input line.
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg("%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg("%s", err)
	}

	var in io.Reader
	if name := c.String("filename"); name != "" {
		f, err := os.Open(name)
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		in = f
	} else {
		in = os.Stdin
	}

	return processJSONL(compiled, in, os.Stdout, os.Stderr)
}

// errMsgTo writes a formatted error message to w and returns a non-zero exit
// code. It mirrors errMsg but lets callers direct the message to a specific
// writer so that the line processing logic stays testable.
func errMsgTo(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return 1
}

// processJSONL consumes JSON Lines from in and writes one compact JSON result
// per line to out. Blank lines are skipped but still advance the physical line
// counter. LF, CRLF and a final line without a newline are all supported. An
// empty input produces no output. Each result is written immediately so that
// output is visible while stdin is still open. A malformed JSON line is
// reported to errOut (including its physical line number) and processing stops
// with a non-zero exit code.
func processJSONL(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer) int {
	reader := bufio.NewReader(in)
	lineNo := 0
	for {
		line, readErr := reader.ReadString('\n')
		if len(line) > 0 {
			lineNo++
			trimmed := strings.TrimRight(line, "\r\n")
			if strings.TrimSpace(trimmed) == "" {
				// Blank line: skip parsing and output.
			} else {
				var data interface{}
				if err := json.Unmarshal([]byte(trimmed), &data); err != nil {
					errMsgTo(errOut, "Error parsing input json on line %d: %s", lineNo, err)
					return 2
				}
				result, err := compiled.Search(data)
				if err != nil {
					return errMsgTo(errOut, "Error evaluating JMESPath expression on line %d: %s", lineNo, err)
				}
				toJSON, err := json.Marshal(result)
				if err != nil {
					return errMsgTo(errOut, "Error marshalling result to JSON on line %d: %s", lineNo, err)
				}
				if _, err := out.Write(toJSON); err != nil {
					return errMsgTo(errOut, "Error writing output: %s", err)
				}
				if _, err := out.Write([]byte("\n")); err != nil {
					return errMsgTo(errOut, "Error writing output: %s", err)
				}
			}
		}
		if readErr != nil {
			if readErr == io.EOF {
				break
			}
			return errMsgTo(errOut, "Error reading input: %s", readErr)
		}
	}
	return 0
}
