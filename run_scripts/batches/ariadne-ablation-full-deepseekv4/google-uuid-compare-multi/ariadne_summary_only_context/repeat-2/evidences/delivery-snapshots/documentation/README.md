# uuid
The uuid package generates and inspects UUIDs based on
[RFC 4122](https://datatracker.ietf.org/doc/html/rfc4122)
and DCE 1.1: Authentication and Security Services. 

This package is based on the github.com/pborman/uuid package (previously named
code.google.com/p/go-uuid).  It differs from these earlier packages in that
a UUID is a 16 byte array rather than a byte slice.  One loss due to this
change is the ability to represent an invalid UUID (vs a NIL UUID).

###### Install
```sh
go get github.com/google/uuid
```

###### Documentation 
[![Go Reference](https://pkg.go.dev/badge/github.com/google/uuid.svg)](https://pkg.go.dev/github.com/google/uuid)

Full `go doc` style documentation for the package can be viewed online without
installing this package by using the GoDoc site here: 
https://pkg.go.dev/github.com/google/uuid

###### Compare

`Compare(a, b UUID) int` compares two UUIDs lexicographically. It returns `-1`
if `a < b`, `0` if `a == b`, and `+1` if `a > b`.

The comparison covers the entire 16-byte representation of each UUID. Bytes are
compared one at a time, and the first byte that differs determines the result;
all 16 bytes take part, so two UUIDs that differ only in the final byte are
still ordered by that byte.

Bytes are compared as unsigned values: a byte of `0x80` sorts after `0x7f` and
before `0xff`. This is a plain byte ordering, not a temporal ordering — no
interpretation of version, variant, or timestamp fields is applied, so a UUID
generated later is not necessarily greater than one generated earlier.

Boundary and compatibility examples:

- The Nil UUID and the all-zero UUID compare equal (`Compare` returns `0`).
- Two UUIDs that differ only in the last byte are ordered by that byte: for
  example, `00000000-0000-0000-0000-000000000001` sorts before
  `00000000-0000-0000-0000-000000000002`.
- The unsigned byte boundary: a first byte of `0x80` sorts after `0x7f` and
  before `0xff`.
- `Compare` is semantically equivalent to `bytes.Compare(a[:], b[:])`.
