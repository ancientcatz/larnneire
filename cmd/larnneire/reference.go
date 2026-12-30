package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"debug/elf"
	"fmt"
	"io"
	"os"
	"path"
	"regexp"
	"sort"
	"strings"
)

type evidence struct {
	Path    string
	Bytes   uint64
	SHA256  string
	Signals []string          `json:",omitempty"`
	Machine string            `json:",omitempty"`
	Needed  []string          `json:",omitempty"`
	Exports map[string]string `json:",omitempty"`
	Warning string            `json:",omitempty"`
}
type referenceReport struct {
	Report
	Components []evidence
	Bundles    int
}

var indicators = []string{
	"UnityPlayerActivity", "UnityPlayerGameActivity", "UnityPlayerNativeActivity", "com/unity3d/player",
	"libvulkan.so", "vkGetInstanceProcAddr", "vkCreateInstance", "libGLESv3.so", "libEGL.so", "eglGetDisplay",
	"adrenotools_open_libvulkan", "libhook_impl.so", "libvulkan_freedreno.so", "libil2cpp.so",
	"il2cpp_init", "mono_jit_init", "mono_runtime_invoke", "libmonobdwgc-2.0.so", "libbox64.so", "wineboot",
	"getExternalFilesDir", "getFilesDir", "getAssets", "getObbDir", "onTouchEvent", "onGenericMotionEvent", "onPause", "onResume", "onLowMemory",
}

var unityBuild = regexp.MustCompile(`\b[1-6][0-9]{3}\.[0-9]+\.[0-9]+[abfp][0-9]+\b`)

// Analyze one member at a time. Never use archive paths as filesystem names.
func component(entry *zip.File) (e evidence, err error) {
	e.Path = entry.Name
	e.Bytes = entry.UncompressedSize64
	reader, err := entry.Open()
	if err != nil {
		return e, err
	}
	defer reader.Close()
	var tmp *os.File
	if strings.HasSuffix(e.Path, ".so") {
		tmp, err = os.CreateTemp("", "larnneire-elf-*")
		if err != nil {
			return e, err
		}
		defer os.Remove(tmp.Name())
		defer tmp.Close()
	}
	hash := sha256.New()
	found := map[string]bool{}
	buf := make([]byte, 128*1024+128)
	carry := 0
	for {
		n, readErr := reader.Read(buf[carry:])
		block := buf[carry : carry+n]
		hash.Write(block)
		if tmp != nil {
			if _, err = tmp.Write(block); err != nil {
				return e, err
			}
		}
		window := buf[:carry+n]
		for _, s := range indicators {
			if !found[s] && bytes.Contains(window, []byte(s)) {
				found[s] = true
			}
		}
		if path.Base(e.Path) == "libunity.so" {
			for _, s := range unityBuild.FindAll(window, 8) {
				if len(found) < 64 {
					found["possible Unity "+string(s)] = true
				}
			}
		}
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			return e, readErr
		}
		carry = min(128, len(window))
		copy(buf, window[len(window)-carry:])
	}
	e.SHA256 = fmt.Sprintf("%x", hash.Sum(nil))
	for s := range found {
		e.Signals = append(e.Signals, s)
	}
	sort.Strings(e.Signals)
	if tmp == nil {
		return e, nil
	}
	binary, err := elf.NewFile(tmp)
	if err != nil {
		e.Warning = "unrecognized ELF"
		return e, nil
	}
	e.Machine = binary.Machine.String()
	if strings.HasPrefix(e.Path, "lib/arm64-v8a/") && (binary.Machine != elf.EM_AARCH64 || binary.Class != elf.ELFCLASS64 || binary.Type != elf.ET_DYN) {
		e.Warning = "unexpected ARM64 shared object header"
	}
	e.Needed, err = binary.ImportedLibraries()
	if err != nil {
		e.Warning += " dynamic dependencies unreadable"
	}
	symbols, err := binary.DynamicSymbols()
	if err != nil {
		e.Warning += " dynamic symbols unavailable"
		return e, nil
	}
	e.Exports = map[string]string{}
	for _, sym := range symbols {
		switch sym.Name {
		case "JNI_OnLoad", "ANativeActivity_onCreate", "UnityPluginLoad", "il2cpp_init", "mono_jit_init", "vkGetInstanceProcAddr", "adrenotools_open_libvulkan":
			if sym.Section != elf.SHN_UNDEF {
				e.Exports[sym.Name] = fmt.Sprintf("0x%x", sym.Value)
			}
		}
	}
	return e, nil
}

func reference(filename string) (referenceReport, error) {
	var r referenceReport
	summary, err := inspect(filename)
	if err != nil {
		return r, err
	}
	if summary.Kind != "APK" {
		return r, fmt.Errorf("expected APK")
	}
	r.Report = summary
	z, err := zip.OpenReader(filename)
	if err != nil {
		return r, err
	}
	defer z.Close()
	seen := map[string]bool{}
	remaining := uint64(2 << 30)
	for _, entry := range z.File {
		if entry.FileInfo().IsDir() {
			continue
		}
		name := entry.Name
		if seen[name] {
			return r, fmt.Errorf("duplicate archive member")
		}
		seen[name] = true
		base := path.Base(name)
		switch {
		case strings.HasSuffix(name, ".bundle"), strings.HasSuffix(name, ".unity3d"):
			r.Bundles++
			continue
		case strings.HasSuffix(name, ".so"), strings.HasSuffix(name, ".dex"), strings.HasSuffix(name, ".dll"):
		case base == "globalgamemanagers", base == "global-metadata.dat", base == "boot.config", base == "AndroidManifest.xml", base == "data.unity3d.dat":
		default:
			continue
		}
		if entry.UncompressedSize64 > remaining || len(r.Components) >= 4096 {
			return r, fmt.Errorf("component scan budget exceeded")
		}
		remaining -= entry.UncompressedSize64
		e, err := component(entry)
		if err != nil {
			return r, err
		}
		r.Components = append(r.Components, e)
	}
	return r, nil
}
