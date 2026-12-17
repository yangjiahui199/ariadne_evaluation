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

## Decoding From a Struct to a Map

When decoding from a struct to a map, a struct field is converted into a nested
map. For example, given:

```go
type Address struct {
	Street string `mapstructure:"street"`
	City   string `mapstructure:"city"`
}

type Person struct {
	Name    string   `mapstructure:"name"`
	Address *Address `mapstructure:"address"`
}

person := Person{
	Name:    "Alice",
	Address: &Address{Street: "1 Main St", City: "Springfield"},
}

var result map[string]interface{}
mapstructure.Decode(person, &result)
```

The `Address` field is a **non-nil pointer to a struct that has at least one
field with the configured tag** (by default `mapstructure`, or
`DecoderConfig.TagName` when set). It is dereferenced and recursively converted
into a nested map instead of being left as the raw pointer. The outer key is
chosen from the field's tag (`"address"`), and the inner keys are chosen from
the inner fields' tags. The result is:

```go
map[string]interface{}{
	"name": "Alice",
	"address": map[string]interface{}{
		"street": "1 Main St",
		"city":   "Springfield",
	},
}
```

The same rule applies to tagged pointers inside an embedded container flattened
with the `,squash` tag: they are recursively converted and their inner keys are
preserved after flattening. The tag name is read from `DecoderConfig.TagName`
(not hardcoded to `mapstructure`); the recursive conversion does not apply to a
struct that has no fields carrying the configured tag.

The following pointer fields are leaf values and are **not** recursively
dereferenced or expanded into a nested map; they keep their original value and
existing handling:

- A **nil pointer** stays `nil`. It is not dereferenced, does not panic, and is
  not converted into a map.
- A **pointer to a leaf type without the configured tag** — for example a scalar
  pointer (`*int`, `*string`, `*bool`, or `*float64`) or an untagged leaf
  struct — is left as the original pointer and is never dereferenced or expanded
  into a map.
- A **pointer to a time type** (such as `*time.Time`) is one concrete case of an
  untagged leaf struct: it keeps the original pointer value and its existing
  handling, and is not dereferenced or expanded into a map.
