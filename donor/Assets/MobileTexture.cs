using System;
using UnityEngine;

namespace Larnneire
{
    public static class MobileTexture
    {
        public static void Verify()
        {
            const TextureFormat format = TextureFormat.ETC2_RGBA8;
            if (!SystemInfo.SupportsTextureFormat(format))
                throw new NotSupportedException("ETC2 RGBA8");
            var shader = Resources.Load<Shader>("CheckTexture");
            var payload = Resources.Load<TextAsset>("CheckBlocks");
            if (!shader || !shader.isSupported || !payload || payload.bytes.Length != 32)
                throw new InvalidOperationException("Missing mobile shader or texture blocks");
            var previous = RenderTexture.active;
            var target = RenderTexture.GetTemporary(8, 4, 0, RenderTextureFormat.ARGB32);
            Texture2D input = null, output = null;
            Material material = null;
            try
            {
                input = new Texture2D(8, 4, format, false);
                input.filterMode = FilterMode.Point;
                input.LoadRawTextureData(payload.bytes);
                input.Apply(false, true);
                material = new Material(shader);
                Graphics.Blit(input, target, material, 0);
                RenderTexture.active = target;
                output = new Texture2D(8, 4, TextureFormat.RGBA32, false);
                output.ReadPixels(new Rect(0, 0, 8, 4), 0, 0, false);
                // Red and blue BC1 source blocks must be blue and red after the shader.
                var pixels = output.GetPixels32();
                for (int i = 0; i < pixels.Length; i++)
                {
                    var c = pixels[i];
                    bool blue = i % 8 < 4;
                    if (c.a < 240 || c.g > 24 || (blue ? c.b : c.r) < 230 || (blue ? c.r : c.b) > 24)
                        throw new InvalidOperationException("ETC2 shader readback mismatch at " + i);
                }
            }
            finally
            {
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
                if (input) UnityEngine.Object.Destroy(input);
                if (output) UnityEngine.Object.Destroy(output);
                if (material) UnityEngine.Object.Destroy(material);
            }
        }
    }
}
