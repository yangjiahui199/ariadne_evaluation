package main

import (
	"encoding/json"
	"fmt"
	"io"
	"io/ioutil"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

const version = "0.2.1"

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
			Usage: "Process newline-delimited JSON values, evaluating the expression against each value.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Usage: "When --jsonl is used, control how invalid records are handled: stop or skip.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Usage: "When --jsonl is used, the maximum size in bytes of a single input record.",
		},
	}
	app.Action = runMainAndExit

	return app
}

func main() {
	newApp().Run(os.Args)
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

	// --on-error and --max-record-bytes only make sense in --jsonl mode.
	if !jsonl {
		if c.IsSet("on-error") {
			return errMsg("The --on-error option can only be used with --jsonl.")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("The --max-record-bytes option can only be used with --jsonl.")
		}
	} else {
		if c.Bool("ast") {
			return errMsg("The --ast option cannot be used with --jsonl.")
		}
		if c.Bool("unquoted") {
			return errMsg("The --unquoted option cannot be used with --jsonl.")
		}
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
		onError := c.String("on-error")
		if onError == "" {
			onError = "stop"
		}
		if onError != "stop" && onError != "skip" {
			return errMsg("Invalid --on-error value %q: must be \"stop\" or \"skip\".", onError)
		}
		maxBytes := c.Int("max-record-bytes")
		if !c.IsSet("max-record-bytes") {
			maxBytes = defaultMaxRecordBytes
		}
		if maxBytes < minMaxRecordBytes || maxBytes > maxMaxRecordBytes {
			return errMsg("Invalid --max-record-bytes value %d: must be between %d and %d.",
				maxBytes, minMaxRecordBytes, maxMaxRecordBytes)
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
		return runJSONL(expression, in, os.Stdout, os.Stderr, onError, maxBytes)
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
