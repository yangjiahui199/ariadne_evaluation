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

## Struct to Map

When decoding a struct into a `map[string]interface{}`, a non-nil pointer field
that points to a struct with `mapstructure` tags is recursively decoded into a
nested map. The keys of the nested map are determined by the tags of the
pointed-to struct (falling back to the field names).

For example:

```go
type Backend struct {
	Host string `mapstructure:"host"`
	Port int    `mapstructure:"port"`
}

type Config struct {
	Name    string
	Backend *Backend
}
```

Decoding a `Config` whose `Backend` field is non-nil produces a nested map
instead of the raw `*Backend` pointer:

```go
input := Config{
	Name:    "example",
	Backend: &Backend{Host: "localhost", Port: 8080},
}

var result map[string]interface{}
mapstructure.Decode(input, &result)
```

```json
{
  "Name": "example",
  "Backend": {
    "host": "localhost",
    "port": 8080
  }
}
```

The expansion is limited to the tagged-pointer case and preserves the
following boundaries:

- **Nil pointers** are not expanded and never panic: a nil `*Backend` field is
  kept as-is (including a nil embedded pointer flattened by `,squash`).
- **Pointers to untagged structs** are not expanded: only a pointer whose
  pointed-to struct has at least one `mapstructure` tag is recursively decoded
  into a nested map, so an untagged struct pointer is kept as-is.
- **Leaf types** are kept as-is: `time.Time` and `*time.Time` values, and
  scalar pointers such as `*string` or `*int`, are not dereferenced into
  nested maps. A `time.Time` value (which has no exported fields) is kept as a
  leaf value rather than expanded into an empty nested map.

The tag name is read from `DecoderConfig.TagName` (defaulting to
`mapstructure`), so a custom tag name configured via `NewDecoder` is honored
for both the key of a field and the tags of the pointed-to struct.

This expansion also applies inside embedded structs flattened by the
`,squash` tag: a tagged pointer field nested in a squashed container is
recursively decoded into a nested map, whose keys are determined by the tags
of the pointed-to struct, while the container's other fields are still
flattened into the outer map.

The reverse map-to-struct decoding rules are unchanged.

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
