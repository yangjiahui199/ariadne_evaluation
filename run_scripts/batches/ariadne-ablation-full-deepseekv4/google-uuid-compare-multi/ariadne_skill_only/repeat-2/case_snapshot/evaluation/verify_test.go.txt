package uuid
import ("sort";"testing")
func TestBenchmarkThreeWay(t *testing.T){ a,b:=UUID{1},UUID{2}; for _,x:=range []struct{l,r UUID;n int}{{a,a,0},{a,b,-1},{b,a,1}} {if got:=Compare(x.l,x.r);got!=x.n{t.Fatalf("got %d want %d",got,x.n)}} }
func TestBenchmarkFullBytes(t *testing.T){ a,b:=UUID{0:128,15:1},UUID{0:127,15:255}; if Compare(a,b)!=1{t.Fatal("first unsigned difference")}; b=a; b[15]=2; if Compare(a,b)!=-1{t.Fatal("tail ignored")}; max:=UUID{}; for i:=range max{max[i]=255}; if Compare(max,a)!=1||Compare(UUID{},a)!=-1{t.Fatal("byte range")}}
func TestBenchmarkOrdering(t *testing.T){ a,b,c:=UUID{11},UUID{11,15:8},UUID{12}; in:=[]UUID{c,a,b}; repr:=a.String(); sort.Slice(in,func(i,j int)bool{return Compare(in[i],in[j])<0}); if in[0]!=a||in[1]!=b||in[2]!=c||Compare(a,c)!=-Compare(c,a)||a.String()!=repr{t.Fatal(in)} }
