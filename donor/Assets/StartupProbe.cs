using UnityEngine;

namespace Larnneire
{
    public static class StartupProbe
    {
        public static bool Initialized { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        public static void AttachProbe()
        {
            Debug.Log("Larnneire after scene load");
            var root = GameObject.Find("Probe");
            if (!root)
            {
                Debug.LogError("Larnneire missing Probe root");
                return;
            }
            if (!root.GetComponent<ProbeScene>())
            {
                Debug.Log("Larnneire attaching ProbeScene");
                root.AddComponent<ProbeScene>();
            }
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        public static void BeforeScene()
        {
            Initialized = true;
            Debug.Log("Larnneire startup callback ran before scene load");
        }
    }
}
