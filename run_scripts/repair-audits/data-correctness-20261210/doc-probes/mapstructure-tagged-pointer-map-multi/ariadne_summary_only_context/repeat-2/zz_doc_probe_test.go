package mapstructure
import("testing";"fmt")
func TestDocLeaf(t *testing.T){type Child struct{Name string; Age int}; type Outer struct{Kid *Child `mapstructure:"kid"`; Plain Child `mapstructure:"plain"`}; p:=&Child{"alice",7}; out:=map[string]interface{}{}; if err:=Decode(Outer{Kid:p,Plain:*p},&out);err!=nil{t.Fatal(err)}; fmt.Printf("pointer_type=%T pointer_preserved=%v plain_type=%T\n",out["kid"],out["kid"]==p,out["plain"])}
