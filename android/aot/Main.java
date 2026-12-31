package io.github.ancientcatz.larnneire.aot;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.concurrent.TimeUnit;

public final class Main extends Activity {
    private TextView log;
    private Button run;
    private static final String BASELINE = "b19cf5476db187a1bbe998294648da0a4e7983c7d7690d75f2aab05b59a24ad1";

    private TextView label(String text, int size, int color) {
        TextView v = new TextView(this);
        v.setText(text);
        v.setTextSize(size);
        v.setTextColor(color);
        v.setPadding(0, 12, 0, 12);
        return v;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int)(20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad, pad, pad);
        box.setBackgroundColor(0xff101923);
        box.addView(label("Larnneire   /   AOT", 26, 0xff81ead6));
        box.addView(label("1   Smoke expressions\n2   Donor expressions\n3   Native noise from managed code", 16, 0xffd3dfe8));
        run = new Button(this);
        run.setText("Run all tests");
        box.addView(run);
        ScrollView scroll = new ScrollView(this);
        log = label(getPreferences(0).getString("report",
            "Keep this screen open. Each test has a 90 second limit. No game files are used."), 14, 0xffd3dfe8);
        log.setTypeface(Typeface.MONOSPACE);
        log.setTextIsSelectable(true);
        scroll.addView(log);
        box.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        Button copy = new Button(this);
        copy.setText("Copy report");
        copy.setOnClickListener(v -> getSystemService(ClipboardManager.class)
            .setPrimaryClip(ClipData.newPlainText("AOT results", log.getText())));
        box.addView(copy);
        setContentView(box);
        run.setOnClickListener(v -> {
            run.setEnabled(false);
            log.setText("Larnneire AOT 0.2 · " + Build.MODEL + " · API " + Build.VERSION.SDK_INT + "\n");
            new Thread(() -> {
                runTest("Smoke", "reflection");
                runTest("Android", "reflection");
                runTest("Android", "noise");
                append("\nFinished\n");
                runOnUiThread(() -> run.setEnabled(true));
            }).start();
        });
    }

    private void append(String message) {
        runOnUiThread(() -> {
            log.append(message);
            getPreferences(0).edit().putString("report", log.getText().toString()).apply();
        });
    }

    private void runTest(String test, String mode) {
        append("\n" + test + ".dll · " + mode + "\n");
        try { execute(test, mode); }
        catch (Exception e) { append("FAIL " + e + "\n"); }
    }

    private void execute(String test, String mode) throws Exception {
        File root = Files.createTempDirectory(getCacheDir().toPath(), test).toFile();
        String lib = getApplicationInfo().nativeLibraryDir;
        Process proc = null;
        try {
            for (String file : new String[]{"Metadata/global-metadata.dat", "Resources/mscorlib.dll-resources.dat"}) {
                File dest = new File(root, "Data/" + file);
                Files.createDirectories(dest.getParentFile().toPath());
                try (InputStream in = getAssets().open(test + "/" + file)) {
                    Files.copy(in, dest.toPath(), StandardCopyOption.REPLACE_EXISTING);
                }
            }
            File report = new File(root, "result.txt");
            ProcessBuilder cmd = new ProcessBuilder(lib + "/libaotrun.so", test + ".dll", mode);
            cmd.directory(root).redirectErrorStream(true).redirectOutput(report);
            cmd.environment().put("LD_LIBRARY_PATH", lib);
            cmd.environment().put("HOME", root.getAbsolutePath());
            cmd.environment().put("TMPDIR", root.getAbsolutePath());
            proc = cmd.start();
            boolean ended = proc.waitFor(90, TimeUnit.SECONDS);
            if (!ended) proc.destroyForcibly().waitFor();
            byte[] data = new byte[16384];
            int n = 0;
            try (FileInputStream in = new FileInputStream(report)) {
                while (n < data.length) {
                    int count = in.read(data, n, data.length - n);
                    if (count < 0) break;
                    n += count;
                }
            }
            String text = new String(data, 0, n, StandardCharsets.UTF_8);
            append(text.replace(root.getAbsolutePath(), "<work>").replace(lib, "<lib>"));
            boolean pass = ended && proc.exitValue() == 0 && text.contains("PASS standalone IL2CPP\n");
            if (mode.equals("noise") && text.contains("NEON seed=1337 sha256=")) {
                append("Redmi 10C digest " + (text.contains("sha256=" + BASELINE) ? "matches" : "differs") + "\n");
            }
            append(!ended ? "FAIL timeout\n" : pass ? "PASS exit 0\n" : "FAIL exit " + proc.exitValue() + "\n");
        } finally {
            if (proc != null && proc.isAlive()) proc.destroyForcibly().waitFor();
            remove(root);
        }
    }

    private static void remove(File file) {
        File[] children = file.listFiles();
        if (children != null) for (File child : children) remove(child);
        file.delete();
    }
}
