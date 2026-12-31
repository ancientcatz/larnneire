package io.github.ancientcatz.larnneire.donor;

import java.io.*;

public class TombstoneTest {
    static String parse(byte[] input, int pid) throws IOException {
        return Tombstone.read(new ByteArrayInputStream(input), pid);
    }
    public static void main(String[] args) throws Exception {
        // Two threads, faulting TID 7. Omit the non-faulting frame and directory.
        byte[] trace = {40,5,48,7, (byte)130,1,10,8,6,18,6,34,4,8,1,40,1,
            (byte)130,1,22,8,7,18,18,34,16,8,42,50,9,47,120,47,108,105,98,46,115,111,66,1,97};
        String expected = "Native backtrace TID 7\n#0 lib.so +0x2a build=a\n";
        if (!parse(trace,5).equals(expected)) throw new AssertionError();
        try { parse(trace,6); throw new AssertionError(); } catch (IOException ok) {}
        trace[19] = 100;
        try { parse(trace,5); throw new AssertionError(); } catch (IOException ok) {}
        System.out.println("Native trace tests passed");
    }
}
