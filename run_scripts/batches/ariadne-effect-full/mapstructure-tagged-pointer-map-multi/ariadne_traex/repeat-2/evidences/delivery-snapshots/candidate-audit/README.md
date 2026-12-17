# mapstructure [![Godoc](https://godoc.org/github.com/mitchellh/mapstructure?status.svg)](https://godoc.org/github.com/mitchellh/mapstructure)

mapstructure is a Go library for decoding generic map values to structures
and vice versa, while providing helpful error handling.

This library is most useful when decoding values from some data stream (JSON,
Gob, etc.) where you don't _quite_ know the structure of the underlying data
until you read a part of it. You can therefore read a `map[string]interface{}`
and use this library to decode it into the proper underlying native Go
structure.

## Installation

Standard `go get`:

```
$ go get github.com/mitchellh/mapstructure
```

## Usage & Example

For usage and examples see the [Godoc](http://godoc.org/github.com/mitchellh/mapstructure).

The `Decode` function has examples associated with it there.

## But Why?!

Go offers fantastic standard libraries for decoding formats such as JSON.
The standard method is to have a struct pre-created, and populate that struct
from the bytes of the encoded format. This is great, but the problem is if
you have configuration or an encoding that changes slightly depending on
specific fields. For example, consider this JSON:

```json
{
  "type": "person",
  "name": "Mitchell"
}
```

Perhaps we can't populate a specific structure without first reading
the "type" field from the JSON. We could always do two passes over the
decoding of the JSON (reading the "type" first, and the rest later).
However, it is much simpler to just decode this into a `map[string]interface{}`
structure, read the "type" key, then use something like this library
to decode it into the proper structure.

## Decoding structs to maps

When decoding a struct into a map (for example, `map[string]interface{}`),
each struct field is exported under the key given by its `mapstructure` tag (or
its field name when no tag is present). A field that is a non-nil pointer to a
struct which itself carries `mapstructure` tags is decoded recursively into a
nested map keyed by the pointed-to struct's own tags, rather than keeping the
raw pointer as the map value:

```go
type Child struct {
    Value string `mapstructure:"child-value"`
}

type Parent struct {
    Child *Child `mapstructure:"child"`
}

var result map[string]interface{}
Decode(Parent{Child: &Child{Value: "one"}}, &result)
// result == map[string]interface{}{"child": map[string]interface{}{"child-value": "one"}}
```

Pointer fields that are nil, or whose pointed-to struct carries no configured
tags, keep their existing behavior (the raw pointer is kept as the map value).

The same recursive conversion applies to tagged pointer fields nested inside a
container that is flattened with `,squash`; the squash only moves the resulting
nested map into the parent map level:

```go
type Container struct {
    Child *Child `mapstructure:"child"`
}

type Parent struct {
    Container `mapstructure:",squash"`
}

var result map[string]interface{}
Decode(Parent{Container: Container{Child: &Child{Value: "one"}}}, &result)
// result == map[string]interface{}{"child": map[string]interface{}{"child-value": "one"}}
```

The tag used for these conversions is configured through `DecoderConfig.TagName`
and defaults to `mapstructure` when empty. A custom tag name (for example,
`json`) is honored both for the field key and for deciding whether the pointed-to
struct carries tags:

```go
type Child struct {
    Value string `json:"child-value"`
}

type Parent struct {
    Child *Child `json:"child"`
}

var result map[string]interface{}
config := &DecoderConfig{TagName: "json", Result: &result}
decoder, _ := NewDecoder(config)
decoder.Decode(Parent{Child: &Child{Value: "one"}})
// result == map[string]interface{}{"child": map[string]interface{}{"child-value": "one"}}
```

Only struct types that themselves carry configured tags are expanded into a
nested map. Every other field is kept as a leaf value without being dereferenced
or expanded:

- time types such as `time.Time` (including `*time.Time`),
- scalar pointers such as `*int` or `*string`,
- struct values whose type has no configured tags (an untagged leaf struct), and
- nil pointer fields, which are kept as `nil` and never panic.

A nil `*Struct` embedded field that is flattened with `,squash` is likewise
handled safely (simply skipped).

```go
type Tagged struct {
    Value string `mapstructure:"value"`
}

type Leaf struct {
    Name string
}

type Config struct {
    Created time.Time `mapstructure:"created"`
    Retries *int      `mapstructure:"retries"`
    Tagged  *Tagged   `mapstructure:"tagged"`
    Leaf    Leaf      `mapstructure:"leaf"`
}

var result map[string]interface{}
Decode(Config{
    Created: time.Date(2020, 1, 2, 3, 4, 5, 0, time.UTC),
    Retries: nil,
    Tagged:  nil,
    Leaf:    Leaf{Name: "default"},
}, &result)
// "created" keeps its time.Time value; "retries" keeps its nil *int;
// "tagged" keeps its nil *Tagged without panicking; "leaf" keeps its untagged
// Leaf value. None of these is expanded into a nested map — only a non-nil
// *Tagged would have been.
```
