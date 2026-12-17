package main
import("bytes"; "errors"; "io"; "strings"; "testing")
type collectorFailReader struct { r io.Reader }
func (r collectorFailReader) Read(p []byte)(int,error){ n,e:=r.r.Read(p); if e==io.EOF {return n,errors.New("collector read fault")};return n,e }
func TestCollectorFatalReadAfterRecords(t *testing.T){
 var out,errOut bytes.Buffer
 code:=runJSONL(jsonlConfig{expression:"@",input:collectorFailReader{strings.NewReader("1\n{bad\n")},onError:"skip",maxRecordBytes:100,out:&out,errOut:&errOut})
 if code!=3 || out.String()!="1\n" || !strings.Contains(errOut.String(),"collector read fault"){t.Fatalf("code=%d output=%q error=%q",code,out.String(),errOut.String())}
}
func TestCollectorFatalWriteUnderSkip(t *testing.T){
 var errOut bytes.Buffer
 code:=runJSONL(jsonlConfig{expression:"@",input:strings.NewReader("1\n2\n"),onError:"skip",maxRecordBytes:100,out:errWriter{errors.New("collector write fault")},errOut:&errOut})
 if code!=3 || !strings.Contains(errOut.String(),"collector write fault"){t.Fatalf("code=%d error=%q",code,errOut.String())}
}
