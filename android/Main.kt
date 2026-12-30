package io.github.ancientcatz.larnneire

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.os.Build
import android.util.Log
import android.widget.*
import java.io.File
import kotlin.concurrent.thread
import org.json.JSONObject

class Main : Activity() {
    private val prefs by lazy { getSharedPreferences("diagnostics", MODE_PRIVATE) }
    private val drivers by lazy { File(filesDir, "drivers").apply { mkdirs() } }
    private lateinit var body: LinearLayout
    private var step = -1
    private val modes = listOf("Vulkan", "GLES", "Noise")
    private val selectedDriver: File?
        get() = prefs.getString("batchDriver", null)?.takeIf { it.matches(hex) }
            ?.let { File(drivers, it).listFiles()?.singleOrNull() }?.takeIf { it.isFile }
    private var pending = ""
    private val hex = Regex("[0-9a-f]{64}")

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        step = state?.getInt("step", -1) ?: -1
        pending = state?.getString("pending").orEmpty()
        render()
    }

    override fun onSaveInstanceState(state: Bundle) {
        state.putInt("step", step)
        state.putString("pending", pending)
        super.onSaveInstanceState(state)
    }

    private fun label(msg: String) {
        body.addView(TextView(this).apply { text = msg; setTextIsSelectable(true); textSize = 16f })
    }

    private fun button(title: String, action: () -> Unit) {
        body.addView(Button(this).apply { text = title; setOnClickListener { action() } })
    }

    private fun render() {
        body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32,48,32,48) }
        setContentView(ScrollView(this).apply { addView(body) })
        label("Larnneire  /  ARM64 diagnostics\n${Build.MODEL} · Android ${Build.VERSION.RELEASE}")
        label(prefs.getString("status","Run a system test first.").orEmpty())
        val selectedLib = selectedDriver
        button("Run all tests" + (selectedLib?.let { " · + custom Vulkan " + it.parentFile!!.name.take(8) } ?: "")) {
            if (step == -1) {
                step = 0
                probe(modes.first())
            }
        }
        button("System Vulkan · shader test") { probe("Vulkan") }
        button("System OpenGL ES 3") { probe("GLES") }
        button("FastNoiseSIMD · ARM64 test") { probe("Noise") }
        button("Review & export results") { review() }
        label("PC build reports · metadata only")
        button("Import inspect JSON") { pick(1) }
        val selected = prefs.getString("current", "")
        for ((id, value) in prefs.all.toSortedMap()) if (id.matches(hex)) {
            button("${if (id == selected) "✓ " else ""}$value · ${id.take(12)}") {
                prefs.edit().putString("current",id).apply()
                render()
            }
        }
        label("No supported game profiles yet. No game code will run.")
        label("Experimental Turnip packages · trusted sources only")
        button("Import driver ZIP") {
            val input = EditText(this).apply { hint = "Expected package SHA-256" }
            AlertDialog.Builder(this).setTitle("Verify against an independent trusted digest")
                .setView(input).setPositiveButton("Choose") { _,_ ->
                    pending = input.text.toString().trim().lowercase()
                    if (pending.matches(hex)) pick(2) else status("Expected 64 hex digits")
                }.setNegativeButton("Cancel", null).show()
        }
        for (dir in drivers.listFiles().orEmpty().filter { it.name.matches(hex) }) {
            val lib = dir.listFiles()?.singleOrNull() ?: continue
            label("${lib.name}\n${dir.name}")
            button("Test custom Vulkan once") {
                AlertDialog.Builder(this).setTitle("Run native code with app privileges?")
                    .setMessage("Only proceed if you trust this driver and have verified GPU support. A separate process is not a security sandbox.")
                    .setPositiveButton("Run once") { _,_ -> probe("Turnip",lib) }
                    .setNegativeButton("Cancel",null).show()
            }
            if (lib == selectedLib) {
                button("Exclude from Run all") {
                    prefs.edit().remove("batchDriver").apply()
                    render()
                }
            } else if (Build.SOC_MANUFACTURER.equals("Qualcomm", ignoreCase = true)) {
                button("Include in Run all") {
                    AlertDialog.Builder(this).setTitle("Trust this driver for future runs?")
                        .setMessage("Each tap of Run all will execute this native driver with app privileges until excluded. Only enable a trusted, compatible driver.\n" + dir.name)
                        .setPositiveButton("Include") { _, _ ->
                            prefs.edit().putString("batchDriver", dir.name).apply()
                            render()
                        }.setNegativeButton("Cancel", null).show()
                }
            }
            button("Remove ${dir.name.take(10)}") {
                if (lib == selectedLib) prefs.edit().remove("batchDriver").apply()
                dir.deleteRecursively()
                render()
            }
        }
    }

    private fun report(): String = buildString {
        appendLine("Larnneire 0.4 · ARM64 diagnostics")
        appendLine("${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} · SDK ${Build.VERSION.SDK_INT}")
        appendLine("SoC ${Build.SOC_MODEL}")
        appendLine()
        append(prefs.getString("history", "").orEmpty().ifBlank { "No tests recorded. Run a probe first." })
    }

    private fun review() {
        val text = report()
        AlertDialog.Builder(this).setTitle("Latest 12 tests · newest first")
            .setMessage(text)
            .setPositiveButton("Share") { _, _ ->
                val send = Intent(Intent.ACTION_SEND).setType("text/plain")
                    .putExtra(Intent.EXTRA_TEXT, text)
                startActivity(Intent.createChooser(send, "Share test results"))
            }
            .setNeutralButton("Copy") { _, _ ->
                getSystemService(android.content.ClipboardManager::class.java)
                    .setPrimaryClip(android.content.ClipData.newPlainText("Larnneire diagnostics", text))
            }
            .setNegativeButton("Save TXT") { _, _ ->
                startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain")
                    .putExtra(Intent.EXTRA_TITLE, "larnneire-results.txt"), 4)
            }.show()
    }

    private fun saveReport(uri: android.net.Uri) {
        val text = report()
        thread {
            val saved = runCatching {
                checkNotNull(contentResolver.openOutputStream(uri, "wt")).use {
                    it.write(text.toByteArray())
                }
            }.isSuccess
            runOnUiThread {
                Toast.makeText(this, if (saved) "Report saved" else "Save failed. Try another location.",
                    Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun pick(code: Int) {
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),code)
    }

    private fun status(msg: String) {
        prefs.edit().putString("status", msg).apply()
        render()
    }

    private fun probe(mode: String, lib: File? = null) {
        if (mode == "Turnip" && !Build.SOC_MANUFACTURER.equals("Qualcomm", ignoreCase = true)) {
            status("Custom test requires a confirmed Qualcomm SoC")
            return
        }
        // Each activity terminates its process. Never dispatch the next test into a dying process.
        val activity = when (mode) {
            "GLES" -> GlProbe::class.java
            "Noise" -> NoiseProbe::class.java
            "Turnip" -> DriverProbe::class.java
            else -> Probe::class.java
        }
        val intent = Intent(this,activity).putExtra("mode",mode)
        if (step >= 0) intent.putExtra("progress", "${step+1}/${modes.size + if (selectedDriver == null) 0 else 1} · ")
        if (lib != null) intent.putExtra("lib",lib.path)
        val header = "v0.4 · " + java.time.Instant.now().toString() +
            (lib?.let { " · driver SHA-256 " + it.parentFile!!.name } ?: "")
        val previous = prefs.getString("history", "").orEmpty().split("\n\n---\n\n")
            .take(11).joinToString("\n\n---\n\n")
        val interrupted = "$mode interrupted or failed. Retry a system test."
        // Keep the interrupted entry if the native process dies without returning.
        prefs.edit().putString("status", interrupted)
            .putString("history", entry(header, interrupted, previous))
            .putString("header", header).putString("previous", previous).commit()
        startActivityForResult(intent,3)
    }

    private fun entry(header: String, result: String, previous: String): String =
        "$header\n${result.take(4096)}" + if (previous.isEmpty()) "" else "\n\n---\n\n$previous"

    override fun onActivityResult(code: Int, result: Int, data: Intent?) {
        super.onActivityResult(code,result,data)
        if (result != RESULT_OK) {
            if (code == 3) step = -1
            render()
            return
        }
        if (code == 3) {
            val msg = data?.getStringExtra("result") ?: "No result"
            val header = prefs.getString("header", "").orEmpty()
            val previous = prefs.getString("previous", "").orEmpty()
            prefs.edit().putString("history", entry(header, msg, previous))
                .remove("header").remove("previous").apply()
            if (step >= 0) {
                step++
                val driver = selectedDriver
                when {
                    step < modes.size -> probe(modes[step])
                    step == modes.size && driver != null -> probe("Turnip", driver)
                    else -> {
                        val count = step
                        step = -1
                        status("$count tests recorded. Review the results for errors.")
                        review()
                    }
                }
            } else status(msg)
            return
        }
        val uri = data?.data ?: return
        if (code == 4) { saveReport(uri); return }
        val expected = pending
        thread {
            val msg = runCatching {
                val tmp = File.createTempFile("input",null,cacheDir)
                try {
                    requireNotNull(contentResolver.openInputStream(uri)).use { input ->
                        tmp.outputStream().use { input.transferBounded(it, if(code==1) 65536L else 256L shl 20) }
                    }
                    if (code==1) {
                        val report = JSONObject(tmp.readText())
                        val id = report.getString("SHA256")
                        require(id.matches(hex) && report.getInt("Schema")==1 && report.getString("Kind")=="PC")
                        val info = "Unity "+report.getString("Unity").take(32)+" · "+report.getString("Backend").take(32)
                        prefs.edit().putString(id,info).putString("current",id).apply()
                        "Selected ${id.take(12)}"
                    } else {
                        require(tmp.digest()==expected) { "Driver digest mismatch" }
                        val stage = java.nio.file.Files.createTempDirectory(drivers.toPath(),"stage").toFile()
                        try {
                            val name = unpack(tmp,stage) {
                                val m=JSONObject(it)
                                require(m.getInt("schemaVersion")==1 && m.getInt("minApi") in 1..Build.VERSION.SDK_INT)
                                require(m.getString("name").isNotBlank())
                                m.getString("libraryName")
                            }
                            require(stage.renameTo(File(drivers,expected))) { "Already imported or storage unavailable" }
                            "Imported $name. GPU compatibility unverified."
                        } finally { stage.deleteRecursively() }
                    }
                } finally { tmp.delete() }
            }.getOrElse { "Import failed (${it.javaClass.simpleName}). Check format, digest, ABI and API." }
            runOnUiThread { if (!isDestroyed) status(msg) }
        }
    }
}

class GlProbe : Probe()
class NoiseProbe : Probe()
class DriverProbe : Probe()

open class Probe : Activity() {
    private external fun noiseGrid(seed: Int, grid: FloatArray): Int

    private fun testNoise(): String {
        System.loadLibrary("LarnneireNoise")
        val a = FloatArray(4096)
        val b = FloatArray(a.size)
        val level = noiseGrid(1337, a)
        require(level == 5 && a.all { it.isFinite() } && a.any { it != a[0] })
        require(noiseGrid(1337, b) == level && a.contentEquals(b))
        require(noiseGrid(1338, b) == level && !a.contentEquals(b))
        val buffer = java.nio.ByteBuffer.allocate(a.size * 4).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        buffer.asFloatBuffer().put(a)
        val sha = java.security.MessageDigest.getInstance("SHA-256").digest(buffer.array())
        return "NEON · 64×64 · seed 1337 · repeat passed\n" +
            sha.joinToString("") { "%02x".format(it) }
    }

    private external fun check(gl: Boolean, hooks: String, dir: String, name: String): String
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val mode = intent.getStringExtra("mode")
        val file = intent.getStringExtra("lib")?.let { File(it) }
        setContentView(TextView(this).apply { text = intent.getStringExtra("progress").orEmpty() + "Testing $mode…" })
        thread {
            val start = android.os.SystemClock.elapsedRealtime()
            Log.i("Larnneire","Starting $mode ${file?.parentFile?.name.orEmpty()}")
            val output = runCatching {
                if (mode == "Noise") testNoise() else {
                    System.loadLibrary("probe")
                    check(mode=="GLES",applicationInfo.nativeLibraryDir,file?.parent.orEmpty()+"/",file?.name.orEmpty())
                }
            }.getOrElse { it.javaClass.simpleName }
            val msg = "$mode · ${android.os.SystemClock.elapsedRealtime()-start} ms\n$output"
            Log.i("Larnneire",msg)
            runOnUiThread { setResult(RESULT_OK,Intent().putExtra("result",msg)); finish() }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        if (isFinishing) android.os.Process.killProcess(android.os.Process.myPid())
    }
}
