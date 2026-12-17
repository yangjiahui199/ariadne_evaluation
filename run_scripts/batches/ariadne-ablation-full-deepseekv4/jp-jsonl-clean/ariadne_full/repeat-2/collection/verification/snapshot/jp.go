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

// The process standard streams are held in package variables so that tests
// can inject in-memory readers and writers without spawning subprocesses.
var (
	stdin  io.Reader = os.Stdin
	stdout io.Writer = os.Stdout
	stderr io.Writer = os.Stderr
)

func main() {
	app := newApp()
	if err := app.Run(os.Args); err != nil {
		fmt.Fprintln(os.Stderr, err)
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
			Usage: "Process each line of input as an independent JSON value, streaming one compact result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a bad line in --jsonl mode: stop (default) or skip.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "Maximum number of bytes allowed per input record in --jsonl mode.",
		},
	}
	app.Action = runMainAndExit
	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(stderr, msg, a...)
	fmt.Fprintln(stderr)
	return 1
}

func runMain(c *cli.Context) int {
	// The --on-error and --max-record-bytes options only apply to --jsonl
	// mode; passing them without --jsonl is an invalid option combination.
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
			return errMsg("--on-error and --max-record-bytes are only valid together with --jsonl.")
		}
	}

	var expression string
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return errMsg("Error opening expression file: %s", err)
		}
		expression = string(byteExpr)
	} else {
		if len(c.Args()) == 0 {
			return errMsg("Must provide at least one argument.")
		}
		expression = c.Args()[0]
	}

	if c.Bool("ast") {
		if c.Bool("jsonl") {
			return errMsg("--jsonl cannot be combined with --ast.")
		}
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
		fmt.Fprintln(stdout, "")
		fmt.Fprintf(stdout, "%s\n", parsed)
		return 0
	}

	if c.Bool("jsonl") {
		return runJsonl(c, expression)
	}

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
		jsonParser = json.NewDecoder(stdin)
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
		io.WriteString(stdout, converted)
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
		stdout.Write(toJSON)
	}
	io.WriteString(stdout, "\n")
	return 0
}
