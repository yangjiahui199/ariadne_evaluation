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

## Struct to Map

When decoding a struct into a map, a non-nil pointer to a struct whose type
carries configuration tags is recursively converted into a map keyed by the
inner tags, instead of being stored as the raw pointer.

```go
type Inner struct {
    Key string `mapstructure:"key"`
}

type Outer struct {
    Sub *Inner `mapstructure:"sub"`
}

input := Outer{Sub: &Inner{Key: "value"}}

var result map[string]interface{}
Decode(input, &result)
// result == map[string]interface{}{
//     "sub": map[string]interface{}{"key": "value"},
// }
```

Nil pointers and pointers to structs without configuration tags are left
as their original pointer values. The same applies to scalar pointers
(such as `*int`) and time values (`*time.Time`), which are never
dereferenced or expanded.

This conversion also applies inside embedded containers flattened with the
`,squash` tag: a non-nil tagged struct pointer within a squashed container is
still recursively converted to a map keyed by its inner tags.

```go
type Leaf struct {
    Value string `mapstructure:"value"`
}

type Container struct {
    Tagged *Leaf `mapstructure:"tagged"`
}

type Outer struct {
    Container `mapstructure:",squash"`
}

input := Outer{Container: Container{Tagged: &Leaf{Value: "value"}}}

var result map[string]interface{}
Decode(input, &result)
// result == map[string]interface{}{
//     "tagged": map[string]interface{}{"value": "value"},
// }
```

The tag used to determine these keys is configurable via
`DecoderConfig.TagName` (falling back to the default `mapstructure` when left
unset), so the same behavior works with custom tags such as `json`.
