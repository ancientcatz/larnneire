package io.github.ancientcatz.larnneire.donor;

import android.os.Bundle;
import android.os.Process;
import android.util.Log;
import com.unity3d.player.UnityPlayerActivity;
import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;

public final class Player extends UnityPlayerActivity {
    @Override protected String updateUnityCommandLineArguments(String ignored) {
        return "-force-gles30";
    }

    private void stage(String message) {
        Log.i("Larnneire", message);
        try {
            Files.write(new File(getFilesDir(), "player.stage").toPath(),
                (message + "\n").getBytes(StandardCharsets.UTF_8));
        } catch (java.io.IOException e) { Log.e("Larnneire", "Cannot record stage", e); }
    }

    @Override protected void onCreate(Bundle state) {
        try {
            Files.write(new File(getFilesDir(), "player.pid").toPath(),
                Integer.toString(Process.myPid()).getBytes(StandardCharsets.US_ASCII));
        } catch (java.io.IOException e) {
            Log.e("Larnneire", "Cannot record player PID", e);
        }
        stage("Entering UnityPlayerActivity");
        super.onCreate(state);
        stage("UnityPlayerActivity created");
    }
}
