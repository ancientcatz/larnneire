# Public source inventory

GitHub repository API snapshots. Date is last push, not last release. License labels are preliminary, see individual notices for exceptions. Public trees are leads, completeness unverified except as detailed in [review](research.md). Ref means architecture only, Tool means candidate component, Skip means unsuitable. BYOG engines require their own formats and content. None is an Elin player.

|Repository|License|Push|Classification, implementation and limits|
|---|---|---|---|
|[wild1walker/portmaster-unity](https://github.com/wild1walker/portmaster-unity)|MIT|2026-12-28|Primary host candidate, see comparison|
|[Producdevity/portmaster-unity-toolkit](https://github.com/Producdevity/portmaster-unity-toolkit)|MIT|2026-11-05|Tool, alternate Linux converter|
|[PepePondo/PortHub](https://github.com/PepePondo/PortHub)|GPL-3.0|2026-12-29|Ref, Android Mono shell|
|[zFitness/nx2arm](https://github.com/zFitness/nx2arm)|GPL-3.0|2026-12-28|Skip, Switch services|
|[PortsMaster/PortMaster-New](https://github.com/PortsMaster/PortMaster-New)|MIT|2026-12-28|Ref, Linux port manifest model|
|[Vwing/daggerfall-unity-android](https://github.com/Vwing/daggerfall-unity-android)|MIT|2026-10-23|Ref, Unity source build, Android UI and original data import require project access|
|[alexbatalov/fallout2-ce](https://github.com/alexbatalov/fallout2-ce)|NOASSERTION|2025-02-17|Ref, native multi-platform engine, external archives. Restrictive Sustainable Use terms|
|[OpenMW/openmw](https://github.com/OpenMW/openmw)|GPL-3.0|2026-12-29|Ref, C++ OSG on desktop, ordered data roots and content lists for mods|
|[vcmi/vcmi](https://github.com/vcmi/vcmi)|GPL-2.0|2026-12-29|Ref, C++ SDL desktop/Android launcher, separate engine updates and Heroes data validation|
|[OpenXcom/OpenXcom](https://github.com/OpenXcom/OpenXcom)|GPL-3.0|2026-09-28|Ref, desktop C++ SDL, UFO/TFTD rulesets and independent user folders|
|[diasurgical/DevilutionX](https://github.com/diasurgical/DevilutionX)|NOASSERTION|2026-12-29|Ref, native SDL Android/desktop, MPQ expansion detection. Sustainable Use terms|
|[OpenRCT2/OpenRCT2](https://github.com/OpenRCT2/OpenRCT2)|GPL-3.0|2026-12-29|Ref, C++ desktop, locate original assets and track object versions separately|
|[gemrb/gemrb](https://github.com/gemrb/gemrb)|GPL-2.0|2026-12-29|Ref, native SDL, per-game paths and plugins for Infinity formats|
|[scummvm/scummvm](https://github.com/scummvm/scummvm)|GPL-3.0|2026-12-29|Ref, C++ Android/desktop, detector tables, target IDs and separate save namespaces|
|[FNA-XNA/FNA](https://github.com/FNA-XNA/FNA)|MS-PL + exceptions|2026-12-23|Skip, C# XNA API plus FNA3D, requires XNA game code|
|[AssetRipper/AssetRipper](https://github.com/AssetRipper/AssetRipper)|GPL-3.0|2026-12-29|Tool, desktop .NET project export for forensic comparison, avoid bulk reconstruction by default|
|[Perfare/AssetStudio](https://github.com/Perfare/AssetStudio)|MIT|2022-12-08 archived|Skip as dependency, legacy .NET viewer useful as a second parser|
|[K0lb3/UnityPy](https://github.com/K0lb3/UnityPy)|MIT|2026-12-29|Tool, Python serialized objects and bundles, require lossless round-trip tests per schema|
|[jbevain/cecil](https://github.com/jbevain/cecil)|MIT|2026-12-14 archived|Integrated, .NET offline signature inventory only. Archived, no patching yet|
|[icsharpcode/ILSpy](https://github.com/icsharpcode/ILSpy)|MIT|2026-12-28|Tool, ilspycmd for independent .NET inspection, no native conversion|
|[SamboyCoding/Cpp2IL](https://github.com/SamboyCoding/Cpp2IL)|MIT|2026-12-24|Tool, .NET native/metadata inference, recovered stubs do not restore portable IL|
|[Perfare/Il2CppDumper](https://github.com/Perfare/Il2CppDumper)|MIT|2024-08-18|Tool, .NET ELF/PE plus metadata, declared Unity 5.3–2022.2, verify newer layouts|
|[pardeike/Harmony](https://github.com/pardeike/Harmony)|MIT|2026-12-27|Ref, .NET runtime interception adds backend and startup constraints, prefer offline IL|
|[BepInEx/BepInEx](https://github.com/BepInEx/BepInEx)|LGPL-2.1|2026-12-18|Ref, Mono/IL2CPP desktop injection and plugin discovery, no assumed Android bootstrap|
|[KhronosGroup/SPIRV-Cross](https://github.com/KhronosGroup/SPIRV-Cross)|Apache-2.0|2026-12-15|Tool, C++ SPIR-V reflection and GLSL ES emission, must map bindings|
|[KhronosGroup/glslang](https://github.com/KhronosGroup/glslang)|NOASSERTION|2026-12-28|Tool, C++ GLSL/HLSL to SPIR-V, mixed file licenses|
|[KhronosGroup/SPIRV-Tools](https://github.com/KhronosGroup/SPIRV-Tools)|Apache-2.0|2026-12-29|Tool, C++ spirv-val and optimization for specified target environment|
|[bylaws/libadrenotools](https://github.com/bylaws/libadrenotools)|BSD-2-Clause|2024-09-10|Integrated, NDK ARM64 loader for Android 9+|
|[darksylinc/AdrenoToolsTest](https://github.com/darksylinc/AdrenoToolsTest)|unverified|2024-04-05|Ref, loader example only, no reuse without license|
|[MrPurple666/purple-turnip](https://github.com/MrPurple666/purple-turnip)|unverified|2026-12-11|Ref, Android binary distribution, no redistribution|
|[K11MCH1/AdrenoToolsDrivers](https://github.com/K11MCH1/AdrenoToolsDrivers)|unverified|2026-11-08|Ref, Android release channel only|
|[morluto/rea](https://github.com/morluto/rea)|MIT|2026-12-29|Tool, optional CLI/MCP analysis|
|[OpenListTeam/OpenList](https://github.com/OpenListTeam/OpenList)|AGPL-3.0|2026-12-29|Ref, Go authenticated storage drivers|
|[spf13/pflag](https://github.com/spf13/pflag)|BSD-3-Clause|2026-12-29|Integrated, Go CLI flags|
