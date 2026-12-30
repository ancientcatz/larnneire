// Larnneire reads local metadata without loading game assemblies or native libraries.
package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strings"

	"github.com/spf13/pflag"
)

type Report struct {
	Schema                                    int
	Kind, SHA256, Unity, Backend, GameVersion string
	Markers                                   []string
}

var engine = regexp.MustCompile(`^[0-9]{1,4}\.[0-9]+\.[0-9]+[abfp][0-9]+[a-z0-9]*$`)

// SerializedFile format 9+ has a 20-byte header, extended to 48 in format 22.
func version(b []byte) string {
	if len(b) < 20 {
		return ""
	}
	v := binary.BigEndian.Uint32(b[8:])
	start := 20
	if v < 9 || v > 22 {
		return ""
	}
	if v == 22 {
		start = 48
	}
	if len(b) <= start {
		return ""
	}
	s, _, ok := bytes.Cut(b[start:], []byte{0})
	if ok && engine.Match(s) {
		return string(s)
	}
	return ""
}
func (r *Report) classify(m map[string]bool) {
	for k := range m {
		r.Markers = append(r.Markers, k)
	}
	sort.Strings(r.Markers)
	mono := (m["Assembly-CSharp.dll"] || m["Elin.dll"]) && (m["Mono runtime"] || r.Kind == "PC")
	il := m["global-metadata.dat"] && m["native game code"]
	switch {
	case mono && il:
		r.Backend = "conflicting"
	case mono:
		r.Backend = "Mono candidate"
	case il:
		r.Backend = "IL2CPP candidate"
	}
}
func (r *Report) observe(m map[string]bool, name string, f io.Reader) error {
	base := filepath.Base(name)
	switch base {
	case "globalgamemanagers":
		b, err := io.ReadAll(io.LimitReader(f, 256))
		if err != nil {
			return err
		}
		v := version(b)
		if v != "" && r.Unity != "unknown" && r.Unity != v {
			return fmt.Errorf("multiple Unity versions")
		}
		if v != "" {
			r.Unity = v
		}
		m[base] = true
	case "Elin.dll", "Assembly-CSharp.dll", "global-metadata.dat", "libunity.so", "UnityPlayer.dll", "libmain.so", "libbox64.so", "libwine.so":
		m[base] = true
	case "libmono.so", "libmonobdwgc-2.0.so", "libmonoboehm-2.0.so", "mono-2.0-bdwgc.dll":
		m["Mono runtime"] = true
	case "libil2cpp.so", "GameAssembly.dll", "GameAssembly.so":
		m["native game code"] = true
	}
	return nil
}

