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
        caps_.raytracingTier = D3D12_RAYTRACING_TIER_NOT_SUPPORTED;
        LOG_WARN("ARC FIX: DXR disabled for Intel adapter (diagnostic raster mode)");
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
