package cmpopts
import (
 "strings"
 "testing"
 "github.com/google/go-cmp/cmp"
)
func TestBenchmarkSliceCompare(t *testing.T){ type row struct{ Key int; Label string }; a:=[]row{{2,"y"},{1,"a"},{1,"b"}}; b:=[]row{{1,"a"},{1,"b"},{2,"y"}}; if !cmp.Equal(a,b,SortSlices(func(x,y row)int{return 7*(x.Key-y.Key)}))||a[0].Key!=2{t.Fatal(a,b)}; if cmp.Equal(b,[]row{{1,"b"},{1,"a"},{2,"y"}},SortSlices(func(x,y row)int{return x.Key-y.Key})){t.Fatal("unstable tie")}}
func TestBenchmarkMapCompare(t *testing.T){ a,b:=map[string]int{"a":1,"b":2},map[string]int{"A":1,"B":2}; if !cmp.Equal(a,b,SortMaps(func(x,y string)int{return strings.Compare(strings.ToLower(x),strings.ToLower(y))}),cmp.Comparer(strings.EqualFold)){t.Fatal(a,b)} }
func benchPanics(t *testing.T, f func()){ t.Helper(); defer func(){if recover()==nil{t.Error("invalid comparator accepted")}}(); f() }
func TestBenchmarkSortCompatibility(t *testing.T){ less:=func(x,y int)bool{return x<y}; if !cmp.Equal([]int{2,1},[]int{1,2},SortSlices(less))||!cmp.Equal(map[int]string{1:"a"},map[int]string{1:"a"},SortMaps(less)){t.Fatal("legacy less")}; var nilcmp func(int,int)int; benchPanics(t,func(){SortSlices(nilcmp)}); benchPanics(t,func(){SortMaps(func(a int,b string)int{return 0})}) }
