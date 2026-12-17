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
			Usage: "Read newline-delimited JSON (one document per line) from stdin or --filename and write one compact JSON result per input line.",
		},
	}
	app.Action = runMainAndExit

	app.Run(os.Args)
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

func runJSONL(c *cli.Context, expression string) int {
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
	return runJSONLPipeline(expression, in, os.Stdout, os.Stderr)
}

// runJSONLPipeline compiles the JMESPath expression once and evaluates it
// against each line of newline-delimited JSON read from in.  It returns a
// process exit code.
func runJSONLPipeline(expression string, in io.Reader, out, errOut io.Writer) int {
	compiled, err := jmespath.Compile(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsgCode(errOut, 1, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsgCode(errOut, 1, "%s", err)
	}
	return runJSONLReader(compiled, in, out, errOut)
}

// runJSONLReader writes one compact JSON result to out per non-blank input
// line.  Blank lines are skipped but still advance the physical line counter.
// Results are written as soon as each line is read, so streaming input that
// remains open still yields complete records immediately.
func runJSONLReader(compiled *jmespath.JMESPath, in io.Reader, out, errOut io.Writer) int {
	reader := bufio.NewReader(in)
	lineNum := 0
	for {
		line, readErr := reader.ReadBytes('\n')
		if len(line) > 0 {
			lineNum++
			if content, ok := jsonlContent(line); ok {
				if code := writeJSONLResult(compiled, content, lineNum, out, errOut); code != 0 {
					return code
				}
			}
		}
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			return errMsgCode(errOut, 2, "Error reading input: %s", readErr)
		}
	}
	return 0
}

// jsonlContent strips a trailing newline and optional carriage return from a
// line and reports whether the remaining content is non-blank.
func jsonlContent(line []byte) ([]byte, bool) {
	if n := len(line); n > 0 && line[n-1] == '\n' {
		line = line[:n-1]
	}
	if n := len(line); n > 0 && line[n-1] == '\r' {
		line = line[:n-1]
	}
	for _, c := range line {
		switch c {
		case ' ', '\t', '\r', '\n', '\v', '\f':
		default:
			return line, true
		}
	}
	return nil, false
}

func writeJSONLResult(compiled *jmespath.JMESPath, line []byte, lineNum int, out, errOut io.Writer) int {
	var input interface{}
	if err := json.Unmarshal(line, &input); err != nil {
		return errMsgCode(errOut, 2, "Error parsing input json on line %d: %s", lineNum, err)
	}
	result, err := compiled.Search(input)
	if err != nil {
		return errMsgCode(errOut, 1, "Error evaluating JMESPath expression on line %d: %s", lineNum, err)
	}
	toJSON, err := json.Marshal(result)
	if err != nil {
		return errMsgCode(errOut, 3, "Error marshalling result to JSON: %s", err)
	}
	out.Write(toJSON)
	out.Write([]byte("\n"))
	return 0
}
