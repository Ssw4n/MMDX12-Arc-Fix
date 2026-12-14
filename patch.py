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
        if (length == 1 && enableDxr[0] == '1') {
            LOG_WARN("ARC FIX V3: experimental DXR enabled; serial pipeline initialization");
        } else {
            caps_.raytracingTier = D3D12_RAYTRACING_TIER_NOT_SUPPORTED;
            LOG_WARN("ARC FIX V3: DXR disabled (set MMDX12_ARC_DXR=1 to test)");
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
        LOG_WARN("ARC FIX V3: skipping Scene RT shadow graphics PSOs; compute DXR remains enabled");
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
