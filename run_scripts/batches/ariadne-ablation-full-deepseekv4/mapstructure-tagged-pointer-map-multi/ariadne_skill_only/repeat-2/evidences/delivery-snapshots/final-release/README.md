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

## Struct to map and tagged struct pointers

When decoding a struct into a map, a non-nil pointer to a struct whose pointed-to
type contains `mapstructure` tags is recursively converted into a map. The keys
of that nested map are taken from the tags on the pointed-to type's fields, so
the inner key names are preserved instead of leaving the raw pointer in place.
This also applies to tagged pointer fields inside embedded containers that are
flattened with the `,squash` option. The tag name used to detect and read these
tags is taken from `DecoderConfig.TagName` (which defaults to `mapstructure`),
so custom tag names are honored.

For example:

```go
type Inner struct {
	Field string `mapstructure:"inner_field"`
}

type Outer struct {
	Inner *Inner `mapstructure:"outer_inner"`
}
```

Decoding `Outer{Inner: &Inner{Field: "nested"}}` into a
`map[string]interface{}` produces:

```go
map[string]interface{}{
	"outer_inner": map[string]interface{}{
		"inner_field": "nested",
	},
}
```

The expansion is guarded, and the following values are left as-is rather than
being dereferenced and expanded into a map:

- nil pointers;
- pointers to struct types without corresponding configuration tags; and
- time-like leaf types (such as `time.Time`) and scalar pointers (such as
  `*int` or `*string`).
