package io.github.ancientcatz.larnneire.stable;

import android.app.Activity;
import android.content.Intent;
import android.widget.Button;
import android.widget.TextView;
import java.io.*;
import java.nio.file.*;
import java.util.zip.*;

final class Content {
    static final String VERSION = "0.23.362.1";
    static final long LIMIT = 1024L * 1024 * 1024;

    static void start(Activity activity, Button start, TextView report) {
        start.setEnabled(false);
        report.setText("Preparing game files. Keep this window open.");
        new Thread(() -> {
            try {
                File root = activity.getExternalFilesDir(null);
                if (root == null) throw new IOException("App storage unavailable");
                install(root, () -> activity.getAssets().open("elin-content/content.zip"));
                activity.runOnUiThread(() -> {
                    if (activity.isDestroyed() || activity.isFinishing()) return;
                    start.setEnabled(true);
                    activity.startActivity(new Intent(activity, Player.class));
                });
            } catch (Exception e) {
                activity.runOnUiThread(() -> {
                    report.setText("Content installation failed. " + e.getMessage());
                    start.setEnabled(true);
                });
            }
        }, "ContentInstaller").start();
    }

    interface Archive { InputStream open() throws IOException; }

    static synchronized void install(File root, Archive archive) throws IOException {
        File dest = new File(root, "Content");
        File marker = new File(dest, ".complete-" + VERSION);
        if (marker.isFile() && new File(dest, "Package/_Elona").isDirectory()) return;
        if (dest.exists()) throw new IOException("Existing Content directory is incomplete");
        if (root.getUsableSpace() < LIMIT) throw new IOException("Free at least 1 GiB");
        Path stage = Files.createTempDirectory(root.toPath(), ".install-");
        try {
            try (ZipInputStream in = new ZipInputStream(new BufferedInputStream(archive.open()))) {
                byte[] buf = new byte[65536];
                long total = 0;
                int count = 0;
                for (ZipEntry entry; (entry = in.getNextEntry()) != null;) {
                    String name = entry.getName();
                    Path path = stage.resolve(name).normalize();
                    if (!path.startsWith(stage) || java.util.Arrays.asList(name.split("/")).contains("..") || name.contains("\\"))
                        throw new IOException("Invalid content path");
                    if (entry.isDirectory()) continue;
                    Files.createDirectories(path.getParent());
                    try (OutputStream out = Files.newOutputStream(path, StandardOpenOption.CREATE_NEW)) {
                        for (int n; (n = in.read(buf)) != -1;) {
                            total += n;
                            if (total > LIMIT) throw new IOException("Unexpected archive size");
                            out.write(buf, 0, n);
                        }
                    }
                    count++;
                }
                if (count != 2255 || total != 840811366L || !Files.isDirectory(stage.resolve("Package/_Elona")))
                    throw new IOException("Incomplete stable content");
            }
            Files.createFile(stage.resolve(marker.getName()));
            Files.move(stage, dest.toPath());
        } finally {
            if (Files.exists(stage)) {
                try (java.util.stream.Stream<Path> paths = Files.walk(stage)) {
                    for (Path path : (Iterable<Path>) paths.sorted(java.util.Comparator.reverseOrder())::iterator)
                        Files.deleteIfExists(path);
                }
            }
        }
    }
}
