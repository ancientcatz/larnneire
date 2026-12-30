import io.github.ancientcatz.larnneire.*
import java.util.zip.ZipOutputStream
import java.util.zip.ZipEntry
import java.nio.file.Files

fun main() {
    val root = Files.createTempDirectory("driver-test").toFile()
    try {
        val sample = ByteArray(64)
        byteArrayOf(127,69,76,70,2,1,1).copyInto(sample)
        sample[16] = 3
        sample[18] = -73
        fun trial(name: String, bytes: ByteArray, valid: Boolean) {
            val dir = Files.createTempDirectory(root.toPath(),"case").toFile()
            val file = dir.resolve("driver.zip")
            ZipOutputStream(file.outputStream()).use {
                it.putNextEntry(ZipEntry("meta.json"))
                it.write(name.toByteArray())
                it.putNextEntry(ZipEntry(name))
                it.write(bytes)
            }
            val result = runCatching { unpack(file,dir) { it } }
            check(result.isSuccess == valid)
        }
        trial("turnip.so",sample,true)
        trial("../turnip.so",sample,false)
        trial("/turnip.so",sample,false)
        trial("turnip.so",sample.copyOf(12),false)
        trial("turnip.so",sample.clone().apply { this[18] = 62 },false)
        trial("turnip.so",sample.clone().apply { this[4] = 1 },false)
        check(!root.resolve("turnip.so").exists())
        check(runCatching { sample.inputStream().transferBounded(java.io.ByteArrayOutputStream(),63) }.isFailure)
        println("Driver archive checks passed")
    } finally { root.deleteRecursively() }
}
