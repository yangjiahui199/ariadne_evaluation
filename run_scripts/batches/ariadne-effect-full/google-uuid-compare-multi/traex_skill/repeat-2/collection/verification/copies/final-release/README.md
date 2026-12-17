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

###### Comparing
`uuid.Compare(a, b UUID) int` compares two UUIDs over their full 16-byte
representation as unsigned bytes in lexicographic order. It returns `-1` if
`a < b`, `0` if `a == b`, and `+1` if `a > b`. The first differing byte decides
the result and the last byte is the final comparison position. The order follows
the raw byte layout rather than timestamp or version ordering, so it can be used
directly as a sort comparator:

```go
sort.Slice(uuids, func(i, j int) bool { return uuid.Compare(uuids[i], uuids[j]) < 0 })
```

###### Documentation 
[![Go Reference](https://pkg.go.dev/badge/github.com/google/uuid.svg)](https://pkg.go.dev/github.com/google/uuid)

Full `go doc` style documentation for the package can be viewed online without
installing this package by using the GoDoc site here: 
https://pkg.go.dev/github.com/google/uuid
