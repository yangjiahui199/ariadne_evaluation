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

const (
	// maxRecordBytesDefault is the default maximum size in bytes of a single
	// JSON Lines record.
	maxRecordBytesDefault = 10485776
	// maxRecordBytesMin and maxRecordBytesMax bound the --max-record-bytes
	// option.
	maxRecordBytesMin = 1
	maxRecordBytesMax = 67108864
)

var appFlags = []cli.Flag{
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
		Usage: "Read newline-delimited JSON records and evaluate the expression against each record.",
	},
	cli.StringFlag{
		Name:  "on-error",
		Value: "stop",
		Usage: "How to handle a bad JSON Lines record: \"stop\" or \"skip\" (default \"stop\").",
	},
	cli.IntFlag{
		Name:  "max-record-bytes",
		Value: maxRecordBytesDefault,
		Usage: "Maximum size in bytes of a single JSON Lines record (1..67108864, default 10485776).",
	},
}

func main() {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = appFlags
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
	jsonl := c.Bool("jsonl")

	if jsonl {
		if onError := c.String("on-error"); onError != "stop" && onError != "skip" {
			return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\").", onError)
		}
		if n := c.Int("max-record-bytes"); n < maxRecordBytesMin || n > maxRecordBytesMax {
			return errMsg("Invalid value for --max-record-bytes: %d (must be between %d and %d).",
				n, maxRecordBytesMin, maxRecordBytesMax)
		}
		if c.Bool("ast") {
			return errMsg("--jsonl cannot be combined with --ast.")
		}
		if c.Bool("unquoted") {
			return errMsg("--jsonl cannot be combined with --unquoted.")
		}
	} else if c.IsSet("on-error") || c.IsSet("max-record-bytes") {
		return errMsg("--on-error and --max-record-bytes can only be used together with --jsonl.")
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
