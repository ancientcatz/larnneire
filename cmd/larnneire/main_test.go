package main

import (
	"archive/zip"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"os"
	"testing"
)

func TestPC(t *testing.T) {
	dir := t.TempDir()
	data := dir + "/Elin_Data"
	if e := os.MkdirAll(data+"/Managed", 0700); e != nil {
		t.Fatal(e)
	}
	put := func(n string, b []byte) {
		t.Helper()
		if e := os.WriteFile(data+n, b, 0600); e != nil {
			t.Fatal(e)
		}
	}
	for _, v := range []uint32{17, 22} {
		b := make([]byte, 20)
		if v == 22 {
			b = make([]byte, 48)
		}
		binary.BigEndian.PutUint32(b[8:], v)
		put("/globalgamemanagers", append(b, []byte("2022.3.5f1\x00")...))
		put("/Managed/Assembly-CSharp.dll", nil)
		r, e := inspect(dir)
		if e != nil || r.Unity != "2022.3.5f1" || r.Backend != "Mono candidate" {
			t.Fatal(r, e)
		}
		report := t.TempDir() + "/report"
		payload, _ := json.Marshal(r)
		if e = os.WriteFile(report, payload, 0600); e != nil {
			t.Fatal(e)
		}
		if run([]string{"verify", dir, report}) != 0 {
			t.Fatal("failed verification")
		}
		put("/Managed/Assembly-CSharp.dll", []byte("changed"))
		if run([]string{"verify", dir, report}) != 1 {
			t.Fatal("missed edit")
		}
	}
	if e := os.Symlink("/dev/null", data+"/link"); e != nil {
		t.Fatal(e)
	}
	if _, e := inspect(dir); e == nil {
		t.Fatal("accepted link")
	}
}
func TestAPK(t *testing.T) {
	for _, extra := range []string{"lib/arm64-v8a/libil2cpp.so", "../evil"} {
		path := t.TempDir() + "/test.apk"
		f, e := os.Create(path)
		if e != nil {
			t.Fatal(e)
		}
		z := zip.NewWriter(f)
		for _, n := range []string{"AndroidManifest.xml", "assets/Metadata/global-metadata.dat", extra} {
			if _, e = z.Create(n); e != nil {
				t.Fatal(e)
			}
		}
		if e = z.Close(); e != nil {
			t.Fatal(e)
		}
		f.Close()
		r, e := inspect(path)
		if extra == "../evil" {
			if e == nil {
				t.Fatal("unsafe path")
			}
			continue
		}
		b, _ := os.ReadFile(path)
		if e != nil || r.Backend != "IL2CPP candidate" || r.SHA256 != fmt.Sprintf("%x", sha256.Sum256(b)) {
			t.Fatal(r, e)
		}
	}
}
func TestUnknown(t *testing.T) {
	if version([]byte("2022.3.5f1")) != "" {
		t.Fatal("false positive")
	}
	if _, e := inspect(t.TempDir()); e == nil {
		t.Fatal("accepted empty directory")
	}
}

func TestElinManagedMarker(t *testing.T) {
	r := Report{Kind: "PC"}
	markers := map[string]bool{}
	if err := r.observe(markers, "Elin_Data/Managed/Elin.dll", nil); err != nil {
		t.Fatal(err)
	}
	r.classify(markers)
	if r.Backend != "Mono candidate" {
		t.Fatal(r)
	}
}
