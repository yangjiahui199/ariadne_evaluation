package main

import (
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/urfave/cli"
	"github.com/jmespath/go-jmespath"
)

const version = "0.2.1"

func main() {
	app := newApp()

	if err := app.Run(os.Args); err != nil {
		os.Exit(1)
	}
}

func newApp() *cli.App {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = []cli.Flag{
		cli.BoolFlag{
			Name:   "compact, c",
			Usage:  "Produce compact JSON output that omits nonessential whitespace.",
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
			Usage: "Process newline-delimited JSON (JSON Lines) input, one record per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "How to handle a bad JSON Lines record: 'stop' (default) or 'skip'.",
			Value: "stop",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Usage: "Maximum length of a single JSON Lines record in bytes (1..67108864; default 10485776).",
			Value: defaultMaxRecordBytes,
		},
	}
	app.Action = runMainAndExit
	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(errOut io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(errOut, msg, a...)
	fmt.Fprintln(errOut)
	return 1
}

func runMain(c *cli.Context) int {
	// The JSON Lines options only make sense in --jsonl mode.
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
			return errMsg(os.Stderr, "--on-error and --max-record-bytes can only be used with --jsonl")
		}
	}

	if c.Bool("jsonl") {
		if c.Bool("ast") {
			return errMsg(os.Stderr, "--jsonl cannot be combined with --ast")
		}
		if c.Bool("unquoted") {
			return errMsg(os.Stderr, "--jsonl cannot be combined with --unquoted (or JP_UNQUOTED)")
		}
		if onError := c.String("on-error"); onError != "stop" && onError != "skip" {
			return errMsg(os.Stderr, "Invalid value for --on-error: %q (expected 'stop' or 'skip')", onError)
		}
		if maxBytes := c.Int("max-record-bytes"); maxBytes < 1 || maxBytes > maxRecordBytesLimit {
			return errMsg(os.Stderr, "Invalid value for --max-record-bytes: %d (expected 1..%d)", maxBytes, maxRecordBytesLimit)
		}
		return runJSONLines(c)
	}

	return runLegacy(c)
}

func runLegacy(c *cli.Context) int {
	expression, code := readExpression(c, os.Stderr)
	if code != 0 {
		return code
	}

	if c.Bool("ast") {
		return runAST(expression, os.Stdout, os.Stderr)
	}

	in, closer, code := openInput(c, os.Stderr)
	if code != 0 {
		return code
	}
	if closer != nil {
		defer closer.Close()
	}

	return runSingle(c, expression, in, os.Stdout, os.Stderr)
}

func readExpression(c *cli.Context, errOut io.Writer) (string, int) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", errMsg(errOut, "Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if len(c.Args()) == 0 {
		return "", errMsg(errOut, "Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

func runAST(expression string, out io.Writer, errOut io.Writer) int {
	parser := jmespath.NewParser()
	parsed, err := parser.Parse(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(errOut, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(errOut, "%s", err)
	}
	fmt.Fprintln(out, "")
	fmt.Fprintf(out, "%s\n", parsed)
	return 0
}

func openInput(c *cli.Context, errOut io.Writer) (io.Reader, io.Closer, int) {
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return nil, nil, errMsg(errOut, "Error opening input file: %s", err)
		}
		return f, f, 0
	}
	return os.Stdin, nil, 0
}

func runSingle(c *cli.Context, expression string, in io.Reader, out io.Writer, errOut io.Writer) int {
	var input interface{}
	if err := json.NewDecoder(in).Decode(&input); err != nil {
		errMsg(errOut, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsg(errOut, "%s\n%s\n",
				syntaxError,
				syntaxError.HighlightLocation())
		}
		return errMsg(errOut, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if c.Bool("unquoted") && isString {
		io.WriteString(out, converted)
	} else {
		var toJSON []byte
		if c.Bool("compact") {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsg(errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		out.Write(toJSON)
	}
	io.WriteString(out, "\n")
	return 0
}