func inspect(root string) (Report, error) {
	r := Report{Schema: 1, Kind: "PC", Unity: "unknown", Backend: "unknown", GameVersion: "unknown"}
	info, err := os.Lstat(root)
	if err != nil {
		return r, err
	}
	m := map[string]bool{}
	h := sha256.New()
	if info.IsDir() {
		// Hash relative filenames, lengths and content in lexical order. No paths leave the host.
		err = filepath.WalkDir(root, func(path string, d fs.DirEntry, e error) error {
			if e != nil {
				return e
			}
			if d.IsDir() {
				return nil
			}
			if !d.Type().IsRegular() {
				return fmt.Errorf("links and special files unsupported")
			}
			name, e := filepath.Rel(root, path)
			if e != nil {
				return e
			}
			f, e := os.Open(path)
			if e != nil {
				return e
			}
			defer f.Close()
			stat, e := f.Stat()
			if e != nil {
				return e
			}
			fmt.Fprintf(h, "%d:%s:%d:", len(name), name, stat.Size())
			stream := io.TeeReader(f, h)
			if strings.HasPrefix(name, "Elin_Data/") || !strings.Contains(name, "/") || strings.HasPrefix(name, "MonoBleedingEdge/") {
				if e = r.observe(m, name, stream); e != nil {
					return e
				}
			}
			if _, e = io.Copy(io.Discard, stream); e != nil {
				return e
			}
			if pos, e := f.Seek(0, io.SeekCurrent); e != nil || pos != stat.Size() {
				return fmt.Errorf("input size changed")
			}
			return nil
		})
		if err == nil && !m["globalgamemanagers"] {
			return r, fmt.Errorf("missing Elin_Data/globalgamemanagers")
		}
	} else if info.Mode().IsRegular() {
		r.Kind = "APK"
		file, e := os.Open(root)
		if e != nil {
			return r, e
		}
		defer file.Close()
		z, e := zip.NewReader(file, info.Size())
		if e != nil {
			return r, e
		}
		manifest := false
		for _, entry := range z.File {
			name := entry.Name
			if entry.FileInfo().IsDir() {
				continue
			}
			if !fs.ValidPath(name) || strings.Contains(name, "\\") {
				return r, fmt.Errorf("unsafe archive path")
			}
			if name == "AndroidManifest.xml" {
				manifest = true
			}
			if strings.HasPrefix(name, "lib/arm64-v8a/") {
				m["arm64-v8a directory"] = true
			}
			if !strings.HasPrefix(name, "assets/") && !strings.HasPrefix(name, "lib/") {
				continue
			}
			if filepath.Base(name) == "globalgamemanagers" {
				reader, e := entry.Open()
				if e != nil {
					return r, e
				}
				e = r.observe(m, name, reader)
				reader.Close()
				if e != nil {
					return r, e
				}
			} else if e = r.observe(m, name, nil); e != nil {
				return r, e
			}
		}
		if !manifest {
			return r, fmt.Errorf("missing AndroidManifest.xml")
		}
		_, err = io.Copy(h, file)
	} else {
		return r, fmt.Errorf("expected regular APK or installation directory")
	}
	if err != nil {
		return r, err
	}
	r.SHA256 = fmt.Sprintf("%x", h.Sum(nil))
	r.classify(m)
	return r, nil
}
func run(args []string) int {
	flags := pflag.NewFlagSet("larnneire", pflag.ContinueOnError)
	help := flags.BoolP("help", "h", false, "show usage")
	usage := func() {
		fmt.Fprintln(os.Stderr, "larnneire doctor | reference APK | inspect DIR_OR_APK | verify DIR_OR_APK REPORT.json\nOutputs JSON. Metadata is evidence only. No playable profiles yet.")
	}
	if e := flags.Parse(args); e != nil {
		return 2
	}
	if *help {
		usage()
		return 0
	}
	out := json.NewEncoder(os.Stdout)
	out.SetIndent("", "  ")
	switch {
	case flags.Arg(0) == "reference" && flags.NArg() == 2:
		r, e := reference(flags.Arg(1))
		if e != nil {
			fmt.Fprintln(os.Stderr, e)
			return 1
		}
		if out.Encode(r) != nil {
			return 1
		}
	case flags.Arg(0) == "doctor" && flags.NArg() == 1:
		data := map[string]string{"platform": runtime.GOOS + "/" + runtime.GOARCH, "builtWith": runtime.Version()}
		for _, tool := range []string{"go", "dotnet", "java", "kotlinc", "cmake", "ninja", "aapt2", "apksigner", "adb"} {
			_, e := exec.LookPath(tool)
			data[tool] = "available"
			if e != nil {
				data[tool] = "missing"
			}
		}
		if out.Encode(data) != nil {
			return 1
		}
	case flags.Arg(0) == "inspect" && flags.NArg() == 2, flags.Arg(0) == "verify" && flags.NArg() == 3:
		r, e := inspect(flags.Arg(1))
		if e != nil {
			fmt.Fprintln(os.Stderr, e)
			return 1
		}
		if flags.Arg(0) == "verify" {
			var old Report
			b, e := os.ReadFile(flags.Arg(2))
			if e != nil || json.Unmarshal(b, &old) != nil || old.Schema != 1 || old.Kind != r.Kind || old.SHA256 != r.SHA256 {
				fmt.Fprintln(os.Stderr, "invalid report or content mismatch")
				return 1
			}
		}
		if out.Encode(r) != nil {
			return 1
		}
	default:
		usage()
		return 2
	}
	return 0
}
func main() { os.Exit(run(os.Args[1:])) }
