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
a struct containing at least one exported field with a config tag is
recursively converted into a nested map. The keys of the nested map are
determined by the config tags on the pointed-to struct's fields (using the
same tag, omitempty, squash, and `-` rules as regular struct-to-map decoding),
and the conversion works for any depth of nesting.

For example, given these types:

```go
type Address struct {
    Street string `mapstructure:"street"`
    City   string `mapstructure:"city"`
}

type Person struct {
    Name    string     `mapstructure:"name"`
    Address *Address   `mapstructure:"address"`
    NilAddr *Address   `mapstructure:"nil_addr"`
    Note    *string    `mapstructure:"note"`
    When    *time.Time `mapstructure:"when"`
}
```

Decoding this input:

```go
now := time.Date(2020, 1, 2, 3, 4, 5, 0, time.UTC)
note := "hello"

input := Person{
    Name:    "mitchell",
    Address: &Address{Street: "123 Main St", City: "Springfield"},
    NilAddr: nil,
    Note:    &note,
    When:    &now,
}

var result map[string]interface{}
err := Decode(input, &result)
```

produces the following map (key order is not significant):

```go
map[string]interface{}{
    "name":     "mitchell",
    "address":  map[string]interface{}{"street": "123 Main St", "city": "Springfield"},
    "nil_addr": (*Address)(nil),
    "note":     note, // the original *string
    "when":     &now, // the original *time.Time
}
```

The non-nil `Address` pointer becomes the nested map under `"address"` with
keys `"street"` and `"city"` taken from the pointed-to struct's tags.
Everything else keeps its original struct-to-map behavior, which is
distinguished as follows:

- **nil pointer**: written as `nil` and never causes a panic, including nil
  pointers inside embedded structs flattened with the `,squash` tag.
- **pointer with no corresponding config tag**: a pointer to a struct whose
  exported fields carry no config tag is written as-is (the pointer value)
  rather than being expanded into a map.
- **time and other leaf types**: pointers to time types (such as
  `*time.Time`) and pointers to scalar values (such as `*int`, `*string`,
  `*bool`) are preserved as the original pointer value; they are never
  dereferenced or expanded into a map.

In other words, only a non-nil pointer that points to a config-tagged struct
is expanded. A nil pointer and any other pointer keep their original behavior:
the pointer value is written into the map as-is.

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
