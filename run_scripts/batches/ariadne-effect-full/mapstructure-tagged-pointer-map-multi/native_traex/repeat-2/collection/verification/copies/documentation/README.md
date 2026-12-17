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

## Struct to map

When decoding a struct into a map, mapstructure walks the exported struct
fields. Nested structs are converted to nested maps, and a field's
`mapstructure` tag renames the key used in the output.

A non-nil pointer to a struct is handled the same way when the pointed-to
struct type itself uses tags: the pointer is recursively converted to a nested
map, and the inner tags determine the keys of that map. This also applies to
fields inside embedded structs flattened with the `,squash` tag.

```go
type TLSConfig struct {
	Cert string `mapstructure:"cert"`
	Key  string `mapstructure:"key"`
}

type Endpoint struct {
	Host string
	Port int
}

type ServerConfig struct {
	Listen    string     `mapstructure:"listen"`
	TLS       *TLSConfig `mapstructure:"tls"`       // tagged struct -> map
	Backup    *TLSConfig `mapstructure:"backup"`    // nil -> nil
	Endpoint  *Endpoint  `mapstructure:"endpoint"`  // untagged struct -> *Endpoint
	Restarted *time.Time `mapstructure:"restarted"` // time leaf -> *time.Time
}

started := time.Date(2026, 1, 2, 3, 4, 5, 0, time.UTC)
cfg := ServerConfig{
	Listen:    ":443",
	TLS:       &TLSConfig{Cert: "/certs/a.pem", Key: "/certs/a.key"},
	Endpoint:  &Endpoint{Host: "localhost", Port: 8080},
	Restarted: &started,
}

var out map[string]interface{}
err := mapstructure.Decode(cfg, &out)

// out:
// map[string]interface{}{
//     "listen": ":443",
//     "tls": map[string]interface{}{
//         "cert": "/certs/a.pem",
//         "key":  "/certs/a.key",
//     },
//     "backup":    (*TLSConfig)(nil),                        // nil pointer stays nil
//     "endpoint":  &Endpoint{Host: "localhost", Port: 8080}, // no inner tags
//     "restarted": &started,                                 // time stays *time.Time
// }
```

Everything else is left as-is rather than dereferenced or expanded:

- a nil pointer stays a nil pointer;
- a pointer to a leaf struct without tags (such as `time.Time`) stays a raw
  pointer;
- a pointer to a scalar (non-struct) value stays a raw pointer.

The field's own tag still renames the key in all of these cases.

The tag name read from struct fields defaults to `mapstructure` and can be
changed with `DecoderConfig.TagName`.
