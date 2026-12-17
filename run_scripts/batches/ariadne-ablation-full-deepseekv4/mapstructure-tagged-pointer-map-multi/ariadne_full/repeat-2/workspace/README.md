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

## Struct to map

When decoding a struct into a `map[string]interface{}`, only structs (values or
pointers) whose type declares configuration tags are recursively expanded into
a nested map. The outer key is decided by the field's tag (or the field name
when no tag is present), and the inner keys are decided by the inner struct's
tags.

Leaf values are preserved as-is and are not dereferenced or expanded: time
types (such as `time.Time`, whether used as a value or a pointer), scalar
pointers (such as `*int` or `*string`), and structs that do not declare any
configuration tags. A nil pointer is kept as-is and never dereferenced, so
decoding a struct that contains nil pointer fields does not panic.

This also applies inside embedded containers flattened with `,squash`: a
non-nil tagged struct pointer inside a squashed embedded struct is still
recursively expanded into a nested map, while the squash semantics for the
container itself are preserved.

The tag name read for this behavior is controlled by `DecoderConfig.TagName`
(defaults to `mapstructure`), so the struct fields' tags are matched against
that tag name rather than a hardcoded default.

For example:

```go
type Inner struct {
	Value string `mapstructure:"value"`
}

// Plain declares no mapstructure tags, so it is treated as a leaf value.
type Plain struct {
	A int
	B string
}

type Outer struct {
	Tagged *Inner    `mapstructure:"tagged"` // non-nil tagged pointer → nested map
	Empty  *Inner    `mapstructure:"empty"`  // nil pointer → kept as-is
	Leaf   Plain     `mapstructure:"leaf"`   // untagged struct → kept as-is
	When   time.Time `mapstructure:"when"`   // time value → kept as-is
}

when := time.Date(2026, 12, 5, 0, 0, 0, 0, time.UTC)

var result map[string]interface{}
Decode(Outer{
	Tagged: &Inner{Value: "foo"},
	Leaf:   Plain{A: 1, B: "x"},
	When:   when,
}, &result)

// result is equivalent to:
//
//	map[string]interface{}{
//	    "tagged": map[string]interface{}{"value": "foo"},
//	    "empty":  (*Inner)(nil),
//	    "leaf":   Plain{A: 1, B: "x"},
//	    "when":   when,
//	}
```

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
