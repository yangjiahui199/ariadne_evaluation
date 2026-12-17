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
//
// The --on-error flag controls how a bad record (malformed JSON, more than one
// JSON value on a line, trailing garbage, or an evaluation error) is handled:
// "stop" (the default) keeps already-written output and stops at the first bad
// record; "skip" reports the error and continues with the next line.
func runJSONL(c *cli.Context, expression string) int {
	onError, code := resolveOnError(c.String("on-error"))
	if code != 0 {
		return errMsg("Invalid value for --on-error: %q (expected stop or skip)", c.String("on-error"))
	}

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

	return processJSONL(compiled, in, os.Stdout, os.Stderr, onError)
}

// resolveOnError normalizes the raw --on-error value, returning the resolved
// mode and a non-zero exit code when the value is invalid. An empty value
// (flag absent or set to "") falls back to the stop default.
func resolveOnError(raw string) (string, int) {
	if raw == "" {
		raw = "stop"
	}
	if raw != "stop" && raw != "skip" {
		return "", 1
	}
	return raw, 0
}

// errMsgTo writes a formatted error message to w. It mirrors errMsg but lets
// callers direct the message to a specific writer so that the line processing
// logic stays testable.
func errMsgTo(w io.Writer, msg string, a ...interface{}) {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
}

// processJSONL consumes JSON Lines from in and writes one compact JSON result
// per line to out. Blank lines are skipped but still advance the physical line
// counter. LF, CRLF and a final line without a newline are all supported. An
// empty input produces no output. Each result is written immediately so that
// output is visible while stdin is still open.
//
// Each non-blank line must contain exactly one JSON value. A record error
// (malformed JSON, multiple JSON values, trailing garbage, or an evaluation
// error) is reported to errOut with its physical line number. With onError set
// to "stop", processing stops at the first record error after keeping already
// written output; with "skip", the bad record is skipped and later lines keep
// being processed, but the final exit code is still 2 if any record error
// occurred. Stream read/write errors always stop with exit code 3.
func processJSONL(compiled *jmespath.JMESPath, in io.Reader, out io.Writer, errOut io.Writer, onError string) int {
	reader := bufio.NewReader(in)
	lineNo := 0
	hadRecordError := false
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
					if onError == "stop" {
						return 2
					}
					hadRecordError = true
				} else if result, err := compiled.Search(data); err != nil {
					errMsgTo(errOut, "Error evaluating JMESPath expression on line %d: %s", lineNo, err)
					if onError == "stop" {
						return 2
					}
					hadRecordError = true
				} else {
					toJSON, err := json.Marshal(result)
					if err != nil {
						errMsgTo(errOut, "Error marshalling result to JSON on line %d: %s", lineNo, err)
						if onError == "stop" {
							return 2
						}
						hadRecordError = true
					} else {
						if _, err := out.Write(toJSON); err != nil {
							errMsgTo(errOut, "Error writing output: %s", err)
							return 3
						}
						if _, err := out.Write([]byte("\n")); err != nil {
							errMsgTo(errOut, "Error writing output: %s", err)
							return 3
						}
					}
				}
			}
		}
		if readErr != nil {
			if readErr == io.EOF {
				break
			}
			errMsgTo(errOut, "Error reading input: %s", readErr)
			return 3
		}
	}
	if hadRecordError {
		return 2
	}
	return 0
}
