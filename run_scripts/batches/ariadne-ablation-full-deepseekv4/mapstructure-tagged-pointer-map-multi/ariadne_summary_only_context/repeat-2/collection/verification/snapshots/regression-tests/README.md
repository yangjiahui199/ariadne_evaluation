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

When decoding a struct into a map (such as `map[string]interface{}`), a
non-nil field that is a pointer to a *container* struct (a struct with exported
fields) is dereferenced and expanded into a nested map rather than written as
the raw pointer. The outer key is the field's name, or its `mapstructure` tag
name if one is set. For example, a field `Child *Nested` is exported under the
key `Child` as a `map[string]interface{}` containing `Nested`'s fields rather
than as the raw pointer.

The keys of that nested map follow the inner struct's own fields and
`mapstructure` tags: an inner field with a `mapstructure` tag uses the tag name
as the key, while an untagged inner field uses the field name. Missing tags,
`omitempty`, and `squash` keep their existing behavior.

Leaf values are preserved as-is and are never dereferenced or recursively
expanded:

- Time types: a `time.Time` value field or a `*time.Time` pointer field stays
  a `time.Time` / `*time.Time` rather than being expanded into an empty map.
- Scalar pointers: `*string`, `*int`, `*uint`, `*bool`, `*float64` and other
  pointers to non-struct types are written as the raw pointer.
- Opaque/scalar structs: a struct with no exported fields (such as
  `time.Time`) is treated as a leaf and kept as the struct value (or pointer)
  itself rather than being decomposed into a map.

Nil pointers never panic during struct-to-map decoding. Without `omitempty`,
the key is present with a nil pointer value; with `omitempty`, the field is
omitted. A nil embedded pointer flattened with `,squash` is skipped safely.

This expansion also applies to fields that live inside a struct flattened with
`,squash`, including an anonymous embedded struct or pointer to struct: a
tagged pointer field inside the squashed container is recursively expanded
under its own tag name rather than left as a raw pointer or flattened onto the
outer map.

The tag name used to read field keys, `omitempty`, and `squash` is controlled
by `DecoderConfig.TagName`. When it is unset, `NewDecoder` defaults it to
`mapstructure`; setting it (for example to `custom`) makes struct-to-map
decoding read `custom` tags instead.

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
