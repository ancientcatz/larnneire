package io.github.ancientcatz.larnneire.stable;

import java.io.*;
import java.util.zip.*;

public final class ContentTest {
    public static void main(String[] args) throws IOException {
        File root = new File(args[0]);
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ZipOutputStream zip = new ZipOutputStream(bytes)) {
            zip.putNextEntry(new ZipEntry("../escape"));
            zip.write(1);
        }
        try {
            Content.install(root, () -> new ByteArrayInputStream(bytes.toByteArray()));
            throw new AssertionError("Traversal accepted");
        } catch (IOException expected) {
            if (!"Invalid content path".equals(expected.getMessage()) || root.list().length != 0)
                throw expected;
        }
        try (ZipFile apk = new ZipFile(args[1])) {
            Content.install(root, () -> apk.getInputStream(apk.getEntry("assets/elin-content/content.zip")));
        }
        Content.install(root, () -> { throw new AssertionError("Unnecessary reinstall"); });
        System.out.println("Content installation and reuse passed");
    }
}
