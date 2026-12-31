package io.github.ancientcatz.larnneire.donor;

import java.io.*;
import java.nio.charset.StandardCharsets;

// Android 13 debuggerd/proto/tombstone.proto. Only decode the crashing thread's frames.
final class Tombstone {
    private final byte[] data;
    private final int start, end;
    private int pos, field;
    private long number;
    private Tombstone bytes;

    private Tombstone(byte[] data, int start, int end) {
        this.data = data;
        this.start = this.pos = start;
        this.end = end;
    }

    private long varint() throws IOException {
        long n = 0;
        for (int shift = 0; shift < 64 && pos < end; shift += 7) {
            int b = data[pos++] & 255;
            if (shift == 63 && b > 1) break;
            n |= (long)(b & 127) << shift;
            if (b < 128) return n;
        }
        throw new IOException("Invalid protobuf integer");
    }

    private boolean next() throws IOException {
        if (pos == end) return false;
        long tag = varint();
        if (tag < 8 || tag > 0xffffffffL) throw new IOException("Invalid protobuf tag");
        field = (int)(tag >>> 3);
        bytes = null;
        number = 0;
        int wire = (int)(tag & 7);
        if (wire == 0) number = varint();
        else {
            long len = wire == 2 ? varint() : wire == 1 ? 8 : wire == 5 ? 4 : -1;
            if (len < 0 || len > end - pos) throw new IOException("Invalid protobuf length");
            if (wire == 2) bytes = new Tombstone(data, pos, pos + (int)len);
            pos += (int)len;
        }
        return true;
    }

    private String label() {
        String s = new String(data, start, Math.min(end - start, 512), StandardCharsets.UTF_8);
        return s.substring(s.lastIndexOf('/') + 1).replaceAll("[\\p{Cntrl}]", "?");
    }

    private String frame() throws IOException {
        long pc = 0, offset = 0;
        String file = "unknown", symbol = "", id = "";
        while (next()) {
            if (field == 1) pc = number;
            if (field == 5) offset = number;
            if (bytes == null) continue;
            if (field == 6) file = bytes.label();
            if (field == 4) symbol = bytes.label();
            if (field == 8) id = bytes.label();
        }
        return file + " +0x" + Long.toHexString(pc) +
            (symbol.isEmpty() ? "" : " " + symbol + "+" + offset) +
            (id.isEmpty() ? "" : " build=" + id);
    }

    static String read(InputStream in, int pid) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        for (int n; (n = in.read(buffer)) != -1;) {
            if (out.size() + n > 8 * 1024 * 1024) throw new IOException("Trace too large");
            out.write(buffer, 0, n);
        }
        Tombstone root = new Tombstone(out.toByteArray(), 0, out.size());
        long tid = 0, owner = 0;
        while (root.next()) {
            if (root.field == 5) owner = root.number;
            if (root.field == 6) tid = root.number;
        }
        if (owner != pid || tid <= 0) throw new IOException("Trace PID or thread mismatch");
        root.pos = 0;
        while (root.next()) {
            if (root.field != 16 || root.bytes == null) continue;
            Tombstone entry = root.bytes, thread = null;
            long key = 0;
            while (entry.next()) {
                if (entry.field == 1) key = entry.number;
                if (entry.field == 2) thread = entry.bytes;
            }
            if (key != tid || thread == null) continue;
            StringBuilder result = new StringBuilder();
            int count = 0;
            while (count < 24 && thread.next()) {
                if (thread.field == 4 && thread.bytes != null)
                    result.append("#").append(count++).append(" ").append(thread.bytes.frame()).append('\n');
            }
            if (count > 0) return "Native backtrace TID " + tid + "\n" + result;
        }
        return "No native frames recorded\n";
    }
}
