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

When decoding from a struct to a map (for example, a
`map[string]interface{}`), a non-nil pointer to a struct is recursively
converted into a nested map when the pointed-to struct type has at least one
exported field tagged with the configured tag name (default `mapstructure`).
The nested map's keys come from the inner struct's tags, so the inner key
names are preserved instead of leaving the raw pointer in the output. For
example, given:

```go
type Inner struct {
	Name string `mapstructure:"name"`
	Age  int    `mapstructure:"age"`
}

type Outer struct {
	ID    int    `mapstructure:"id"`
	Inner *Inner `mapstructure:"inner"`
}

var result map[string]interface{}
err := Decode(Outer{ID: 1, Inner: &Inner{Name: "alice", Age: 30}}, &result)
```

the result is:

```go
map[string]interface{}{
	"id": 1,
	"inner": map[string]interface{}{
		"name": "alice",
		"age":  30,
	},
}
```

Leaf values are never dereferenced or expanded. When decoding from a struct to
a map, these remain as-is (their original pointer value, or nil):

- nil pointers are kept as nil and never cause a panic;
- pointers to structs without any field tagged with the configured tag name,
  and other non-struct pointers such as `*int`, keep their original pointer;
- time values such as `*time.Time` keep their original pointer (a `time.Time`
  has no exported fields with the configured tag, so it is not expanded).

This conversion also applies to pointers found inside embedded containers
that are flattened with the `,squash` tag (or the `Squash` configuration):
the container's inner keys are lifted into the parent map, and any tagged
struct pointers within it are still expanded as described above. The tag name
used for detection and key generation comes from `DecoderConfig.TagName`; when
it is empty it falls back to the default `mapstructure`, and a custom tag name
replaces the default rather than adding to it.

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
