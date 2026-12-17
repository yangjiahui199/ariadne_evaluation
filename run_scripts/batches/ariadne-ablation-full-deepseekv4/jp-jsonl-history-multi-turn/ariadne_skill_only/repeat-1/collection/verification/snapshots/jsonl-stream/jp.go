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
			Usage: "Read newline-delimited JSON and evaluate the expression against each record, emitting each result as compact JSON.",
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

// jsonlError carries a process exit code together with a user-facing message.
type jsonlError struct {
	code int
	msg  string
}

func (e *jsonlError) Error() string {
	return e.msg
}

// runJSONL implements the --jsonl mode: it reads newline-delimited JSON and
// evaluates the given expression against each record. The expression is
// compiled exactly once and reused for every record.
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
	var input io.Reader
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		input = f
	} else {
		input = os.Stdin
	}
	if err := runJSONLStream(compiled, input, os.Stdout); err != nil {
		je, ok := err.(*jsonlError)
		if !ok {
			je = &jsonlError{code: 1, msg: fmt.Sprintf("Error processing JSONL input: %s", err)}
		}
		fmt.Fprintln(os.Stderr, je.msg)
		return je.code
	}
	return 0
}

// runJSONLStream reads newline-delimited JSON from r, applies the compiled
// expression to each non-blank line, and writes each result as compact JSON
// followed by a newline to w. Blank lines are skipped from output but still
// count toward the physical line number. Each record is written as soon as it
// is complete, so output is streamed while the input remains open.
func runJSONLStream(compiled *jmespath.JMESPath, r io.Reader, w io.Writer) error {
	reader := bufio.NewReader(r)
	lineNum := 0
	for {
		line, err := reader.ReadString('\n')
		if len(line) > 0 {
			line = strings.TrimSuffix(line, "\n")
			line = strings.TrimSuffix(line, "\r")
			lineNum++
			if strings.TrimSpace(line) != "" {
				if err := processJSONLRecord(compiled, line, lineNum, w); err != nil {
					return err
				}
			}
		}
		if err != nil {
			if err == io.EOF {
				return nil
			}
			return &jsonlError{code: 1, msg: fmt.Sprintf("Error reading input: %s", err)}
		}
	}
}

// processJSONLRecord parses a single JSON value, evaluates the compiled
// expression against it, and writes the compact JSON result to w.
func processJSONLRecord(compiled *jmespath.JMESPath, line string, lineNum int, w io.Writer) error {
	var value interface{}
	if err := json.Unmarshal([]byte(line), &value); err != nil {
		return &jsonlError{code: 2, msg: fmt.Sprintf("Error parsing input json on line %d: %s", lineNum, err)}
	}
	result, err := compiled.Search(value)
	if err != nil {
		return &jsonlError{code: 1, msg: fmt.Sprintf("Error evaluating JMESPath expression on line %d: %s", lineNum, err)}
	}
	toJSON, err := json.Marshal(result)
	if err != nil {
		return &jsonlError{code: 3, msg: fmt.Sprintf("Error marshalling result to JSON on line %d: %s", lineNum, err)}
	}
	if _, err := w.Write(toJSON); err != nil {
		return &jsonlError{code: 1, msg: fmt.Sprintf("Error writing output: %s", err)}
	}
	if _, err := w.Write([]byte("\n")); err != nil {
		return &jsonlError{code: 1, msg: fmt.Sprintf("Error writing output: %s", err)}
	}
	return nil
}
