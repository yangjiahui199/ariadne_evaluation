package main

import (
	"encoding/json"
	"fmt"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

func main() {
	newApp().Run(os.Args)
}

// newApp builds the CLI application with the same flags and action used by
// the real entry point, so tests can exercise runMain through the same flag
// parsing path as production.
func newApp() *cli.App {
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
			Usage: "Read newline-delimited JSON (JSON Lines) records and apply the expression to each record, streaming results as they are produced.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "When --jsonl encounters a bad record, either stop processing (default) or skip the record and continue. Only valid with --jsonl.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: 10485776,
			Usage: "Maximum size in bytes of a single JSON Lines record (1..67108864). Only valid with --jsonl.",
		},
	}
	app.Action = runMainAndExit

	return app
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

func errMsgCode(code int, msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return code
}

// readExpression returns the JMESPath expression from --expr-file or the first
// positional argument, along with a ready-to-use exit code.
func readExpression(c *cli.Context) (string, int) {
	if c.String("expr-file") != "" {
		byteExpr, err := ioutil.ReadFile(c.String("expr-file"))
		if err != nil {
			return "", errMsg("Error opening expression file: %s", err)
		}
		return string(byteExpr), 0
	}
	if len(c.Args()) == 0 {
		return "", errMsg("Must provide at least one argument.")
	}
	return c.Args()[0], 0
}

func runMain(c *cli.Context) int {
	jsonl := c.Bool("jsonl")

	if jsonl {
		if c.Bool("ast") {
			return errMsg("--ast cannot be combined with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be combined with --jsonl.")
		}
		onError := c.String("on-error")
		if onError != "stop" && onError != "skip" {
			return errMsg("Invalid --on-error value %q: must be \"stop\" or \"skip\".", onError)
		}
		maxBytes := c.Int("max-record-bytes")
		if maxBytes < 1 || maxBytes > 67108864 {
			return errMsg("Invalid --max-record-bytes value %d: must be an integer between 1 and 67108864.", maxBytes)
		}

		expression, code := readExpression(c)
		if code != 0 {
			return code
		}
		return runJSONL(c.String("filename"), expression, onError, maxBytes)
	}

	if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
		return errMsg("--on-error and --max-record-bytes require --jsonl.")
	}

	expression, code := readExpression(c)
	if code != 0 {
		return code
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
