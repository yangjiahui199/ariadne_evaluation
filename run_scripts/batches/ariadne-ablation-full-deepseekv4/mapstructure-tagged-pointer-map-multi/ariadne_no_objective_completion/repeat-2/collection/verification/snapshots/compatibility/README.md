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

When decoding from a struct to a `map[string]interface{}`, a non-nil field
that is a pointer to a struct with at least one exported field carrying the
configured tag (default `mapstructure`) is dereferenced and encoded as a
nested map, keyed by the inner struct's tags:

```go
type Inner struct {
    Name string `mapstructure:"name"`
}

type Outer struct {
    Inner *Inner `mapstructure:"inner"`
}

input := &Outer{Inner: &Inner{Name: "alice"}}

var result map[string]interface{}
mapstructure.Decode(input, &result)
// result == map[string]interface{}{
//     "inner": map[string]interface{}{"name": "alice"},
// }
```

The inner keys are taken from the configured tag name, so setting
`DecoderConfig.TagName` (for example `"json"`) makes the same code honor the
`json` tags instead.

This also applies inside `,squash`-flattened embedded containers, whether the
embedded container is a value or a pointer. The tagged pointer inside the
container is recursively encoded as a nested map keyed by its own tags, and
the container's fields are flattened into the top-level map:

```go
type Inner struct {
    Name string `mapstructure:"name"`
}

type Container struct {
    Inner *Inner `mapstructure:"inner"`
}

type Outer struct {
    Container `mapstructure:",squash"`
}

input := &Outer{Container: Container{Inner: &Inner{Name: "alice"}}}

var result map[string]interface{}
mapstructure.Decode(input, &result)
// result == map[string]interface{}{
//     "inner": map[string]interface{}{"name": "alice"},
// }
```

To stay compatible, leaf values are left as-is when they do not point to a
tagged struct:

- `nil` pointers stay `nil` (and never panic).
- `time.Time` values (and `*time.Time`) keep their original value instead of
  being expanded into an empty map.
- pointers to structs without any configured tag (for example a leaf struct)
  keep the original pointer value.
- scalar pointers (for example `*int`) keep the original pointer value.

This only affects the struct→map direction; decoding a map into a struct is
unchanged.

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
