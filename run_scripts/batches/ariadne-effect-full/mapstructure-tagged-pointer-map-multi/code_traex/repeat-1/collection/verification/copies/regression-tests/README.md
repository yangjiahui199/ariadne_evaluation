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

When decoding a struct into a map, a non-nil pointer field whose pointed-to
struct type carries at least one configured tag (the `mapstructure` tag, or
whatever `DecoderConfig.TagName` is set to) is recursively decoded into a
nested map. The keys of that nested map are determined by the tags on the
pointed-to struct's fields. Pointers to untagged structs, nil pointers, and
pointers to non-struct types are left as-is.

This recursive decoding also applies inside embedded structs that are
flattened with the `,squash` tag, whether the embedded value is a struct or a
pointer to a struct. Tagged pointer fields within such a squashed container
are recursively decoded into nested maps whose keys are then merged into the
outer map. The tag used for recursion detection, key naming, and `,squash`
detection is governed by `DecoderConfig.TagName` (defaulting to
`mapstructure`).

Leaf values are preserved rather than expanded. A pointer is only recursed
when it points to a struct type that itself carries at least one configured
tag. Pointers to `time.Time`, pointers to scalar types such as `*int` or
`*string`, and pointers to untagged leaf structs are copied through as-is
instead of being decoded into nested maps. Nil pointers of any of these kinds
are kept as nil and decoding does not panic.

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
