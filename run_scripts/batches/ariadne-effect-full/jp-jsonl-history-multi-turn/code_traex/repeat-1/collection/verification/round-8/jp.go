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
	app := cli.NewApp()
	app.Name = "jp"
	app.Version = version
	app.Usage = "jp [<options>] <expression>"
	app.Author = ""
	app.Email = ""
	app.Flags = appFlags()
	app.Action = runMainAndExit

	if err := app.Run(os.Args); err != nil {
		// Flag parsing errors (for example an invalid --max-record-bytes value)
		// are printed by the CLI library as "Incorrect Usage." and returned
		// here; surface them as a usage-error exit code.
		os.Exit(1)
	}
}

// appFlags returns the CLI flags shared by main and the tests.
func appFlags() []cli.Flag {
	return []cli.Flag{
		cli.BoolFlag{
			Name:  "compact, c",
			Usage: "Produce compact JSON output that omits nonessential whitespace.",
		},
		cli.BoolFlag{
			Name:  "jsonl",
			Usage: "Read input as JSON Lines: one JSON document per line, one result per line.",
		},
		cli.StringFlag{
			Name:  "on-error",
			Value: "stop",
			Usage: "When --jsonl is set, how to handle a bad record: stop (default) or skip.",
		},
		cli.IntFlag{
			Name:  "max-record-bytes",
			Value: defaultMaxRecordBytes,
			Usage: "When --jsonl is set, the maximum record length in bytes (1..67108864).",
		},
		cli.StringFlag{
			Name:  "filename, f",
			Usage: "Read input JSON from a file instead of stdin.",
		},
		cli.StringFlag{
			Name:  "expr-file, e",
			Usage: "Read JMESPath expression from the specified file.",
		},
		cli.StringFlag{
			Name:  "query-alias",
			Usage: "When --jsonl is set, use a named query alias (alias_k037, alias_k081, alias_k109) instead of an expression.",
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
	}
}

func runMainAndExit(c *cli.Context) {
	os.Exit(runMain(c))
}

func errMsg(msg string, a ...interface{}) int {
	fmt.Fprintf(os.Stderr, msg, a...)
	fmt.Fprintln(os.Stderr)
	return 1
}

// queryAliases maps the supported --query-alias names to their JMESPath
// expressions. Only these three aliases are supported; any other name (even one
// that appears in the original reference table) is rejected as unknown. The
// values must match the reference table character for character.
var queryAliases = map[string]string{
	"alias_k037": "record.payload.f_7c63307562bc291e9770d2643d3e8dbc",
	"alias_k081": "record.payload.f_c8720bffcec25512f88bd5f401cb0ed0",
	"alias_k109": "record.payload.f_969998fa68ffb5e4c030958b7bf68743",
}

// resolveQueryAlias returns the JMESPath expression for a supported
// --query-alias name and a zero exit code, or an empty expression and exit code
// 1 for an unknown alias.
func resolveQueryAlias(alias string) (string, int) {
	expr, ok := queryAliases[alias]
	if !ok {
		return "", 1
	}
	return expr, 0
}

func runMain(c *cli.Context) int {
	alias := c.String("query-alias")
	// --query-alias only applies to --jsonl mode. Reject it in the legacy
	// (single-document) mode as a usage error.
	if alias != "" && !c.Bool("jsonl") {
		return errMsg("--query-alias can only be used with --jsonl")
	}
	// --on-error and --max-record-bytes only apply to --jsonl mode. Reject an
	// explicit use of either flag in the legacy (single-document) mode as a
	// usage error; leaving them unset keeps the legacy behavior unchanged.
	if !c.Bool("jsonl") && (c.IsSet("on-error") || c.IsSet("max-record-bytes")) {
		return errMsg("--on-error and --max-record-bytes can only be used with --jsonl")
	}
	if c.Bool("jsonl") {
		// --jsonl mode supports neither AST output nor unquoted string output;
		// both are usage errors. --unquoted=false is not enabled, so it is
		// allowed and the legacy single-document behavior is unchanged.
		if c.Bool("ast") {
			return errMsg("--ast cannot be used with --jsonl")
		}
		if c.Bool("unquoted") {
			return errMsg("--unquoted cannot be used with --jsonl")
		}
		// The expression must come from exactly one source: a positional
		// argument, -e/--expr-file, or --query-alias. Providing more than one is
		// a usage error rather than silently ignoring one of them.
		hasExprFile := c.String("expr-file") != ""
		hasPositional := len(c.Args()) > 0
		if hasExprFile && hasPositional {
			return errMsg("Cannot provide both an expression argument and -e/--expr-file")
		}
		if alias != "" && (hasPositional || hasExprFile) {
			return errMsg("Cannot provide both --query-alias and an expression argument or -e/--expr-file")
		}
	}
	var expression string
	if alias != "" {
		var code int
		expression, code = resolveQueryAlias(alias)
		if code != 0 {
			return errMsg("Unknown --query-alias: %q", alias)
		}
	} else if c.String("expr-file") != "" {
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
