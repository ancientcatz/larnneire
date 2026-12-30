package io.github.ancientcatz.larnneire

import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.security.MessageDigest
import java.util.zip.ZipFile

fun InputStream.transferBounded(out: OutputStream, limit: Long) {
    val buffer = ByteArray(65536)
    var total = 0L
    while (true) {
        val n = read(buffer)
        if (n < 0) return
        total += n
        require(total <= limit) { "Input exceeds import size limit" }
        out.write(buffer, 0, n)
    }
}

fun File.digest(): String {
    val hash = MessageDigest.getInstance("SHA-256")
    inputStream().use { input ->
        val block = ByteArray(65536)
        while (true) {
            val n = input.read(block)
            if (n < 0) break
            hash.update(block, 0, n)
        }
    }
    return hash.digest().joinToString("") { "%02x".format(it) }
}

// Deliberately accept only a flat single-library subset of AdrenoTools ZIPs.
fun unpack(zip: File, dest: File, parse: (String) -> String): String {
    ZipFile(zip).use { z ->
        require(z.size() == 2) { "Expected only meta.json and one library" }
        val meta = requireNotNull(z.getEntry("meta.json"))
        require(meta.size in 1..16384)
        val metadata = java.io.ByteArrayOutputStream()
        z.getInputStream(meta).use { it.transferBounded(metadata, 16384) }
        val name = parse(metadata.toString("UTF-8"))
        require(Regex("[A-Za-z0-9_.+-]{1,128}\\.so").matches(name)) { "Invalid library name" }
        val lib = requireNotNull(z.getEntry(name))
        val file = File(dest, name)
        require(file.createNewFile())
        z.getInputStream(lib).use { input ->
            file.outputStream().use { input.transferBounded(it, 256L shl 20) }
        }
        val b = ByteArray(64)
        file.inputStream().use { java.io.DataInputStream(it).readFully(b) }
        require(b.take(7) == listOf<Byte>(127,69,76,70,2,1,1) &&
            b[16].toInt() == 3 && b[17].toInt() == 0 &&
            b[18].toInt() == -73 && b[19].toInt() == 0) { "Expected ARM64 little-endian ELF shared object" }
        require(file.setReadOnly())
        return name
    }
}
