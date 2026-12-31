package io.github.ancientcatz.larnneire.donor;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.*;
import android.os.Bundle;
import android.os.Build;
import android.widget.*;
import java.io.*;
import java.nio.file.Files;
import java.util.concurrent.TimeUnit;

public final class Report extends Activity {
    private TextView report;
    private File pidFile;
    private int revision;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        pidFile = new File(getFilesDir(), "player.pid");
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        int pad = (int)(18 * getResources().getDisplayMetrics().density);
        view.setPadding(pad, pad, pad, pad);
        TextView title = new TextView(this);
        title.setText("Larnneire  /  Unity GLES3");
        title.setTextSize(24);
        view.addView(title);
        Button start = new Button(this);
        start.setText("Start Unity test");
        start.setOnClickListener(v -> {
            revision++;
            pidFile.delete();
            startActivity(new Intent(this, Player.class));
        });
        view.addView(start);
        ScrollView scroll = new ScrollView(this);
        report = new TextView(this);
        report.setTextIsSelectable(true);
        scroll.addView(report);
        view.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        Button refresh = new Button(this);
        refresh.setText("Refresh report");
        refresh.setOnClickListener(v -> refresh());
        view.addView(refresh);
        Button copy = new Button(this);
        copy.setText("Copy report");
        copy.setOnClickListener(v -> getSystemService(ClipboardManager.class)
            .setPrimaryClip(ClipData.newPlainText("Unity test", report.getText())));
        view.addView(copy);
        setContentView(view);
    }

    @Override protected void onResume() {
        super.onResume();
        refresh();
    }

    private void refresh() {
        int current = ++revision;
        if (!pidFile.isFile()) {
            report.setText("Synthetic scene only. Return here with Back after the test. " +
                "If Unity closes or hangs, reopen this app and copy the report before running again.");
            return;
        }
        report.setText("Reading this app's Unity process log…");
        new Thread(() -> {
            StringBuilder text = new StringBuilder("Larnneire Unity 0.4 · " + Build.MODEL +
                " · API " + Build.VERSION.SDK_INT + "\n");
            try {
                int pid = Integer.parseInt(new String(Files.readAllBytes(pidFile.toPath()), "US-ASCII"));
                if (pid < 1) throw new IOException("Invalid player PID");
                for (ApplicationExitInfo exit : getSystemService(ActivityManager.class)
                        .getHistoricalProcessExitReasons(getPackageName(), pid, 1)) {
                    if (exit.getTimestamp() >= pidFile.lastModified() &&
                        exit.getPid() == pid && (getPackageName() + ":player").equals(exit.getProcessName())) {
                        text.append("Player exit reason ").append(exit.getReason())
                            .append(" status ").append(exit.getStatus()).append('\n');
                        if (exit.getReason() == ApplicationExitInfo.REASON_CRASH_NATIVE) {
                            try (InputStream stream = exit.getTraceInputStream()) {
                                text.append(stream == null ? "Native trace unavailable\n" : Tombstone.read(stream, pid));
                            } catch (IOException | RuntimeException e) {
                                text.append("Trace unavailable: ").append(e.getClass().getSimpleName()).append('\n');
                            }
                        }
                    }
                }
                File marker = new File(getFilesDir(), "player.stage");
                if (marker.isFile() && marker.lastModified() >= pidFile.lastModified())
                    text.append(new String(Files.readAllBytes(marker.toPath()), "UTF-8"));
                // Only this app's own player PID and selected engine/runtime tags.
                File dump = File.createTempFile("unity", ".log", getCacheDir());
                try {
                    Process p = new ProcessBuilder("/system/bin/logcat", "-d", "-v", "brief",
                        "-b", "main", "-b", "crash", "--pid=" + pid, "Unity:V", "CRASH:E", "Larnneire:V", "AndroidRuntime:E",
                        "libc:F", "il2cpp:V", "*:S").redirectErrorStream(true).redirectOutput(dump).start();
                    if (!p.waitFor(5, TimeUnit.SECONDS)) p.destroyForcibly().waitFor();
                    try (BufferedReader in = new BufferedReader(new FileReader(dump))) {
                        String line;
                        while ((line = in.readLine()) != null && text.length() < 24000)
                            text.append(line).append('\n');
                    }
                    if (dump.length() == 0) text.append("No player logs available.\n");
                } finally { dump.delete(); }
            } catch (Exception e) { text.append(e.toString()); }
            runOnUiThread(() -> { if (revision == current) report.setText(text.toString()); });
        }).start();
    }
}
