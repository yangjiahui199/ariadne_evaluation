package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"io"
	"os"

	"github.com/jmespath/go-jmespath"
	"github.com/urfave/cli"
)

type jsonlConfig struct {
	expression     string
	input          io.Reader
	onError        string // "stop" or "skip"
	maxRecordBytes int
	out            io.Writer
	errOut         io.Writer
}

func runJSONLFromContext(c *cli.Context, expression string) int {
	cfg := jsonlConfig{
		expression:     expression,
		onError:        c.String("on-error"),
		maxRecordBytes: c.Int("max-record-bytes"),
		out:            stdout,
		errOut:         stderr,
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
	return runJSONL(cfg)
}

func runJSONL(cfg jsonlConfig) int {
	compiled, err := jmespath.Compile(cfg.expression)
	if err != nil {
		if syntaxError, ok := err.(jmespath.SyntaxError); ok {
			return errMsgWriter(cfg.errOut, "%s\n%s\n", syntaxError, syntaxError.HighlightLocation())
		}
		return errMsgWriter(cfg.errOut, "Error compiling JMESPath expression: %s", err)
	}

	br := bufio.NewReader(cfg.input)
	lineNo := 0
	hadBadLine := false
	for {
		record, overLong, err := readJSONLRecord(br, cfg.maxRecordBytes)
		if err == io.EOF {
			break
		}
		if err != nil {
			errMsgWriter(cfg.errOut, "Error reading input: %s", err)
			return 3
		}
		lineNo++

		if overLong {
			hadBadLine = true
			errMsgWriter(cfg.errOut, "Line %d: record exceeds the %d byte limit.", lineNo, cfg.maxRecordBytes)
			if cfg.onError == "stop" {
				break
			}
			continue
		}

		if isBlankLine(record) {
			continue
		}

		var value interface{}
		if err := json.Unmarshal(record, &value); err != nil {
			hadBadLine = true
			errMsgWriter(cfg.errOut, "Line %d: invalid JSON: %s", lineNo, err)
			if cfg.onError == "stop" {
				break
			}
			continue
		}

		result, err := compiled.Search(value)
		if err != nil {
			hadBadLine = true
			errMsgWriter(cfg.errOut, "Line %d: evaluation error: %s", lineNo, err)
			if cfg.onError == "stop" {
				break
			}
			continue
		}

		out, err := json.Marshal(result)
		if err != nil {
			errMsgWriter(cfg.errOut, "Error marshalling result to JSON: %s", err)
			return 3
		}
		out = append(out, '\n')
		if _, err := cfg.out.Write(out); err != nil {
			errMsgWriter(cfg.errOut, "Error writing output: %s", err)
			return 3
		}
	}

	if hadBadLine {
		return 2
	}
	return 0
}

func isBlankLine(record []byte) bool {
	return len(bytes.TrimSpace(record)) == 0
}

func stripTrailingCR(record []byte) []byte {
	if len(record) > 0 && record[len(record)-1] == '\r' {
		return record[:len(record)-1]
	}
	return record
}

func readJSONLRecord(br *bufio.Reader, maxBytes int) (record []byte, overLong bool, err error) {
	var buf []byte
	over := false
	for {
		b, readErr := br.ReadByte()
		if readErr == io.EOF {
			if len(buf) == 0 {
				return nil, false, io.EOF
			}
			return buf, over || len(buf) > maxBytes, nil
		}
		if readErr != nil {
			return nil, false, readErr
		}
		if b == '\n' {
			rec := stripTrailingCR(buf)
			return rec, over || len(rec) > maxBytes, nil
		}
		if over {
			continue
		}
		if len(buf) < maxBytes+1 {
			buf = append(buf, b)
		} else {
			over = true
		}
	}
}
