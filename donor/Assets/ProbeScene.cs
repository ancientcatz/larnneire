using System;
using System.IO;
using UnityEngine;

namespace Larnneire
{
    public sealed class ProbeScene : MonoBehaviour
    {
        [Serializable]
        public sealed class State
        {
            public int schema;
            public int seed;
        }

        private Texture2D texture;
        private int slot = 1;
        private int seed;
        private string status = "Starting";
        private string driver;
        private bool ready;
        private string storage;
        private GUIStyle text, buttons;

        private void Start()
        {
            Debug.Log("Larnneire ProbeScene.Start");
            if (!StartupProbe.Initialized) Debug.LogError("Larnneire startup callback missing");
            Application.targetFrameRate = 30;
            storage = Application.persistentDataPath;
            driver = SystemInfo.graphicsDeviceType + " / " + SystemInfo.graphicsDeviceName;
            Debug.Log("Larnneire graphics " + driver + " " + SystemInfo.graphicsDeviceVersion +
                      " unity=" + Application.unityVersion);
            Check("ETC2 shader", MobileTexture.Verify);
            var camera = new GameObject("Probe camera").AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.04f, 0.08f, 0.12f);
            texture = new Texture2D(Noise.Width, Noise.Width, TextureFormat.RGBA32, false);
            texture.filterMode = FilterMode.Point;
            Application.lowMemory += LowMemory;
            Check("AOT", AotSmoke.Verify);
            Select(1);
        }

        private static void Check(string name, Action test)
        {
            try { test(); Debug.Log("Larnneire " + name + " passed"); }
            catch (Exception e) { Debug.LogError("Larnneire " + name + " failed " + e); }
        }

        private string SavePath(int index)
        {
            return Path.Combine(storage, "donor-saves", "slot-" + index + ".json");
        }

        private void Select(int index)
        {
            try
            {
                string path = SavePath(index);
                int initial = 1337;
                if (File.Exists(path))
                {
                    if (new FileInfo(path).Length > 1024) throw new InvalidDataException("Oversized state");
                    var restored = JsonUtility.FromJson<State>(File.ReadAllText(path));
                    if (restored == null || restored.schema != 1 || restored.seed < 1337 || restored.seed > 99999)
                        throw new InvalidDataException("Invalid state");
                    initial = restored.seed;
                }
                RenderGrid(index, initial);
            }
            catch (Exception e) { Fail(e); }
        }

        private void RenderGrid(int index, int nextSeed)
        {
            byte[] rgb = null;
            string dir = Profile.Root(storage, index);
            if (Directory.Exists(dir)) rgb = Profile.ReadPalette(storage, index);
            float[] values = Noise.Sample(nextSeed, out int level);
            if (level != 5) throw new InvalidOperationException("Expected ARM NEON");
            string digest = Noise.Digest(values);
            if (nextSeed == 1337) NoiseSmoke.Verify(digest);
            var state = new State { schema = 1, seed = nextSeed };
            string encoded = JsonUtility.ToJson(state);
            var check = JsonUtility.FromJson<State>(encoded);
            if (check == null || check.schema != 1 || check.seed != nextSeed)
                throw new InvalidDataException("JSON round trip");

            var pixels = new Color32[values.Length];
            for (int i = 0; i < pixels.Length; ++i)
            {
                byte v = (byte)Mathf.Clamp((values[i] + 1f) * 127.5f, 0, 255);
                int p = v * 3;
                pixels[i] = rgb == null ? new Color32(v, v, v, 255)
                    : new Color32(rgb[p], rgb[p + 1], rgb[p + 2], 255);
            }
            string path = SavePath(index);
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path + ".tmp", encoded);
            if (File.Exists(path)) File.Replace(path + ".tmp", path, null);
            else File.Move(path + ".tmp", path);
            texture.SetPixels32(pixels);
            texture.Apply(false);
            seed = nextSeed;
            slot = index;
            ready = true;
            status = driver + "\nSlot " + slot + " / " + (rgb == null ? "built-in" : "external") +
                     " / seed " + seed + " / NEON " + digest.Substring(0, 12);
            Debug.Log("Larnneire " + status + " sha256=" + digest);
        }

        private void Fail(Exception e)
        {
            status = driver + "\nFailed: " + e.GetType().Name + ". Check logcat and reselect a slot.";
            ready = false;
            Debug.LogException(e);
        }

        private void OnGUI()
        {
            if (texture == null) return;
            if (text == null)
            {
                text = new GUIStyle(GUI.skin.label) { wordWrap = true };
                buttons = new GUIStyle(GUI.skin.button);
            }
            Rect area = Screen.safeArea;
            float w = area.width, h = area.height;
            int size = Mathf.Max(14, (int)(Mathf.Min(w, h) / 24));
            text.fontSize = size;
            float side = Mathf.Min(w * 0.48f, h * 0.9f);
            GUI.BeginGroup(new Rect(area.x, Screen.height - area.yMax, w, h));
            if (ready) GUI.DrawTexture(new Rect(0, (h - side) / 2, side, side), texture);
            buttons.fontSize = size;
            float x = side + w * 0.03f, span = w - x;
            GUI.Label(new Rect(x, h * 0.04f, span, h * 0.44f), status, text);
            if (GUI.Button(new Rect(x, h * 0.50f, span * 0.48f, h * 0.18f), "Slot 1", buttons)) Select(1);
            if (GUI.Button(new Rect(x + span * 0.52f, h * 0.50f, span * 0.48f, h * 0.18f), "Slot 2", buttons)) Select(2);
            if (ready && GUI.Button(new Rect(x, h * 0.73f, span, h * 0.18f), "Next seed", buttons))
            {
                try { RenderGrid(slot, seed >= 99999 ? 1337 : seed + 1); }
                catch (Exception e) { Fail(e); }
            }
            GUI.EndGroup();
        }

        private void LowMemory() { Debug.LogWarning("Larnneire low memory"); }
        private void OnApplicationPause(bool paused) { Debug.Log("Larnneire paused=" + paused); }
        private void OnDestroy()
        {
            Application.lowMemory -= LowMemory;
            if (texture != null) Destroy(texture);
        }
    }
}
