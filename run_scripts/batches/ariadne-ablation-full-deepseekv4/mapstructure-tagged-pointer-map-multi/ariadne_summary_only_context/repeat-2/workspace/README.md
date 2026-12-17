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

## Decoding Structs to Maps

When decoding a struct into a map (such as `map[string]interface{}`), each
exported field becomes an entry in the map. The key is the field's name, or
its `mapstructure` tag name if one is set; a field without a tag falls back to
the field name. Unexported fields are skipped.

A field whose value is a struct is recursively expanded into a nested map made
from its own exported fields. A non-nil pointer to a struct is dereferenced and
expanded the same way: the outer key comes from the field's name or tag, and
the nested map's keys come from the pointed-to struct's own fields and tags.

For example, given these types:

```go
type Child struct {
    Name string
    Age  int
}

type Parent struct {
    Kid *Child `mapstructure:"kid"`
}
```

Decoding a `Parent` into a `map[string]interface{}`:

```go
var out map[string]interface{}
err := mapstructure.Decode(Parent{Kid: &Child{Name: "alice", Age: 7}}, &out)
```

produces an outer key named after the tag, `kid` (not the field name `Kid`),
whose value is the nested map expanded from `Child`:

```go
// out["kid"] == map[string]interface{}{"Name": "alice", "Age": 7}
```

### Nil pointers

Nil pointers never panic during struct-to-map decoding. Without `omitempty`,
the key is present with a nil pointer value; with `omitempty`, the field is
omitted. A nil pointer field tagged with `,squash` is safely skipped.

### Time and other leaf values

Struct-to-map decoding keeps leaf values as-is, without dereferencing or
expanding them:

- Time types: a `time.Time` value field stays a `time.Time`, and a `*time.Time`
  pointer field stays a `*time.Time`; neither is expanded into a nested map.
- Scalar pointers: `*string`, `*int`, `*uint`, `*bool`, `*float64` and other
  pointers to non-struct types are written as the raw pointer.
- Opaque structs: a struct with no exported fields (such as `time.Time`) is
  written as the value itself, and a pointer to it stays a pointer.

### Squash

The `,squash` tag flattens an embedded struct (or a non-nil pointer to a
struct) into the outer map. A nil pointer field tagged with `,squash` is
safely skipped.

### Tag name

The tag name used to read field keys, `omitempty`, and `squash` is controlled
by `DecoderConfig.TagName`. When it is unset, `NewDecoder` defaults it to
`mapstructure`; setting it (for example to `custom`) makes struct-to-map
decoding read `custom` tags instead. Fields without a matching tag always fall
back to the field name.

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
