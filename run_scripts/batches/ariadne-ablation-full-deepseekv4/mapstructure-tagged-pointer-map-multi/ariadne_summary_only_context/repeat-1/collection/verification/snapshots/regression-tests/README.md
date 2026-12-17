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

When decoding from a struct to a map, a non-nil pointer field that points to
a struct containing at least one field with a config tag is recursively
converted into a nested map. The keys of the nested map are determined by the
config tags on the pointed-to struct's fields (using the same tag, omitempty,
squash, and `-` rules as regular struct-to-map decoding), and the conversion
works for any depth of nesting.

A nil pointer and any other pointer that does not point to a config-tagged
struct keep their original behavior: the pointer value is written into the map
as-is. This covers pointers to scalar values (such as `*int`, `*string`,
`*bool`), pointers to time types (such as `*time.Time`), and pointers to
structs that have no config-tagged fields. Nil pointers are written as nil and
never cause a panic, including nil pointers inside embedded structs flattened
with the `,squash` tag.

The config tag name is read from `DecoderConfig.TagName` (defaulting to
`mapstructure`); that same tag name is used both to decide whether a
pointed-to struct has config tags and to determine the keys of the nested map.
This also applies to pointers inside embedded structs flattened with the
`,squash` tag: the pointer is expanded into a nested map and merged into the
outer map along with the rest of the squashed fields.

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
