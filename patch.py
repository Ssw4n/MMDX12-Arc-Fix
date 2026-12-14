"""Experimental MMDX12 v3.5.0 Intel Arc startup workaround."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def replace(path, old, new):
    p = root / path
    raw = p.read_bytes()
    s = raw.decode('utf-8')
    newline = '\r\n' if '\r\n' in s else '\n'
    s = s.replace('\r\n', '\n')
    if s.count(old) != 1:
        raise SystemExit(f'Unexpected source: {path}; expected exactly one matching block')
    p.write_bytes(s.replace(old, new, 1).replace('\n', newline).encode('utf-8'))
    print('Patched', path)

replace('src/render/Dx12Context.cpp',
        '    LOG_INFO("adapter: %s (%.0f MB VRAM)", caps_.adapterName.c_str(),',
        '''    // Experimental workaround: avoid creating optional DXR pipelines on Intel GPUs.
    if (caps_.vendorId == 0x8086) {
        char enableDxr[8] = {};
        const DWORD length = GetEnvironmentVariableA("MMDX12_ARC_DXR", enableDxr, sizeof(enableDxr));
        if (length == 1 && enableDxr[0] == '0') {
            caps_.raytracingTier = D3D12_RAYTRACING_TIER_NOT_SUPPORTED;
            LOG_WARN("ARC FIX V7: DXR disabled by safe-mode override");
        } else {
            LOG_WARN("ARC FIX V7: DXR enabled; serial pipeline initialization");
        }
    }
    LOG_INFO("adapter: %s (%.0f MB VRAM)", caps_.adapterName.c_str(),''')
replace('src/render/Renderer.cpp',
        '                if (!passes_[p]->CreatePipelines(ctx, shaderDir, msaa)) {',
        '''                LOG_INFO("ARC FIX: begin pipeline %s", passes_[p]->Name());
                if (!passes_[p]->CreatePipelines(ctx, shaderDir, msaa)) {''')
replace('src/render/Renderer.cpp',
        '                passMs[p] = MsSince(t0);',
        '''                passMs[p] = MsSince(t0);
                LOG_INFO("ARC FIX: end pipeline %s", passes_[p]->Name());''')
replace('src/render/Renderer.cpp',
        '(unsigned)std::min<size_t>(std::max(std::thread::hardware_concurrency(), 1u), passes_.size());',
        'ctx.Caps().vendorId == 0x8086 ? 1u :\n            (unsigned)std::min<size_t>(std::max(std::thread::hardware_concurrency(), 1u), passes_.size());')
replace('src/render/ShaderCompiler.cpp',
        '    const std::filesystem::path path = CachePath(file, entry, target, defines, dxc);',
        '''    LOG_INFO("ARC FIX: shader request %s:%s %s", PathToUtf8(file.filename()).c_str(), entry, target);
    const std::filesystem::path path = CachePath(file, entry, target, defines, dxc);''')

replace('src/render/ShaderCompiler.cpp',
        '    if (ms > 1000.0) LOG_INFO("shader compile %s:%s %s %.0f ms", PathToUtf8(file.filename()).c_str(), entry, target, ms);',
        '''    LOG_INFO("ARC FIX: shader compile finished %s:%s %s %.0f ms success=%d",
             PathToUtf8(file.filename()).c_str(), entry, target, ms, blob ? 1 : 0);''')
replace('src/render/ShaderCompiler.cpp',
        '        g_compiledShaderCount.fetch_add(1, std::memory_order_relaxed);',
        '''        LOG_INFO("ARC FIX: shader cache hit %s:%s %s", PathToUtf8(file.filename()).c_str(), entry, target);
        g_compiledShaderCount.fetch_add(1, std::memory_order_relaxed);''')

replace('src/render/Passes.cpp',
        '#include <algorithm>',
        '#include <algorithm>\n#include <windows.h>')
replace('src/render/Passes.cpp',
        'namespace fs = std::filesystem;',
        '''namespace fs = std::filesystem;

bool ArcSkipSceneRtShadows(Dx12Context& ctx) {
    if (ctx.Caps().vendorId != 0x8086) return false;
    char value[8] = {};
    return GetEnvironmentVariableA("MMDX12_ARC_FULL_SHADOWS", value, sizeof(value)) != 1 || value[0] != '1';
}''')
replace('src/render/Passes.cpp',
        '    if (RtPipelinesSupported(ctx)) {\n        const ShaderDefines rtDefines = {{"RT_SHADOWS", "1"}};',
        '''    if (RtPipelinesSupported(ctx) && ArcSkipSceneRtShadows(ctx)) {
        LOG_WARN("ARC FIX V7: skipping Scene RT shadow graphics PSOs; compute DXR remains enabled");
    }
    if (RtPipelinesSupported(ctx) && !ArcSkipSceneRtShadows(ctx)) {
        const ShaderDefines rtDefines = {{"RT_SHADOWS", "1"}};''')
replace('src/render/Passes.cpp',
        '            bool okRt = CheckHr(device->CreateGraphicsPipelineState(&psoRt, IID_PPV_ARGS(&psoCullBackRt_)),',
        '''            LOG_INFO("ARC FIX: creating Scene PSO back rt");
            bool okRt = CheckHr(device->CreateGraphicsPipelineState(&psoRt, IID_PPV_ARGS(&psoCullBackRt_)),''')
replace('src/render/Passes.cpp',
        '            okRt = okRt && CheckHr(device->CreateGraphicsPipelineState(&psoRt, IID_PPV_ARGS(&psoNoCullRt_)),',
        '''            LOG_INFO("ARC FIX: creating Scene PSO no cull rt");
            okRt = okRt && CheckHr(device->CreateGraphicsPipelineState(&psoRt, IID_PPV_ARGS(&psoNoCullRt_)),''')
replace('src/render/Passes.cpp',
        '            okRt = okRt && CheckHr(device->CreateGraphicsPipelineState(&floorRt, IID_PPV_ARGS(&psoFloorRt_)),',
        '''            LOG_INFO("ARC FIX: creating Scene PSO floor rt");
            okRt = okRt && CheckHr(device->CreateGraphicsPipelineState(&floorRt, IID_PPV_ARGS(&psoFloorRt_)),''')
replace('src/render/Passes.cpp',
        '            okRt = okRt && makeBlendVariant(litRt, false, psoNdBackRt_,',
        '''            LOG_INFO("ARC FIX: creating Scene PSO no-depth-write rt");
            okRt = okRt && makeBlendVariant(litRt, false, psoNdBackRt_,''')
replace('src/render/Passes.cpp',
        '            okRt = okRt && makeBlendVariant(litRt, true, psoAddBackRt_,',
        '''            LOG_INFO("ARC FIX: creating Scene PSO additive rt");
            okRt = okRt && makeBlendVariant(litRt, true, psoAddBackRt_,''')
replace('src/render/Passes.cpp',
        '!pc.view.models.empty() && (pc.path == RenderPath::Raster || (pc.settings.volumetric && !pc.offscreen));',
        '''!pc.view.models.empty() && (pc.path == RenderPath::Raster ||
                          (pc.path == RenderPath::RayTraced && ArcSkipSceneRtShadows(pc.ctx)) ||
                          (pc.settings.volumetric && !pc.offscreen));''')

# UI font paths: use native paths for existence checks, UTF-8 for ImGui file API.
replace('src/app/UiKit.cpp',
        "#include \"core/I18n.h\"",
        "#include \"core/I18n.h\"\n#include \"core/TextUtil.h\"\n#include \"core/Log.h\"")
replace('src/app/UiKit.cpp',
        "const std::string icons = (fontDir / L\"Phosphor.ttf\").string();",
        "const auto icons = fontDir / L\"Phosphor.ttf\";")
replace('src/app/UiKit.cpp',
        "const std::string iconsFill = (fontDir / L\"Phosphor-Fill.ttf\").string();",
        "const auto iconsFill = fontDir / L\"Phosphor-Fill.ttf\";")
replace('src/app/UiKit.cpp',
        "const std::string path = (fontDir / files[i]).string();",
        "const auto path = fontDir / files[i];")
replace('src/app/UiKit.cpp',
        "io.Fonts->AddFontFromFileTTF(path.c_str(), size::Body, &base)",
        "io.Fonts->AddFontFromFileTTF(PathToUtf8(path).c_str(), size::Body, &base)")
replace('src/app/UiKit.cpp',
        "const std::string& iconFile = i == 2 ? iconsFill : icons;",
        "const auto& iconFile = i == 2 ? iconsFill : icons;")
replace('src/app/UiKit.cpp',
        "            io.Fonts->AddFontFromFileTTF(iconFile.c_str(), size::Body, &ic);\n        }",
        "            if (!io.Fonts->AddFontFromFileTTF(PathToUtf8(iconFile).c_str(), size::Body, &ic)) {\n                LOG_WARN(\"ARC FIX: cannot load icon font %s\", PathToUtf8(iconFile).c_str());\n                ok = false;\n            }\n        } else {\n            LOG_WARN(\"ARC FIX: missing icon font %s\", PathToUtf8(iconFile).c_str());\n            ok = false;\n        }")
replace('src/app/UiKit.cpp',
        "const std::string noto = (fontDir / (std::string(sc ? \"NotoSansCJKsc-\" : \"NotoSansCJKjp-\") +\n                                                 (i == 0 ? \"Regular.otf\" : \"Bold.otf\"))).string();",
        "const auto noto = fontDir / (std::string(sc ? \"NotoSansCJKsc-\" : \"NotoSansCJKjp-\") +\n                                                 (i == 0 ? \"Regular.otf\" : \"Bold.otf\"));")
replace('src/app/UiKit.cpp',
        "io.Fonts->AddFontFromFileTTF(noto.c_str(), size::Body, &merge);",
        "io.Fonts->AddFontFromFileTTF(PathToUtf8(noto).c_str(), size::Body, &merge);")

# V5: test lower DXC optimization on RT shadow pixel shaders; separate cache keys.
replace('src/render/ShaderCompiler.cpp',
        "namespace mmdx {\n\nstatic ComPtr<ID3DBlob> CompileShaderDxcUncached",
        "namespace mmdx {\n\n// Experimental DXC optimizer workaround for the original RT shadow graphics shaders.\n// Only enabled by the explicit full-shadow test; other shaders keep the upstream settings.\nstatic int ArcRtShadowOpt(const char* target, const ShaderDefines& defines) {\n    char full[8] = {};\n    if (GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", full, sizeof(full)) != 1 || full[0] != '1')\n        return 3;\n    if (std::string_view(target) != \"ps_6_5\" ||\n        !std::any_of(defines.begin(), defines.end(), [](const auto& d) { return d.first == \"RT_SHADOWS\" && d.second == \"1\"; }))\n        return 3;\n    char opt[8] = {};\n    if (GetEnvironmentVariableA(\"MMDX12_ARC_DXC_OPT\", opt, sizeof(opt)) == 1 && opt[0] >= '0' && opt[0] <= '3')\n        return opt[0] - '0';\n    return 1;\n}\n\nstatic ComPtr<ID3DBlob> CompileShaderDxcUncached")
replace('src/render/ShaderCompiler.cpp',
        "#include <mutex>",
        "#include <mutex>\n#include <string_view>")
replace('src/render/ShaderCompiler.cpp',
        "    keep.push_back(L\"-O3\");",
        "    const int arcOpt = ArcRtShadowOpt(target, defines);\n    if (arcOpt != 3) LOG_INFO(\"ARC FIX V7: DXC optimization O%d for %s:%s\", arcOpt, PathToUtf8(file.filename()).c_str(), entry);\n    keep.push_back(arcOpt == 0 ? L\"-Od\" : arcOpt == 1 ? L\"-O1\" : arcOpt == 2 ? L\"-O2\" : L\"-O3\");")
replace('src/render/ShaderCompiler.cpp',
        "    h = Fnv(h, key.data(), key.size());",
        "    h = Fnv(h, key.data(), key.size());\n    if (dxc) {\n        const int arcOpt = ArcRtShadowOpt(target, defines);\n        if (arcOpt != 3) {\n            const std::string optKey = \"|arc-dxc-opt=\" + std::to_string(arcOpt);\n            h = Fnv(h, optKey.data(), optKey.size());\n        }\n    }")

# V6: isolate heavy scene pixel shader ray queries with compile-time switches.
replace("shaders/mmd.hlsl",
        "#ifdef RT_SHADOWS\n// The RT glass branch",
        "#ifdef RT_SHADOWS\n#ifndef ARC_RT_SKY_GLASS\n// The RT glass branch")
replace("shaders/mmd.hlsl",
        "    return ReflectHitRadiance(hit, R);\n}\n#endif\n\nstruct VSIn",
        "    return ReflectHitRadiance(hit, R);\n}\n#else\n// ARC compatibility: avoid the complex per-pixel hit-radiance ray for glass.\nfloat3 GlassReflection(float3 wp, float3 n, float3 ng, float3 V) {\n    float3 R = reflect(-V, n);\n    if (dot(R, ng) <= 0.0) R = reflect(-V, ng);\n    return SkyColor(R);\n}\n#endif\n#endif\n\nstruct VSIn")
replace("shaders/mmd.hlsl",
        "#ifdef RT_SHADOWS\n// Two cone-jittered rays toward the sun",
        "#ifdef RT_SHADOWS\nfloat3 ArcSceneShadowVisibility(float3 origin, float3 dir, float tMax, uint mask) {\n#ifdef ARC_RT_SIMPLE_SHADOW\n    float vis = TraceShadowRayMasked(origin, dir, tMax, mask);\n    return float3(vis, vis, vis);\n#else\n    return TraceShadowRayTinted(origin, dir, tMax, mask);\n#endif\n}\n// Two cone-jittered rays toward the sun")
replace("shaders/mmd.hlsl",
        "TraceShadowRayTinted(origin, SampleCone",
        "ArcSceneShadowVisibility(origin, SampleCone")
replace("shaders/mmd.hlsl",
        "TraceShadowRayTinted(origin, rayDir, max(rayDist",
        "ArcSceneShadowVisibility(origin, rayDir, max(rayDist")
replace("shaders/mmd.hlsl",
        "TraceShadowRayTinted(origin, rayDir, max(dist",
        "ArcSceneShadowVisibility(origin, rayDir, max(dist")
replace("src/render/ShaderCompiler.cpp",
        "    return Cached(true, file, entry, target, defines, errors);",
        "    if (file.filename() == L\"mmd.hlsl\" && std::string_view(target) == \"ps_6_5\" &&\n        std::any_of(defines.begin(), defines.end(), [](const auto& d) { return d.first == \"RT_SHADOWS\" && d.second == \"1\"; })) {\n        char full[8] = {};\n        if (GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", full, sizeof(full)) == 1 && full[0] == '1') {\n            char mode[8] = {};\n            const DWORD len = GetEnvironmentVariableA(\"MMDX12_ARC_RT_MODE\", mode, sizeof(mode));\n            const char m = len == 1 && mode[0] >= '1' && mode[0] <= '4' ? mode[0] : '1';\n            ShaderDefines adjusted = defines;\n            if (m == '1' || m == '3') adjusted.push_back({\"ARC_RT_SIMPLE_SHADOW\", \"1\"});\n            if (m == '1' || m == '2') adjusted.push_back({\"ARC_RT_SKY_GLASS\", \"1\"});\n            LOG_INFO(\"ARC FIX V7: scene RT mode %c for %s\", m, entry);\n            return Cached(true, file, entry, target, adjusted, errors);\n        }\n    }\n    return Cached(true, file, entry, target, defines, errors);")

# V7: native Intel-only default, no environment variables required.
(root / 'src/render/ArcCompat.h').write_text("#pragma once\n#include <windows.h>\n#include <atomic>\n\nnamespace mmdx::arc_compat {\n// Set by device initialization before any render-pipeline workers start.\n// The default compatibility mode is specific to Intel, not other vendors.\ninline std::atomic<bool> intelAdapter{false};\n\ninline bool SceneRtEnabled() {\n    if (!intelAdapter.load(std::memory_order_relaxed)) return false;\n    char value[8] = {};\n    // Native default: use the V6 scene RT path; explicit 0 restores V5 hybrid.\n    return GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", value, sizeof(value)) != 1 || value[0] != '0';\n}\n} // namespace mmdx::arc_compat\n", encoding='utf-8')
replace("src/render/Dx12Context.cpp",
        "#include \"render/Dx12Context.h\"",
        "#include \"render/Dx12Context.h\"\n#include \"render/ArcCompat.h\"")
replace("src/render/Dx12Context.cpp",
        "    // Experimental workaround: avoid creating optional DXR pipelines on Intel GPUs.\n    if (caps_.vendorId == 0x8086) {",
        "    // Configure the Intel-only native compatibility path before pipeline startup.\n    arc_compat::intelAdapter.store(caps_.vendorId == 0x8086, std::memory_order_relaxed);\n    if (caps_.vendorId == 0x8086) {")
replace("src/render/Dx12Context.cpp",
        "            LOG_WARN(\"ARC FIX V7: DXR enabled; serial pipeline initialization\");",
        "            LOG_INFO(\"ARC FIX V7: DXR enabled; %s; serial pipeline initialization\",\n                arc_compat::SceneRtEnabled() ? \"native scene RT compatibility\" : \"hybrid fallback\");")
replace("src/render/Passes.cpp",
        "#include \"render/PassCommon.h\"",
        "#include \"render/PassCommon.h\"\n#include \"render/ArcCompat.h\"")
replace("src/render/Passes.cpp",
        "    char value[8] = {};\n    return GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", value, sizeof(value)) != 1 || value[0] != '1';",
        "    return !arc_compat::SceneRtEnabled();")
replace("src/render/ShaderCompiler.cpp",
        "#include \"render/RenderPass.h\"",
        "#include \"render/RenderPass.h\"\n#include \"render/ArcCompat.h\"")
replace("src/render/ShaderCompiler.cpp",
        "    char full[8] = {};\n    if (GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", full, sizeof(full)) != 1 || full[0] != '1')\n        return 3;",
        "    if (!arc_compat::SceneRtEnabled()) return 3;")
replace("src/render/ShaderCompiler.cpp",
        "        char full[8] = {};\n        if (GetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\", full, sizeof(full)) == 1 && full[0] == '1') {",
        "        if (arc_compat::SceneRtEnabled()) {")
