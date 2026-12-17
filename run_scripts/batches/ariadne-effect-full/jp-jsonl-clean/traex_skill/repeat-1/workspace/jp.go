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

const (
	defaultMaxRecordBytes = 10485776
	maxRecordBytesLimit   = 67108864
)

// Overridable process-wide streams, kept as variables so that tests can
// redirect input and output without spawning subprocesses.
var (
	stdin  io.Reader = os.Stdin
	stdout io.Writer = os.Stdout
	stderr io.Writer = os.Stderr
)

func main() {
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = jpFlags()
	app.Action = runMainAndExit

	if err := app.Run(os.Args); err != nil {
		os.Exit(1)
	}
}

func jpFlags() []cli.Flag {
	return []cli.Flag{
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
			Usage: "Read newline-delimited JSON values (one per line) and evaluate the expression against each one.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "How to handle a bad line in --jsonl mode: stop (default) or skip.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "Maximum length in bytes of a single JSON Lines record (default 10485776).",
		},
	}
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	return errMsgWriter(stderr, msg, a...)
}

func errMsgWriter(w io.Writer, msg string, a ...interface{}) int {
	fmt.Fprintf(w, msg, a...)
	fmt.Fprintln(w)
	return 1
}

func runMain(c *cli.Context) int {
	if code := validateOptions(c); code != 0 {
		return code
	}

	expression, code := readExpression(c)
	if code != 0 {
		return code
	}

	if c.Bool("jsonl") {
		return runJSONLFromContext(c, expression)
	}
	if c.Bool("ast") {
		return runAST(expression)
	}
	return runLegacyFromContext(c, expression)
}

func validateOptions(c *cli.Context) int {
	if !c.Bool("jsonl") {
		if c.IsSet("on-error") {
			return errMsg("--on-error can only be used with --jsonl.")
		}
		if c.IsSet("max-record-bytes") {
			return errMsg("--max-record-bytes can only be used with --jsonl.")
		}
		return 0
	}
	if c.Bool("ast") {
		return errMsg("--jsonl cannot be combined with --ast.")
	}
	if c.Bool("unquoted") {
		return errMsg("--jsonl cannot be combined with --unquoted.")
	}
	onErr := c.String("on-error")
	if onErr != "stop" && onErr != "skip" {
		return errMsg("Invalid value for --on-error: %q (must be \"stop\" or \"skip\").", onErr)
	}
	maxBytes := c.Int("max-record-bytes")
	if maxBytes < 1 || maxBytes > maxRecordBytesLimit {
		return errMsg("Invalid value for --max-record-bytes: %d (must be between 1 and %d).", maxBytes, maxRecordBytesLimit)
	}
	return 0
}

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

func runAST(expression string) int {
	return runASTWriter(expression, stdout, stderr)
}

func runASTWriter(expression string, out, errOut io.Writer) int {
	parser := jmespath.NewParser()
	parsed, err := parser.Parse(expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsgWriter(errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		}
		return errMsgWriter(errOut, "%s", err)
	}
	fmt.Fprintln(out, "")
	fmt.Fprintf(out, "%s\n", parsed)
	return 0
}

type legacyConfig struct {
	expression string
	input      io.Reader
	compact    bool
	unquoted   bool
	out        io.Writer
	errOut     io.Writer
}

func runLegacyFromContext(c *cli.Context, expression string) int {
	cfg := legacyConfig{
		expression: expression,
		compact:    c.Bool("compact"),
		unquoted:   c.Bool("unquoted"),
		out:        stdout,
		errOut:     stderr,
	}
	if c.String("filename") != "" {
		f, err := os.Open(c.String("filename"))
		if err != nil {
			return errMsg("Error opening input file: %s", err)
		}
		defer f.Close()
		cfg.input = f
	} else {
		cfg.input = stdin
	}
	return runLegacy(cfg)
}

func runLegacy(cfg legacyConfig) int {
	var input interface{}
	decoder := json.NewDecoder(cfg.input)
	if err := decoder.Decode(&input); err != nil {
		errMsgWriter(cfg.errOut, "Error parsing input json: %s\n", err)
		return 2
	}
	result, err := jmespath.Search(cfg.expression, input)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsgWriter(cfg.errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		}
		return errMsgWriter(cfg.errOut, "Error evaluating JMESPath expression: %s", err)
	}
	converted, isString := result.(string)
	if cfg.unquoted && isString {
		cfg.out.Write([]byte(converted))
	} else {
		var toJSON []byte
		if cfg.compact {
			toJSON, err = json.Marshal(result)
		} else {
			toJSON, err = json.MarshalIndent(result, "", "  ")
		}
		if err != nil {
			errMsgWriter(cfg.errOut, "Error marshalling result to JSON: %s\n", err)
			return 3
		}
		cfg.out.Write(toJSON)
	}
	cfg.out.Write([]byte("\n"))
	return 0
}
