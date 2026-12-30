package main

import (
	"archive/zip"
	"os"
	"slices"
	"strings"
	"testing"
)

func TestReference(t *testing.T) {
	for _, duplicate := range []bool{false, true} {
		f, err := os.CreateTemp(t.TempDir(), "fixture-*.apk")
		if err != nil {
			t.Fatal(err)
		}
		z := zip.NewWriter(f)
		add := func(name, body string) {
			t.Helper()
			w, err := z.Create(name)
			if err != nil {
				t.Fatal(err)
			}
			if _, err = w.Write([]byte(body)); err != nil {
				t.Fatal(err)
			}
		}
		add("AndroidManifest.xml", "")
		add("classes.dex", strings.Repeat("_", 128*1024-5)+"UnityPlayerActivity")
		add("lib/arm64-v8a/libunity.so", "invalid ELF 2022.3.7f1")
		add("assets/scene.bundle", "")
		if duplicate {
			add("classes.dex", "")
		}
		if err = z.Close(); err != nil {
			t.Fatal(err)
		}
		if err = f.Close(); err != nil {
			t.Fatal(err)
		}
		r, err := reference(f.Name())
		if duplicate {
			if err == nil {
				t.Fatal("accepted duplicate member")
			}
			continue
		}
		if err != nil || len(r.Components) != 3 || r.Bundles != 1 {
			t.Fatal(r, err)
		}
		if !slices.Contains(r.Components[1].Signals, "UnityPlayerActivity") {
			t.Fatal("missed DEX marker spanning blocks")
		}
		if !slices.Contains(r.Components[2].Signals, "possible Unity 2022.3.7f1") || r.Components[2].Warning == "" || r.Unity != "unknown" {
			t.Fatal("misclassified ELF or engine hint")
		}
	}
}
