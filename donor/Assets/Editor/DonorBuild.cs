using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace Larnneire
{
    public static class DonorBuild
    {
        public static void Build()
        {
            if (Application.unityVersion != "2021.3.45f2")
                throw new BuildFailedException("Unexpected editor " + Application.unityVersion);
            if (typeof(ProbeScene).Assembly.GetName().Name != "Android")
                throw new BuildFailedException("ProbeScene must belong to Android.dll");
            string output = Environment.GetEnvironmentVariable("LARNNEIRE_OUTPUT");
            if (string.IsNullOrEmpty(output) || !Path.IsPathRooted(output))
                throw new BuildFailedException("Set an absolute LARNNEIRE_OUTPUT");
            GraphicsDeviceType[] graphics;
            switch (Environment.GetEnvironmentVariable("LARNNEIRE_BACKEND"))
            {
                case "gles": graphics = new[] { GraphicsDeviceType.OpenGLES3 }; break;
                case "vulkan": graphics = new[] { GraphicsDeviceType.Vulkan }; break;
                case "auto": graphics = new[] { GraphicsDeviceType.Vulkan, GraphicsDeviceType.OpenGLES3 }; break;
                default: throw new BuildFailedException("Unknown graphics backend");
            }
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Android, BuildTarget.Android))
                throw new BuildFailedException("Android platform support missing");
            foreach (var name in new[] { "libLarnneireNoise.so", "libFastNoiseSIMD_CLib.so" })
            {
                var importer = AssetImporter.GetAtPath("Assets/Plugins/Android/arm64-v8a/" + name) as PluginImporter;
                if (importer == null) throw new BuildFailedException("Missing native noise test");
                importer.SetCompatibleWithAnyPlatform(false);
                importer.SetCompatibleWithEditor(false);
                importer.SetCompatibleWithPlatform(BuildTarget.Android, true);
                importer.SetPlatformData(BuildTarget.Android, "CPU", "ARM64");
                importer.SaveAndReimport();
            }

            PlayerSettings.companyName = "Larnneire";
            PlayerSettings.productName = "Larnneire Donor";
            PlayerSettings.bundleVersion = "0.1.0";
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, "io.github.ancientcatz.larnneire.donor");
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel33;
            PlayerSettings.Android.targetSdkVersion = AndroidSdkVersions.AndroidApiLevel33;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, graphics);
            EditorUserBuildSettings.buildAppBundle = false;
            EditorUserBuildSettings.exportAsGoogleAndroidProject = false;
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            new GameObject("Probe").AddComponent<ProbeScene>();
            const string scenePath = "Assets/Probe.unity";
            if (!EditorSceneManager.SaveScene(scene, scenePath)) throw new BuildFailedException("Scene save failed");
            var saved = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            var roots = saved.GetRootGameObjects();
            if (roots.Length != 1 || roots[0].name != "Probe" || !roots[0].activeSelf ||
                roots[0].GetComponent<ProbeScene>() == null || !roots[0].GetComponent<ProbeScene>().enabled)
                throw new BuildFailedException("Saved scene lost its active ProbeScene component");
            var report = BuildPipeline.BuildPlayer(new[] { scenePath }, output, BuildTarget.Android, BuildOptions.None);
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException("Android build failed: " + report.summary.result);
            Debug.Log("Larnneire donor built: " + report.summary.totalSize);
        }
    }
}
