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

When decoding a struct into a map, nested struct fields are converted to maps.
A struct pointer field is normally left as the original pointer, but when it is
non-nil and the pointed-to struct carries struct tags, it is recursively
converted to a map as well, with the map keys derived from the inner tags:

```go
type Inner struct {
    Value string `mapstructure:"inner-value"`
}

type Outer struct {
    Inner *Inner `mapstructure:"inner"`
}

var result map[string]interface{}
mapstructure.Decode(&Outer{Inner: &Inner{Value: "foo"}}, &result)
// result == map[string]interface{}{
//     "inner": map[string]interface{}{"inner-value": "foo"},
// }
```

This keeps the inner key names instead of losing them behind the pointer. The
same conversion also applies to tagged struct pointers nested inside an
embedded container that is flattened with the `,squash` tag.

The tag name used for these keys comes from `DecoderConfig.TagName` (default
`"mapstructure"`), so a custom tag can be used by setting `TagName` on the
`DecoderConfig`.

Only struct pointers whose pointed-to type carries the configured tags are
expanded into maps. Leaf values are preserved as-is rather than dereferenced or
expanded: scalar pointers (e.g. `*string`), time pointers (e.g. `*time.Time`),
and struct pointers without matching tags all stay as their original pointer.
A `nil` pointer is kept as `nil` and never causes a panic.

Similarly, a non-pointer struct value with no exported fields is treated as an
opaque leaf and kept as-is instead of being expanded into an empty map. This
includes time values (e.g. `time.Time`) and any other struct type that only
exposes behavior through methods rather than exported fields.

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
