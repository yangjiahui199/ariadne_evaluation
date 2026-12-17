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

###### Comparing UUIDs
The `Compare` function compares two UUIDs over their entire 16 bytes, byte by
byte, in unsigned lexicographic order: each byte is compared as an unsigned
8-bit value (0x00..0xFF, so 0x80..0xFF sort after 0x00..0x7F), the first
differing byte determines the result, and all 16 bytes — including the last
byte — participate.

```go
func Compare(a, b UUID) int
```

It returns `-1` if `a` is less than `b`, `0` if they are equal, and `+1` if
`a` is greater than `b`.

`Compare` orders UUIDs by their raw bytes only. It is not a time ordering and
does not interpret the version or variant bits, so UUIDs of any version are
ordered exactly like ordinary 16-byte values.

Because `Compare` defines a total order over UUIDs, it can be used as a normal
sort comparator:

```go
sort.Slice(uuids, func(i, j int) bool {
	return Compare(uuids[i], uuids[j]) < 0
})
```
