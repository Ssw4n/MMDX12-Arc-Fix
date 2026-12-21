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

# V8 native VR180 export (separate from V7 Intel compatibility).
(root / 'src/app/Vr180.h').write_text("#pragma once\n// Experimental VR180 and VR360 cube-face reprojection.\n// 180: parallel cameras, equirectangular SBS. 360: mono or approximate face-local stereo, half-TB.\n#include \"asset/ImageLoader.h\"\n#include \"render/RenderTypes.h\"\n#include <algorithm>\n#include <array>\n#include <cmath>\n#include <cstdint>\n#include <vector>\n\nnamespace mmdx::vr180 {\ninline constexpr int kFaces = 6, kViews = 12;\ninline constexpr float kPi = 3.14159265358979323846f;\ninline constexpr uint32_t kEyeSizes[] = {720,1080,1440,1920,2880,3840};\ninline uint32_t EyeSize(int preset) { return kEyeSizes[std::clamp(preset,0,5)]; }\ninline uint32_t FaceSize(int preset) { return ((EyeSize(preset)*2/3)+1u)&~1u; }\ninline int FaceCount(int layout) { return layout==0?5:6; }\ninline int EyeCount(int layout) { return layout==1?1:2; }\ninline int ViewCount(int layout) { return FaceCount(layout)*EyeCount(layout); }\nstruct Basis { DirectX::XMFLOAT3 right, up, forward; };\ninline constexpr Basis kBasis[kFaces]={\n    {{1,0,0},{0,1,0},{0,0,1}},\n    {{0,0,-1},{0,1,0},{1,0,0}},\n    {{0,0,1},{0,1,0},{-1,0,0}},\n    {{1,0,0},{0,0,-1},{0,1,0}},\n    {{1,0,0},{0,0,1},{0,-1,0}},\n    {{-1,0,0},{0,1,0},{0,0,-1}}\n};\ninline CameraParams Camera(const CameraParams& base,int index,float ipdMm,float unitsPerMeter,int layout) {\n    using namespace DirectX;\n    const int count=FaceCount(layout), face=index%count;\n    const auto& b=kBasis[face];\n    const XMMATRIX inv=XMMatrixInverse(nullptr,XMLoadFloat4x4(&base.view));\n    const auto toWorld=[&](const XMFLOAT3& v){return XMVector3Normalize(XMVector3TransformNormal(XMLoadFloat3(&v),inv));};\n    const XMFLOAT3 localRight{1,0,0};\n    // VR360 stereo is an approximation: tangential baseline per horizontal face,\n    // mono at poles. This avoids reversed rear depth, but stereo can jump at face boundaries.\n    const auto& right=layout==2?b.right:localRight;\n    const float offset=layout==1 || (layout==2 && (face==3 || face==4)) ? 0.0f :\n        (index<count?-0.5f:0.5f)*ipdMm*0.001f*unitsPerMeter;\n    const XMVECTOR pos=XMVectorMultiplyAdd(toWorld(right),XMVectorReplicate(offset),XMLoadFloat3(&base.eye));\n    CameraParams result=base;\n    XMStoreFloat3(&result.eye,pos);\n    XMStoreFloat4x4(&result.view,XMMatrixLookToLH(pos,toWorld(b.forward),toWorld(b.up)));\n    result.fovYRadians=kPi*0.5f;\n    return result;\n}\ninline float Dot(float x,float y,float z,const DirectX::XMFLOAT3& v){return x*v.x+y*v.y+z*v.z;}\ninline bool Stitch(const std::array<ImageRGBA8,kViews>& faces,uint32_t n,int layout,ImageRGBA8& out) {\n    const int count=FaceCount(layout), eyes=EyeCount(layout);\n    for(int i=0;i<ViewCount(layout);++i){\n        const auto& f=faces[i];\n        if(f.Empty()||!f.Width()||f.Width()!=f.Height()||f.mips[0].pixels.size()!=size_t(f.Width())*f.Height()*4)return false;\n    }\n    out=ImageRGBA8{};out.mips.resize(1);auto& dst=out.mips[0];\n    dst.width=n*2;dst.height=n;dst.pixels.resize(size_t(dst.width)*n*4);\n    // 180 SBS: n x n each eye. 360 mono: 2n x n. 360 stereo: 2n x n/2 each eye (half-TB).\n    const uint32_t w=layout==0?n:n*2,h=layout==2?n/2:n;\n    const float angle=layout==0?kPi:2*kPi;\n    std::vector<float> sl(w),cl(w),sp(h),cp(h);\n    for(uint32_t x=0;x<w;++x){const float lon=((float(x)+0.5f)/float(w)-0.5f)*angle;sl[x]=std::sin(lon);cl[x]=std::cos(lon);}\n    for(uint32_t y=0;y<h;++y){const float lat=(0.5f-(float(y)+0.5f)/float(h))*kPi;sp[y]=std::sin(lat);cp[y]=std::cos(lat);}\n    for(uint32_t y=0;y<h;++y)for(uint32_t x=0;x<w;++x){\n        const float dx=sl[x]*cp[y],dy=sp[y],dz=cl[x]*cp[y];\n        const float ax=std::abs(dx),ay=std::abs(dy),az=std::abs(dz);\n        const int face=az>=ax&&az>=ay?(dz>=0||layout==0?0:5):ax>=ay?(dx>=0?1:2):(dy>=0?3:4);\n        const auto& b=kBasis[face];const float denom=Dot(dx,dy,dz,b.forward);\n        const float u=0.5f*(1+Dot(dx,dy,dz,b.right)/denom),v=0.5f*(1-Dot(dx,dy,dz,b.up)/denom);\n        for(int eye=0;eye<eyes;++eye){\n            const auto& src=faces[eye*count+face].mips[0];\n            const float sx=std::clamp(u*src.width-0.5f,0.0f,float(src.width-1)),sy=std::clamp(v*src.height-0.5f,0.0f,float(src.height-1));\n            const uint32_t x0=uint32_t(sx),y0=uint32_t(sy),x1=std::min(x0+1,src.width-1),y1=std::min(y0+1,src.height-1);\n            const float fx=sx-x0,fy=sy-y0;\n            const size_t a=(size_t(y0)*src.width+x0)*4,b0=(size_t(y0)*src.width+x1)*4,c=(size_t(y1)*src.width+x0)*4,d=(size_t(y1)*src.width+x1)*4;\n            const size_t ox=x+(layout==0?size_t(eye)*w:0),oy=y+(layout==2?size_t(eye)*h:0);\n            const size_t o=(oy*dst.width+ox)*4;\n            for(int k=0;k<3;++k){const float top=src.pixels[a+k]*(1-fx)+src.pixels[b0+k]*fx,bot=src.pixels[c+k]*(1-fx)+src.pixels[d+k]*fx;dst.pixels[o+k]=uint8_t(top*(1-fy)+bot*fy+0.5f);}\n            dst.pixels[o+3]=255;\n        }\n    }\n    return true;\n}\n} // namespace mmdx::vr180\n", encoding='utf-8')
replace("src/app/VideoConfig.h",
        "    bool alpha = false;",
        "    bool alpha = false;\n    bool vr180 = false;       // fixed-baseline stereo hemisphere, equirectangular SBS\n    int vrLayout = 0; // 0=180 SBS, 1=360 mono, 2=360 half-TB\n    int vrResolution = -1; // -1 preserves the V8 resolution preset\n    bool hevc = false;\n    int VrResolution() const { return vrResolution < 0 ? resolution : vrResolution; }\n    float vrIpdMm = 64.0f;\n    float vrUnitsPerMeter = 12.5f;")
replace("src/app/VideoConfig.h",
        "        dofAperture = std::clamp(dofAperture, 0.2f, 3.0f);",
        "        dofAperture = std::clamp(dofAperture, 0.2f, 3.0f);\n        vrIpdMm = std::clamp(vrIpdMm, 0.0f, 90.0f);\n        vrUnitsPerMeter = std::clamp(vrUnitsPerMeter, 1.0f, 50.0f);\n        vrLayout = std::clamp(vrLayout, 0, 2);\n        vrResolution = std::clamp(vrResolution, -1, 5);\n        if (vr180) { alpha = false; if (Gi()) renderer = (int)VideoRenderer::Raster; if (VrResolution() >= 4) hevc = true; }")
replace("src/app/Settings.cpp",
        "        else if (key == \"videoAlpha\" && ParseBool(value, b)) video.alpha = b;",
        "        else if (key == \"videoAlpha\" && ParseBool(value, b)) video.alpha = b;")
replace("src/app/Settings.cpp",
        "    std::fprintf(f, \"videoAlpha=%d\\n\", video.alpha ? 1 : 0);",
        "    std::fprintf(f, \"videoAlpha=%d\\n\", video.alpha ? 1 : 0);\n    std::fprintf(f, \"videoVr180=%d\\nvideoVrIpdMm=%.3f\\nvideoVrUnitsPerMeter=%.3f\\n\", video.vr180 ? 1 : 0, video.vrIpdMm, video.vrUnitsPerMeter);\n    std::fprintf(f, \"videoVrLayout=%d\\nvideoVrResolution=%d\\nvideoHevc=%d\\n\", video.vrLayout, video.vrResolution, video.hevc ? 1 : 0);")
replace("src/app/App.h",
        "#include \"app/VideoEncoder.h\"",
        "#include \"app/VideoEncoder.h\"\n#include \"app/Vr180.h\"")
replace("src/app/App.h",
        "    void EncodeOfflineImage(ImageRGBA8&& img, double renderSeconds);",
        "    void EncodeOfflineImage(ImageRGBA8&& img, double renderSeconds);\n    void RecordVr180Frame(ID3D12GraphicsCommandList* cmd);\n    void AfterVr180Frame();")
replace("src/app/App.h",
        "        VideoRenderConfig video;       // format of a video job (fixed when it starts)",
        "        VideoRenderConfig video;       // format of a video job (fixed when it starts)\n        int vrFace = 0;\n        std::array<ImageRGBA8, vr180::kViews> vrFaces;\n        CameraParams vrCenter;")
replace("src/app/UiOffline.cpp",
        "    const VideoRenderConfig cfg = ActiveVideoConfig();\n    const bool cli = !options_.offlineVideo.empty() || (probe && options_.offlineProbe);",
        "    VideoRenderConfig cfg = ActiveVideoConfig();\n    if (probe) cfg.vr180 = false;\n    const bool cli = !options_.offlineVideo.empty() || (probe && options_.offlineProbe);")
replace("src/app/UiOffline.cpp",
        "    offline_.startSeconds = startSeconds;\n    offline_.frameCount =",
        "    if (cfg.vr180 && !probe && !cli && mcpOfflineOutput_.empty()) {\n        offline_.output = offline_.output.parent_path() / Utf8ToPath(PathToUtf8(offline_.output.stem()) + (cfg.vrLayout == 0 ? \"_VR180_SBS.mp4\" : cfg.vrLayout == 1 ? \"_VR360_MONO.mp4\" : \"_VR360_TB.mp4\"));\n    }\n    offline_.startSeconds = startSeconds;\n    offline_.frameCount =")
replace("src/app/UiOffline.cpp",
        "    d.width = jd.width;\n    d.height = jd.height;",
        "    d.width = cfg.vr180 ? vr180::EyeSize(cfg.VrResolution())*2u : jd.width;\n    d.height = cfg.vr180 ? vr180::EyeSize(cfg.VrResolution()) : jd.height;\n    d.hevc = cfg.hevc;")
replace("src/app/UiOffline.cpp",
        "        rs.fixedWidth = jd.width;\n        rs.fixedHeight = jd.height;\n        rs.headless = background;",
        "        rs.fixedWidth = cfg.vr180 ? vr180::FaceSize(cfg.VrResolution()) : jd.width;\n        rs.fixedHeight = cfg.vr180 ? vr180::FaceSize(cfg.VrResolution()) : jd.height;\n        if (cfg.vr180) {\n            // Avoid face-local post-processing seams and inter-eye temporal history.\n            rs.vignette = 0; rs.dof = false; rs.bloom = false; rs.volumetric = false;\n            if (cfg.Renderer() == VideoRenderer::Raster) { rs.ssao = false; rs.ssr = false; }\n            rs.frameGen = 0; rs.exportAlpha = false; rs.transparentBackground = false;\n            rs.packEffects.clear(); rs.mmeEffects.clear();\n            rs.viewportX = rs.viewportY = rs.viewportW = rs.viewportH = 0;\n        }\n        rs.headless = background;")
replace("src/app/UiOffline.cpp",
        "void App::RecordOfflineFrame(ID3D12GraphicsCommandList* cmd) {\n    if (offline_.realtime) {",
        "void App::RecordOfflineFrame(ID3D12GraphicsCommandList* cmd) {\n    if (offline_.video.vr180 && offline_.mode == OfflineMode::Video) { RecordVr180Frame(cmd); return; }\n    if (offline_.realtime) {")
replace("src/app/UiOffline.cpp",
        "    if (offline_.beginPending) return;\n    ImageRGBA8 img;\n    const bool alpha = offline_.alpha;",
        "    if (offline_.beginPending) return;\n    if (offline_.video.vr180 && offline_.mode == OfflineMode::Video) { AfterVr180Frame(); return; }\n    ImageRGBA8 img;\n    const bool alpha = offline_.alpha;")
replace("src/app/UiOffline.cpp",
        "    const bool want = videoDialogOpen_ && screen_ == Screen::Select && selCharacter_ >= 0 && selSong_ >= 0;",
        "    const bool want = !settings_.video.vr180 && videoDialogOpen_ && screen_ == Screen::Select && selCharacter_ >= 0 && selSong_ >= 0;")
replace("src/app/UiOffline.cpp",
        "    VideoProbeStatus st;\n    if (!videoDialogOpen_",
        "    VideoProbeStatus st;\n    if (settings_.video.vr180) return st;\n    if (!videoDialogOpen_")
replace("src/app/UiOffline.cpp",
        "    const VideoProbe* probe = studio ? nullptr : settings_.FindVideoProbe(CurrentVideoProbeKey());",
        "    const VideoProbe* probe = (studio || cfg.vr180) ? nullptr : settings_.FindVideoProbe(CurrentVideoProbeKey());")
replace("src/app/UiOffline.cpp",
        "    e.totalSeconds = e.frames * e.secondsPerFrame;",
        "    if (cfg.vr180) {\n        const auto& r = kVideoResolutions[cfg.resolution];\n        const double face = vr180::FaceSize(cfg.VrResolution());\n        e.secondsPerFrame = EstimatedSecondsPerFrame(cfg) * (vr180::ViewCount(cfg.vrLayout) * face * face / (double(r.width)*r.height));\n        if (cfg.Renderer() == VideoRenderer::PathTraced) {\n            const auto& q = kVideoRealtimeQualities[cfg.quality];\n            e.secondsPerFrame *= double(q.ptPasses) / std::max(1u,q.ptSteadyPasses);\n        }\n    }\n    e.totalSeconds = e.frames * e.secondsPerFrame;")
replace("src/app/UiVideoDialog.cpp",
        "        // 4. 해상도, 프레임 레이트, 비트 전송률 (the format: changed least, so it comes last)\n        bool formatChanged = false;",
        "        // 4. 해상도, 프레임 레이트, 비트 전송률 (the format: changed least, so it comes last)\n        bool formatChanged = false;\n        SectionLabel(\"Video format\");\n        const char* projectionLabels[] = {\"2D\", \"180 3D\", \"360 Mono\", \"360 3D\"};\n        int projection = cfg.vr180 ? cfg.vrLayout + 1 : 0;\n        if (Segmented(\"##vrprojection\", projectionLabels, 4, &projection, colW / Dpi(), 36.0f)) {\n            cfg.vr180 = projection != 0;\n            if (cfg.vr180) cfg.vrLayout = projection - 1;\n            cfg.Clamp();\n            formatChanged = true;\n        }\n        if (cfg.vr180) {\n            if (cfg.vrLayout != 1) {\n                SliderRow(\"##vripd\", \"Eye separation (IPD)\", &cfg.vrIpdMm, 0.0f, 90.0f, \"%.0f mm\");\n                SliderRow(\"##vrscale\", \"Scene units per meter\", &cfg.vrUnitsPerMeter, 1.0f, 50.0f, \"%.1f\");\n            }\n            ImGui::TextWrapped(\"%s\", cfg.vrLayout == 0 ? \"VR180: SBS, select 180 / SBS in the player.\" :\n                cfg.vrLayout == 1 ? \"VR360: mono equirectangular, select 360 / mono.\" :\n                \"Experimental VR360 half top-bottom stereo, left eye on top. Stereo seams and mono poles; prefer VR180 or mono for comfort.\");\n            ImGui::TextWrapped(\"Raster / RT / PT. GI and alpha unavailable. No automatic VR metadata.\");\n            Gap(6.0f);\n        }\n        SectionLabel(\"Video codec\");\n        const char* codecLabels[] = {\"H.264 / AVC\", \"H.265 / HEVC\"};\n        int codec=cfg.hevc?1:0;\n        const bool forceHevc=cfg.vr180 && cfg.VrResolution()>=4;\n        ImGui::BeginDisabled(forceHevc);\n        if (Segmented(\"##vcodec\",codecLabels,2,&codec,colW/Dpi(),36.0f)) { cfg.hevc=codec==1; formatChanged=true; }\n        ImGui::EndDisabled();\n        if (forceHevc) ImGui::TextWrapped(\"6K/8K require HEVC; encoder availability depends on the system.\");")
replace("src/app/UiVideoDialog.cpp",
        "        if (studio) {\n            Gap(10.0f);\n            SectionLabel(Tr(\"화면 비율\"));",
        "        if (studio && !cfg.vr180) {\n            Gap(10.0f);\n            SectionLabel(Tr(\"화면 비율\"));")
replace("src/app/UiVideoDialog.cpp",
        "        for (int i = 0; i < kVideoResolutionCount; ++i) resLabels[i] = kVideoResolutions[i].label;",
        "        for (int i = 0; i < kVideoResolutionCount; ++i) resLabels[i] = kVideoResolutions[i].label;")
replace("src/app/UiVideoDialog.cpp",
        "    std::snprintf(l2, sizeof(l2), Tr(",
        "    if (cfg.vr180) { realH = vr180::EyeSize(cfg.VrResolution()); realW = realH * 2; }\n    std::snprintf(l2, sizeof(l2), Tr(")
replace("src/app/UiOffline.cpp",
        "void App::RecordOfflineFrame(ID3D12GraphicsCommandList* cmd) {",
        "// VR180 export: render each face on a separate submitted GPU frame, keeping the pose fixed.\nvoid App::RecordVr180Frame(ID3D12GraphicsCommandList* cmd) {\n    if (offline_.beginPending) {\n        playTime_ = offline_.startSeconds + double(offline_.renderedFrame) / offline_.video.fps;\n        offline_.frameMmd = float(playTime_ * (offline_.studio ? kMmdFps : scene_->motionFps));\n        OfflinePose(offline_.frameMmd);\n        SaveOfflinePose();\n        offline_.vrFace = 0;\n        offline_.iter = 0;\n        offline_.beginPending = false;\n        offline_.imageStartWall = timeSeconds_;\n        offline_.imageStartClock = std::chrono::steady_clock::now();\n        FrameView center;\n        OfflineView(offline_.frameMmd, center);\n        offline_.vrCenter = center.camera;\n    } else {\n        UploadOfflinePrevPose(ctx_.FrameNumber());\n    }\n    FrameView view;\n    OfflineView(offline_.frameMmd, view);\n    if (view.models.empty() && !view.studioFloor) {\n        LOG_ERROR(\"VR180: no visible scene\");\n        offline_.cancelRequested = true;\n        return;\n    }\n    const auto& cfg = offline_.video;\n    const bool pt = cfg.Renderer() == VideoRenderer::PathTraced;\n    offline_.iterCount = pt ? int(kVideoRealtimeQualities[cfg.quality].ptPasses) : 1;\n    view.camera = vr180::Camera(offline_.vrCenter, offline_.vrFace, cfg.vrIpdMm, cfg.vrUnitsPerMeter, cfg.vrLayout);\n    view.prevCamera = view.camera;\n    view.cameraCut = offline_.iter == 0;\n    view.motionBlur = false;\n    view.extraViews.clear();\n    view.mainRect[0] = view.mainRect[1] = 0;\n    view.mainRect[2] = view.mainRect[3] = 1;\n    view.frameGen = false;\n    view.videoLayers.clear(); // flat overlays / background video do not project onto the hemisphere\n    view.effectDt = 1.0f / float(cfg.fps);\n    view.effectStateReset = offline_.renderedFrame == 0 && offline_.vrFace == 0 && offline_.iter == 0;\n    view.effectStateAdvance = offline_.vrFace == 0 && offline_.iter == 0;\n    view.ptFirstPass = pt && offline_.iter == 0;\n    view.ptStaticPass = pt && offline_.iter > 0;\n    view.ptPassIndex = offline_.iter;\n    renderer_.Render(cmd, view);\n}\n\nvoid App::AfterVr180Frame() {\n    if (++offline_.iter < offline_.iterCount) return;\n    ImageRGBA8 face;\n    if (!renderer_.ReadFinalImage(face, false) || face.Empty() ||\n        face.Width() != vr180::FaceSize(offline_.video.VrResolution()) || face.Height() != face.Width()) {\n        LOG_ERROR(\"VR180: face readback failed\");\n        toast_ = {\"VR180 face readback failed\", \"\", {}, true, timeSeconds_ + 8.0};\n        FinishOffline(true);\n        return;\n    }\n    offline_.vrFaces[offline_.vrFace++] = std::move(face);\n    offline_.iter = 0;\n    if (offline_.vrFace < vr180::ViewCount(offline_.video.vrLayout)) return;\n    ImageRGBA8 image;\n    if (!vr180::Stitch(offline_.vrFaces, vr180::EyeSize(offline_.video.VrResolution()), offline_.video.vrLayout, image)) {\n        LOG_ERROR(\"VR180: projection failed\");\n        FinishOffline(true);\n        return;\n    }\n    for (auto& f : offline_.vrFaces) f = ImageRGBA8{};\n    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now()-offline_.imageStartClock).count();\n    ++offline_.renderedFrame;\n    EncodeOfflineImage(std::move(image), sec);\n    if (offline_.mode == OfflineMode::None) return;\n    if (offline_.frame >= offline_.frameCount) FinishOffline(false);\n    else offline_.beginPending = true;\n}\n\nvoid App::RecordOfflineFrame(ID3D12GraphicsCommandList* cmd) {")

# V8.1: parse VR fields before the legacy settings chain (MSVC C1061).
replace('src/app/Settings.cpp',
        "        if (key == \"libraryPath\") libraryPath = value;",
        "        // VR settings handled outside the legacy else-if chain (MSVC C1061).\n        if (key == \"videoVr180\") {\n            if (ParseBool(value, b)) video.vr180 = b;\n            continue;\n        }\n        if (key == \"videoVrIpdMm\") {\n            if (ParseFloat(value, f)) video.vrIpdMm = f;\n            continue;\n        }\n        if (key == \"videoVrUnitsPerMeter\") {\n            if (ParseFloat(value, f)) video.vrUnitsPerMeter = f;\n            continue;\n        }\n        if (key == \"videoVrLayout\") { if (ParseInt(value, i)) video.vrLayout = i; continue; }\n        if (key == \"videoVrResolution\") { if (ParseInt(value, i)) video.vrResolution = i; continue; }\n        if (key == \"videoHevc\") { if (ParseBool(value, b)) video.hevc = b; continue; }\n        if (key == \"videoAv1\") { if (ParseBool(value, b)) video.av1 = b; continue; }\n        if (key == \"highPrecisionPhysics\") { if (ParseBool(value, b)) highPrecisionPhysics = b; continue; }\n        if (key == \"rasterHQShadows\") { if (ParseBool(value, b)) rasterHQShadows = b; continue; }\n        if (key == \"rasterHQAA\") { if (ParseBool(value, b)) rasterHQAA = b; continue; }\n        if (key == \"libraryPath\") libraryPath = value;")

# V9: procedural facial animation in Studio, also evaluated during 2D/VR export.
(root / 'src/anim/AutoFace.h').write_text("#pragma once\n// Timeline-driven facial animation. Does not mutate VMD keys.\n#include \"anim/ModelInstance.h\"\n#include \"anim/Motion.h\"\n#include \"audio/AudioPlayer.h\"\n#include \"core/Log.h\"\n#include <algorithm>\n#include <chrono>\n#include <cmath>\n#include <cstdint>\n#include <filesystem>\n#include <future>\n#include <initializer_list>\n#include <string>\n#include <string_view>\n#include <vector>\n\nnamespace mmdx::autoface {\ninline std::string LowerAscii(std::string s) {\n    for (char& c:s) if (c >= 'A' && c <= 'Z') c = char(c - 'A' + 'a');\n    return s;\n}\ninline bool Named(const PmxMorph& m, std::initializer_list<std::string_view> names) {\n    const auto a=LowerAscii(m.name), b=LowerAscii(m.nameEn);\n    for (auto n:names) if (a==n || b==n) return true;\n    return false;\n}\ninline bool Supported(const PmxMorph& m) {\n    return m.type==PmxMorphType::Vertex || m.type==PmxMorphType::Group ||\n           m.type==PmxMorphType::Bone || m.type==PmxMorphType::Flip;\n}\ninline int Find(const PmxModel& p, std::initializer_list<std::string_view> names) {\n    for (auto n:names) for (size_t i=0;i<p.morphs.size();++i)\n        if (Supported(p.morphs[i]) && Named(p.morphs[i],{n})) return int(i);\n    return -1;\n}\ninline int Mouth(const PmxModel& p) {\n    return Find(p,{\"あ\",\"ア\",\"aa\",\"a\",\"vrc.v_aa\",\"viseme_aa\",\"mouthopen\",\"mouth_open\",\"mouth open\",\"jawopen\",\"jaw_open\",\"jaw open\",\"口開け\",\"口開き\",\"お\",\"オ\",\"oh\",\"o\"});\n}\ninline int Blink(const PmxModel& p) { return Find(p,{\"まばたき\",\"瞬き\",\"blink\",\"eyesclosed\",\"eyes_closed\",\"eyeclose\",\"eye_close\",\"eye close\",\"eye blink\"}); }\ninline int BlinkLeft(const PmxModel& p) { return Find(p,{\"blink_l\",\"blinkleft\",\"blink left\",\"eyeBlinkLeft\",\"eyeblinkleft\",\"eye_blink_l\",\"ウィンク\",\"ウィンク左\",\"左まばたき\"}); }\ninline int BlinkRight(const PmxModel& p) { return Find(p,{\"blink_r\",\"blinkright\",\"blink right\",\"eyeblinkright\",\"eye_blink_r\",\"ウィンク右\",\"右まばたき\"}); }\ninline bool MouthFamily(const PmxMorph& m) {\n    return m.panel==3 || Named(m,{\"あ\",\"い\",\"う\",\"え\",\"お\",\"ア\",\"イ\",\"ウ\",\"エ\",\"オ\",\"a\",\"i\",\"u\",\"e\",\"o\",\"aa\",\"ih\",\"ou\",\"ee\",\"oh\",\"mouthopen\",\"mouth_open\",\"mouth open\",\"jawopen\",\"jaw_open\",\"jaw open\",\"vrc.v_aa\",\"vrc.v_ih\",\"vrc.v_ou\",\"vrc.v_ee\",\"vrc.v_oh\",\"viseme_aa\"});\n}\ninline bool EyeFamily(const PmxMorph& m) {\n    return m.panel==2 || Named(m,{\"まばたき\",\"瞬き\",\"blink\",\"blink_l\",\"blink_r\",\"blinkleft\",\"blinkright\",\"eyeblinkleft\",\"eyeblinkright\",\"eyesclosed\",\"eyes_closed\",\"eyeclose\",\"eye_close\",\"eye close\",\"ウィンク\",\"ウィンク左\",\"ウィンク右\"});\n}\ninline bool HasAuthored(const ModelInstance& inst, const BoundMotion* motion, bool mouth) {\n    const auto& ms=inst.Model().morphs;\n    for (size_t i=0;i<ms.size();++i) {\n        const auto& m=ms[i];\n        if (!(mouth?MouthFamily(m):EyeFamily(m))) continue;\n        // Never fight active authored face poses. Zero-only placeholder VMD tracks do not suppress automation.\n        if (std::abs(inst.MorphWeight(int(i)))>0.001f || (motion && motion->HasActiveMorphTrack(int(i)))) return true;\n    }\n    return false;\n}\ninline uint32_t Hash(uint32_t x) {\n    x^=x>>16; x*=0x7feb352du; x^=x>>15; x*=0x846ca68bu; return x^(x>>16);\n}\ninline float BlinkAt(double t, uint32_t seed) {\n    if (!std::isfinite(t) || t<0) return 0;\n    const double cycle=std::floor(t/4.5);\n    const uint32_t index=uint32_t(std::fmod(cycle,4294967296.0));\n    const double start=0.65+double(Hash(seed ^ index*0x9e3779b9u)&65535u)/65535.0*2.7;\n    const double dt=t-cycle*4.5-start;\n    if (dt<0 || dt>=0.18) return 0;\n    const float w=float(dt<0.065?dt/0.065:(0.18-dt)/0.115);\n    const float x=std::clamp(w,0.0f,1.0f);\n    return x*x*(3-2*x);\n}\ninline void Apply(ModelInstance& inst,const BoundMotion* motion,bool lip,bool blink,float strength,\n                  float envelope,double seconds,uint32_t seed,bool manualMouth,bool manualEye) {\n    const auto& p=inst.Model();\n    if (lip && !manualMouth && envelope>0 && !HasAuthored(inst,motion,true)) {\n        const int id=Mouth(p);\n        if (id>=0) inst.SetProceduralMorph(id,std::clamp(envelope*strength,0.0f,1.0f));\n    }\n    if (blink && !manualEye && !HasAuthored(inst,motion,false)) {\n        const float w=BlinkAt(seconds,seed);\n        if (w>0) {\n            const int both=Blink(p);\n            if (both>=0) inst.SetProceduralMorph(both,w);\n            else {\n                const int l=BlinkLeft(p), r=BlinkRight(p);\n                if (l>=0 && r>=0 && l!=r) { inst.SetProceduralMorph(l,w); inst.SetProceduralMorph(r,w); }\n            }\n        }\n    }\n}\nclass AudioEnvelope {\n    static constexpr int kRate=100;\n    std::filesystem::path path_, pending_;\n    std::future<std::vector<float>> future_;\n    std::vector<float> wave_;\n    bool running_=false;\n    void Collect(bool wait) {\n        if (!running_) return;\n        if (!wait && future_.wait_for(std::chrono::seconds(0))!=std::future_status::ready) return;\n        std::vector<float> result;\n        try { result=future_.get(); } catch (...) {}\n        running_=false;\n        path_=pending_;\n        pending_.clear();\n        wave_=std::move(result);\n        if (wave_.empty()) LOG_WARN(\"AutoFace: audio envelope decode failed\");\n        else LOG_INFO(\"AutoFace: audio envelope ready (%zu buckets)\",wave_.size()/2);\n    }\npublic:\n    // Called only on the main thread. During export, ensure the envelope is ready before frame 0.\n    float Sample(const std::filesystem::path& path,double seconds,bool wait) {\n        Collect(wait);\n        if (path.empty()) return 0;\n        if (path_!=path && !running_) {\n            pending_=path;\n            try {\n                future_=std::async(std::launch::async,[path]{\n                    std::vector<float> w;\n                    AudioPlayer::BuildWaveform(path,kRate,w);\n                    return w;\n                });\n                running_=true;\n            } catch (...) { path_=path; wave_.clear(); pending_.clear(); }\n            Collect(wait);\n        }\n        if (path_!=path || wave_.size()<2 || !std::isfinite(seconds) || seconds<0) return 0;\n        const double pos=seconds*kRate;\n        const size_t n=wave_.size()/2;\n        if (pos>=double(n)) return 0;\n        const int64_t i=int64_t(pos);\n        // Smoothed RMS; deterministic under seek, 2D and multi-view VR export.\n        const auto rms=[&](int64_t j) {\n            if (j<0 || uint64_t(j)>=n) return 0.0f;\n            return wave_[size_t(j)*2+1];\n        };\n        float a=0, b=0;\n        const float weights[]={1,2,3,4,3,2,1};\n        for (int k=-3;k<=3;++k) {a+=rms(i+k)*weights[k+3]; b+=rms(i+1+k)*weights[k+3];}\n        const float f=float(pos-double(i));\n        const float level=(a*(1-f)+b*f)/16.0f;\n        const float open=std::clamp((level-0.018f)*4.0f,0.0f,1.0f);\n        return open*open*(3-2*open);\n    }\n};\n} // namespace mmdx::autoface\n", encoding='utf-8')
replace("src/anim/Motion.h",
        "    int BoundMorphCount() const { return (int)morphTracks_.size(); }",
        "    int BoundMorphCount() const { return (int)morphTracks_.size(); }\n    bool HasActiveMorphTrack(int morph) const;")
replace("src/anim/Motion.cpp",
        "void BoundMotion::Evaluate(float frame, ModelInstance& inst) const {",
        "bool BoundMotion::HasActiveMorphTrack(int morph) const {\n    for (const auto& track:morphTracks_) if (track.morph==morph)\n        for (const auto& key:track.keys) if (std::abs(key.weight)>0.001f) return true;\n    return false;\n}\n\nvoid BoundMotion::Evaluate(float frame, ModelInstance& inst) const {")
replace("src/anim/ModelInstance.h",
        "    void SetMorphWeight(int morph, float weight);",
        "    void SetMorphWeight(int morph, float weight);\n    // Runtime-only facial layer, cleared by ResetPose; authored morph inputs remain unchanged.\n    void SetProceduralMorph(int morph, float weight);")
replace("src/anim/ModelInstance.h",
        "    std::vector<float> morphWeight_;",
        "    std::vector<float> morphWeight_;\n    std::vector<float> proceduralMorphWeight_;")
replace("src/anim/ModelInstance.cpp",
        "    morphWeight_.assign(model_->morphs.size(), 0.0f);",
        "    morphWeight_.assign(model_->morphs.size(), 0.0f);\n    proceduralMorphWeight_.assign(model_->morphs.size(), 0.0f);")
replace("src/anim/ModelInstance.cpp",
        "    std::fill(morphWeight_.begin(), morphWeight_.end(), 0.0f);",
        "    std::fill(morphWeight_.begin(), morphWeight_.end(), 0.0f);\n    std::fill(proceduralMorphWeight_.begin(), proceduralMorphWeight_.end(), 0.0f);")
replace("src/anim/ModelInstance.cpp",
        "void ModelInstance::SetIkEnabled(int ikBone, bool enabled) {",
        "void ModelInstance::SetProceduralMorph(int morph, float weight) {\n    if (morph >= 0 && morph < (int)proceduralMorphWeight_.size()) proceduralMorphWeight_[morph] = weight;\n}\n\nvoid ModelInstance::SetIkEnabled(int ikBone, bool enabled) {")
replace("src/anim/ModelInstance.cpp",
        "    for (size_t i = 0; i < morphWeight_.size(); ++i)\n        if (morphWeight_[i] != 0.0f) AddMorph((int)i, morphWeight_[i], 0);",
        "    for (size_t i = 0; i < morphWeight_.size(); ++i) {\n        const float weight = morphWeight_[i] != 0.0f ? morphWeight_[i] : proceduralMorphWeight_[i];\n        if (weight != 0.0f) AddMorph((int)i, weight, 0);\n    }")
replace("src/studio/StudioProject.h",
        "    bool physicsOff = false;           // P2.2: rigid-body physics off for this model (\"physics\": false, absent = on)",
        "    bool physicsOff = false;           // P2.2: rigid-body physics off for this model (\"physics\": false, absent = on)\n    bool autoLipSync = false, autoBlink = false;\n    float lipStrength = 1.0f;")
replace("src/studio/StudioDoc.h",
        "    bool physicsOff = false;       // P2.2: rigid-body physics is off for this model (saved in the project; baked keys replace it)",
        "    bool physicsOff = false;       // P2.2: rigid-body physics is off for this model (saved in the project; baked keys replace it)\n    bool autoLipSync = false, autoBlink = false;\n    float lipStrength = 1.0f;")
replace("src/studio/StudioDoc.h",
        "    bool physicsOff = false;                 // P2.2: physics off for this model (project files)",
        "    bool physicsOff = false;                 // P2.2: physics off for this model (project files)\n    bool autoLipSync = false, autoBlink = false;\n    float lipStrength = 1.0f;")
replace("src/studio/StudioProject.cpp",
        "            if (m.physicsOff) jm[\"physics\"] = false;  // P2.2: only written when off (absent = physics on)",
        "            if (m.physicsOff) jm[\"physics\"] = false;  // P2.2: only written when off (absent = physics on)\n            if (m.autoLipSync) jm[\"autoLipSync\"] = true;\n            if (m.autoBlink) jm[\"autoBlink\"] = true;\n            if (m.lipStrength != 1.0f) jm[\"lipStrength\"] = m.lipStrength;")
replace("src/studio/StudioProject.cpp",
        "                pm.physicsOff = !ReadBool(m, \"physics\", true);  // absent = physics on; false = baked / off",
        "                pm.physicsOff = !ReadBool(m, \"physics\", true);  // absent = physics on; false = baked / off\n                pm.autoLipSync = ReadBool(m, \"autoLipSync\", false);\n                pm.autoBlink = ReadBool(m, \"autoBlink\", false);\n                pm.lipStrength = float(std::clamp(ReadDouble(m, \"lipStrength\", 1.0), 0.0, 2.0));")
replace("src/studio/StudioLoader.cpp",
        "            m.physicsOff = pm.physicsOff;",
        "            m.physicsOff = pm.physicsOff;\n            m.autoLipSync = pm.autoLipSync;\n            m.autoBlink = pm.autoBlink;\n            m.lipStrength = pm.lipStrength;")
replace("src/app/UiStudioProject.cpp",
        "        pm.physicsOff = m.physicsOff;",
        "        pm.physicsOff = m.physicsOff;\n        pm.autoLipSync = m.autoLipSync;\n        pm.autoBlink = m.autoBlink;\n        pm.lipStrength = m.lipStrength;")
replace("src/app/App.h",
        "#include \"anim/ModelInstance.h\"",
        "#include \"anim/ModelInstance.h\"\n#include \"anim/AutoFace.h\"")
replace("src/app/App.h",
        "    AudioPlayer audio_;",
        "    AudioPlayer audio_;\n    autoface::AudioEnvelope faceEnvelope_;")
replace("src/app/UiStudio.cpp",
        "        sm->physicsOff = m.physicsOff;",
        "        sm->physicsOff = m.physicsOff;\n        sm->autoLipSync = m.autoLipSync;\n        sm->autoBlink = m.autoBlink;\n        sm->lipStrength = m.lipStrength;")
replace("src/app/UiStudio.cpp",
        "    const bool posed = StudioApplyPose(m);\n    if (m.kind == ModelKind::Character) {",
        "    const bool posed = StudioApplyPose(m);\n    if (m.kind == ModelKind::Character && (m.autoLipSync || m.autoBlink)) {\n        const double t=double(frame)/kMmdFps;\n        const float env=m.autoLipSync && d.hasAudio\n            ? faceEnvelope_.Sample(d.audioPath,t-d.audioOffset,offline_.mode!=OfflineMode::None) : 0.0f;\n        bool manualMouth=false, manualEye=false;\n        if (posed) for (const auto& [idx, weight]:m.pose.morphs) {\n            if (idx<0 || size_t(idx)>=inst.Model().morphs.size()) continue;\n            const auto& morph=inst.Model().morphs[size_t(idx)];\n            manualMouth|=autoface::MouthFamily(morph);\n            manualEye|=autoface::EyeFamily(morph);\n        }\n        autoface::Apply(inst,m.bound.get(),m.autoLipSync,m.autoBlink,m.lipStrength,env,t,m.uid,manualMouth,manualEye);\n    }\n    if (m.kind == ModelKind::Character) {")
replace("src/app/UiStudio.cpp",
        "        const StudioModel* m = d.Selected();\n        // S4: the camera target names the camera being edited (uid 0 = the main camera)",
        "        StudioModel* m = d.Selected();\n        // S4: the camera target names the camera being edited (uid 0 = the main camera)")
replace("src/app/UiStudio.cpp",
        "            if (m->kind == ModelKind::Character) DrawStudioShaderRow(w);",
        "            if (m->kind == ModelKind::Character && m->pmx) {\n                ImGui::Dummy(ImVec2(w,Dp(6.0f)));\n                ImGui::SeparatorText(\"Facial animation\");\n                bool changed=false;\n                const bool mouth=autoface::Mouth(*m->pmx)>=0;\n                const bool eyes=autoface::Blink(*m->pmx)>=0 ||\n                    (autoface::BlinkLeft(*m->pmx)>=0 && autoface::BlinkRight(*m->pmx)>=0);\n                if (!mouth) ImGui::TextWrapped(\"No supported mouth morph found.\");\n                ImGui::BeginDisabled(!mouth);\n                changed |= Switch(\"##autolipsync\",\"Auto Lip Sync\",&m->autoLipSync,\"Audio amplitude drives the mouth; VMD face keys have priority.\");\n                if (m->autoLipSync) {\n                    changed |= SliderRow(\"##lipsyncstrength\",\"Lip intensity\",&m->lipStrength,0.0f,2.0f,\"%.2f\");\n                    if (!d.hasAudio) ImGui::TextWrapped(\"Add audio to drive the mouth.\");\n                }\n                ImGui::EndDisabled();\n                if (!eyes) ImGui::TextWrapped(\"No supported blink morph found.\");\n                ImGui::BeginDisabled(!eyes);\n                changed |= Switch(\"##autoblink\",\"Auto Blink\",&m->autoBlink,\"Timeline-based blinking; VMD face keys have priority.\");\n                ImGui::EndDisabled();\n                if (changed) ++d.projectVersion;\n            }\n            if (m->kind == ModelKind::Character) DrawStudioShaderRow(w);")

# V10: native HEVC encoder, 6K/8K and VR360 formats.
replace("src/app/VideoEncoder.h",
        "        uint32_t videoBitrate = 40'000'000;    // bits per second (H.264 High profile)",
        "        uint32_t videoBitrate = 40'000'000;    // bits per second\n        bool hevc = false;")
replace("src/app/VideoEncoder.cpp",
        "out->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_H264);",
        "out->SetGUID(MF_MT_SUBTYPE, desc.hevc ? MFVideoFormat_HEVC : MFVideoFormat_H264);")
replace("src/app/VideoEncoder.cpp",
        "    if (SUCCEEDED(hr)) hr = out->SetUINT32(MF_MT_MPEG2_PROFILE, eAVEncH264VProfile_High);",
        "    if (SUCCEEDED(hr)) hr = out->SetUINT32(MF_MT_MPEG2_PROFILE, desc.hevc ? (UINT32)eAVEncH265VProfile_Main_420_8 : (UINT32)eAVEncH264VProfile_High);")
replace("src/app/VideoEncoder.cpp",
        "        if (error) *error = buf;\n        cleanup();",
        "        if (error) *error = std::string(desc.hevc ? \"HEVC encoder: \" : \"H.264 encoder: \") + buf;\n        impl.writer.Reset();\n        cleanup();")
replace("src/app/VideoEncoder.cpp",
        "    LOG_INFO(\"video: writing %s (%ux%u @ %u fps, audio %s)\", PathToUtf8(mp4Path).c_str(),\n             desc.width, desc.height, desc.fps, impl.hasAudio ? \"yes\" : \"no\");",
        "    LOG_INFO(\"video: writing %s (%ux%u @ %u fps, %s, audio %s)\", PathToUtf8(mp4Path).c_str(),\n             desc.width, desc.height, desc.fps, desc.hevc ? \"HEVC\" : \"H264\", impl.hasAudio ? \"yes\" : \"no\");")
replace("src/app/UiOffline.cpp",
        "        if (!offline_.sink->Open(std::move(encoder))) {",
        "        if (!offline_.sink->Open(std::move(encoder), {}, cfg.vr180 ? 1u : 4u)) {")
replace("src/app/UiOffline.cpp",
        "        renderer_.SetOfflinePreviewImage(img);",
        "        if (offline_.video.vr180 && img.Width() > 1920) {\n            ImageRGBA8 preview;\n            preview.mips.resize(1);\n            auto& lv = preview.mips[0];\n            lv.pixels = DownscaleRgba8(img.Width(), img.Height(), img.mips[0].pixels.data(), 1920, lv.width, lv.height);\n            renderer_.SetOfflinePreviewImage(preview);\n        } else renderer_.SetOfflinePreviewImage(img);")
replace("src/app/UiVideoDialog.cpp",
        "        formatChanged |= Segmented(\"##vres\", resLabels, kVideoResolutionCount, &cfg.resolution, halfW / Dpi(), 36.0f);",
        "        if (cfg.vr180) {\n            // No popup here: the parent modal forces focus every frame.\n            const char* sizes[]={\"1440x720\",\"2160x1080\",\"2880x1440\",\"3840x1920\",\"5760x2880 (6K)\",\"7680x3840 (8K)\"};\n            ImGui::PushID(\"vrres\");\n            for (int i=0; i<6; ++i) {\n                if (ImGui::RadioButton(sizes[i], cfg.VrResolution()==i)) {\n                    cfg.vrResolution=i;\n                    cfg.Clamp();\n                    formatChanged=true;\n                }\n            }\n            ImGui::PopID();\n        } else {\n            formatChanged |= Segmented(\"##vres\", resLabels, kVideoResolutionCount, &cfg.resolution, halfW / Dpi(), 36.0f);\n        }")
replace("src/app/UiVideoDialog.cpp",
        "        const int recommended = RecommendedBitrateMbps(res.height, cfg.fps);",
        "        const int recommended = RecommendedBitrateMbps(cfg.vr180 ? vr180::EyeSize(cfg.VrResolution()) : res.height, cfg.fps);")
replace("src/app/UiVideoDialog.cpp",
        "                          cfg.bitrateMbps >= recommended ? Tr(\"깨끗한 화질\") : Tr(\"용량 우선\"), (int)res.height, cfg.fps,",
        "                          cfg.bitrateMbps >= recommended ? Tr(\"깨끗한 화질\") : Tr(\"용량 우선\"), (int)(cfg.vr180 ? vr180::EyeSize(cfg.VrResolution()) : res.height), cfg.fps,")
replace("src/app/VideoConfig.h",
        "    mix(fields, sizeof(fields));",
        "    mix(fields, sizeof(fields));\n    if (c.hevc) { const int codec = 1; mix(&codec, sizeof(codec)); }")

# V10.1: replace popup-based VR controls with inline controls; the render modal forces focus.

# V11: native spherical metadata injection after MP4 finalization.
(root / 'src/app/VrMetadata.h').write_text("#pragma once\n// Spherical Video V2 (st3d, sv3d/equi); no re-encoding.\n// https://github.com/google/spatial-media/blob/master/docs/spherical-video-v2-rfc.md\n#include <Windows.h>\n#include <algorithm>\n#include <cstdint>\n#include <cstring>\n#include <filesystem>\n#include <fstream>\n#include <vector>\n\nnamespace mmdx::vrmeta {\nusing Bytes=std::vector<uint8_t>;\ninline uint32_t U32(const uint8_t* p) { return (uint32_t(p[0])<<24)|(uint32_t(p[1])<<16)|(uint32_t(p[2])<<8)|p[3]; }\ninline uint64_t U64(const uint8_t* p) { return (uint64_t(U32(p))<<32)|U32(p+4); }\ninline void Put32(Bytes& b,uint32_t x){b.push_back(uint8_t(x>>24));b.push_back(uint8_t(x>>16));b.push_back(uint8_t(x>>8));b.push_back(uint8_t(x));}\ninline void Add(Bytes& a,const Bytes& b){a.insert(a.end(),b.begin(),b.end());}\ninline Bytes Box(const char* type,const Bytes& payload){Bytes b;Put32(b,uint32_t(payload.size()+8));b.insert(b.end(),type,type+4);Add(b,payload);return b;}\ninline bool Is(const uint8_t* p,const char* s){return std::memcmp(p,s,4)==0;}\ninline Bytes Metadata(int layout){\n    Bytes st(4,0);st.push_back(layout==0?2:layout==2?1:0);\n    Bytes sh(4,0);const char name[]=\"MMDX12 Arc Fix\";sh.insert(sh.end(),name,name+sizeof(name));\n    Bytes eq(12,0);Put32(eq,layout==0?0x40000000u:0);Put32(eq,layout==0?0x40000000u:0);\n    Bytes proj=Box(\"prhd\",Bytes(16,0));Add(proj,Box(\"equi\",eq));\n    Bytes sv=Box(\"svhd\",sh);Add(sv,Box(\"proj\",proj));\n    Bytes out=Box(\"st3d\",st);Add(out,Box(\"sv3d\",sv));return out;\n}\nstruct Atom{size_t start=0,end=0,header=0;};\ninline bool Next(const Bytes& b,size_t at,size_t end,Atom& a){\n    if(end>b.size()||at>end||end-at<8)return false;\n    uint64_t n=U32(b.data()+at);size_t hdr=8;\n    if(n==1){if(end-at<16)return false;n=U64(b.data()+at+8);hdr=16;}\n    // Only explicit-sized nested boxes are supported.\n    if(n<hdr||n>end-at)return false;\n    a={at,at+size_t(n),hdr};return true;\n}\ninline void Raw(Bytes& dst,const Bytes& b,size_t a,size_t z){dst.insert(dst.end(),b.begin()+a,b.begin()+z);}\ninline bool Type(const Bytes& b,const Atom& a,const char* s){return Is(b.data()+a.start+4,s);}\ninline Bytes Rebox(const Bytes& b,const Atom& a,const Bytes& data){\n    char t[5]{};std::memcpy(t,b.data()+a.start+4,4);return Box(t,data);\n}\n// Walk only known container paths. Audio entries and all offset tables remain unchanged.\ninline bool Rewrite(const Bytes& src,const Atom& a,int level,int layout,Bytes& out,int& tagged){\n    const size_t p=a.start+a.header;\n    if(level==6){ // visual sample entry (78-byte fixed payload)\n        if(a.end-p<78)return false;\n        Bytes body;Raw(body,src,p,p+78);\n        bool hasCodec=false,inserted=false;\n        for(size_t i=p+78;i<a.end;){\n            Atom c;if(!Next(src,i,a.end,c))return false;\n            if(Type(src,c,\"avcC\")||Type(src,c,\"hvcC\")||Type(src,c,\"av1C\"))hasCodec=true;\n            if(!inserted&&(Type(src,c,\"pasp\")||Type(src,c,\"clap\"))){Add(body,Metadata(layout));inserted=true;}\n            if(!Type(src,c,\"st3d\")&&!Type(src,c,\"sv3d\"))Raw(body,src,c.start,c.end);\n            i=c.end;\n        }\n        if(!hasCodec)return false;\n        if(!inserted)Add(body,Metadata(layout));\n        Add(out,Rebox(src,a,body));++tagged;return true;\n    }\n    const char* path[]={\"trak\",\"mdia\",\"minf\",\"stbl\",\"stsd\"};\n    Bytes body;size_t i=p;uint32_t entries=0,seen=0;\n    if(level==5){if(a.end-p<8||U32(src.data()+p)!=0)return false;entries=U32(src.data()+p+4);Raw(body,src,p,p+8);i+=8;}\n    for(;i<a.end;){\n        Atom c;if(!Next(src,i,a.end,c))return false;\n        bool descend=level<5?Type(src,c,path[level]):\n            (Type(src,c,\"avc1\")||Type(src,c,\"avc3\")||Type(src,c,\"hvc1\")||Type(src,c,\"hev1\")||Type(src,c,\"av01\"));\n        if(descend){if(!Rewrite(src,c,level+1,layout,body,tagged))return false;}\n        else Raw(body,src,c.start,c.end);\n        ++seen;i=c.end;\n    }\n    if(level==5&&seen!=entries)return false;\n    Add(out,Rebox(src,a,body));return true;\n}\ninline bool RewriteMoov(const Bytes& src,int layout,Bytes& dst){\n    if(layout<0||layout>2)return false;\n    Atom a;if(!Next(src,0,src.size(),a)||a.end!=src.size()||!Type(src,a,\"moov\"))return false;\n    int count=0;dst.clear();return Rewrite(src,a,0,layout,dst,count)&&count>0;\n}\ninline bool Read(std::ifstream& in,uint64_t pos,uint8_t* p,size_t n){\n    in.clear();in.seekg(std::streamoff(pos));return bool(in.read(reinterpret_cast<char*>(p),std::streamsize(n)));\n}\ninline bool Copy(std::ifstream& in,std::ofstream& out,uint64_t pos,uint64_t size){\n    std::vector<uint8_t> buf(1u<<20);\n    while(size){size_t n=size_t(std::min<uint64_t>(size,buf.size()));if(!Read(in,pos,buf.data(),n))return false;\n        if(!out.write(reinterpret_cast<const char*>(buf.data()),std::streamsize(n)))return false;pos+=n;size-=n;}\n    return true;\n}\ninline bool Write(std::ofstream& out,const Bytes& b){return bool(out.write(reinterpret_cast<const char*>(b.data()),std::streamsize(b.size())));}\ninline bool Inject(const std::filesystem::path& path,int layout){\n    if(layout<0||layout>2)return false;\n    std::error_code ec;\n    const uint64_t total=std::filesystem::file_size(path,ec);\n    if(ec||total<8||total>uint64_t(INT64_MAX))return false;\n    std::ifstream in(path,std::ios::binary);if(!in)return false;\n    uint64_t mp=0,ms=0;bool media=false;\n    for(uint64_t pos=0;pos<total;){\n        uint8_t hdr[16]{};\n        if(total-pos<8||!Read(in,pos,hdr,8))return false;\n        uint64_t n=U32(hdr);uint64_t min=8;\n        if(n==1){if(total-pos<16||!Read(in,pos+8,hdr+8,8))return false;n=U64(hdr+8);min=16;}\n        // A zero-size mdat extends to EOF. Appending a moov would change its semantics.\n        if(n<min||n>total-pos||Is(hdr+4,\"moof\")||Is(hdr+4,\"sidx\")||Is(hdr+4,\"mfra\"))return false;\n        if(Is(hdr+4,\"moov\")){if(ms)return false;mp=pos;ms=n;}\n        if(Is(hdr+4,\"mdat\"))media=true;\n        pos+=n;\n    }\n    if(!media||!ms||ms>128ull*1024*1024)return false;\n    Bytes old(size_t(ms),0),updated;\n    if(!Read(in,mp,old.data(),old.size())||!RewriteMoov(old,layout,updated))return false;\n    // Create a sibling temp file; original stays untouched until the complete new file is ready.\n    std::filesystem::path tmp=path;\n    tmp+=L\".vrmeta-\"+std::to_wstring(GetCurrentProcessId())+L\"-\"+std::to_wstring(GetTickCount64())+L\".tmp\";\n    HANDLE reserved=CreateFileW(tmp.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);\n    if(reserved==INVALID_HANDLE_VALUE)return false;\n    CloseHandle(reserved);\n    bool ok=false;\n    {\n        std::ofstream out(tmp,std::ios::binary|std::ios::trunc);\n        if(out&&Copy(in,out,0,mp)){\n            if(mp+ms==total)ok=Write(out,updated);\n            else {\n                // Keep mdat at the identical absolute offset: old moov becomes free, new moov at EOF.\n                std::memcpy(old.data()+4,\"free\",4);\n                ok=Write(out,old)&&Copy(in,out,mp+ms,total-mp-ms)&&Write(out,updated);\n            }\n        }\n        out.flush();ok=ok&&bool(out);out.close();ok=ok&&bool(out);\n    }\n    in.close();\n    if(ok)ok=MoveFileExW(tmp.c_str(),path.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)!=FALSE;\n    if(!ok)std::filesystem::remove(tmp,ec);\n    return ok;\n}\n} // namespace mmdx::vrmeta\n", encoding='utf-8')
replace("src/app/VideoEncoder.h",
        "        bool hevc = false;",
        "        bool hevc = false;\n        int vrLayout = -1; // -1 flat, 0 VR180 SBS, 1 VR360 mono, 2 VR360 TB")
replace("src/app/UiOffline.cpp",
        "    d.hevc = cfg.hevc;",
        "    d.hevc = cfg.hevc;\n    d.vrLayout = cfg.vr180 && !probe ? cfg.vrLayout : -1;")
replace("src/app/VideoEncoder.cpp",
        "#include \"app/VideoEncoder.h\"",
        "#include \"app/VideoEncoder.h\"\n#include \"app/VrMetadata.h\"")
replace("src/app/VideoEncoder.cpp",
        "    LOG_INFO(\"video: finished %s (%u frames)\", PathToUtf8(impl.path).c_str(), impl.frames);",
        "    if (SUCCEEDED(hr) && impl.frames > 0 && impl.desc.vrLayout >= 0) {\n        bool tagged = false;\n        try { tagged = vrmeta::Inject(impl.path, impl.desc.vrLayout); } catch (...) {}\n        if (tagged) LOG_INFO(\"VR META: Spherical V2 written, layout %d\", impl.desc.vrLayout);\n        else LOG_WARN(\"VR META: metadata not written; original MP4 retained, choose projection manually\");\n    }\n    LOG_INFO(\"video: finished %s (%u frames)\", PathToUtf8(impl.path).c_str(), impl.frames);")
replace("src/app/UiVideoDialog.cpp",
        "            ImGui::TextWrapped(\"Raster / RT / PT. GI and alpha unavailable. No automatic VR metadata.\");",
        "            ImGui::TextWrapped(\"Raster / RT / PT. GI and alpha unavailable. Automatic spherical V2 metadata; player support varies.\");")

# V12: native Offline GI for VR180 and VR360, one pose per video frame.
replace("src/app/VideoConfig.h",
        "        if (vr180) { alpha = false; if (Gi()) renderer = (int)VideoRenderer::Raster; if (VrResolution() >= 4) hevc = true; }",
        "        if (vr180) { alpha = false; if (VrResolution() >= 4) hevc = true; }")
replace("src/app/App.h",
        "        int vrFace = 0;",
        "        int vrFace = 0;\n        bool vrGiFacePending = true; // begin a new GI job for this cube face")
replace("src/render/OfflineRenderer.h",
        "    bool exportAlpha = false;",
        "    bool exportAlpha = false;\n    bool sphericalFace = false; // no face-local vignette or MME post chain")
replace("src/render/RendererOffline.cpp",
        "    if (jobWithMme.mmeEffects.empty()) jobWithMme.mmeEffects = settings_.mmeEffects;",
        "    if (jobWithMme.mmeEffects.empty() && !jobWithMme.sphericalFace) jobWithMme.mmeEffects = settings_.mmeEffects;")
replace("src/render/OfflineRenderer.cpp",
        "                          (float)w, (float)h, 0.12f, (float)edgeLayers};",
        "                          (float)w, (float)h, job.sphericalFace ? 0.0f : 0.12f, (float)edgeLayers};")
replace("src/render/OfflineRenderer.cpp",
        "    if (mme && !dataView) {",
        "    if (mme && !dataView && !job.sphericalFace) {")
replace("src/app/UiOffline.cpp",
        "void App::RecordVr180Frame(ID3D12GraphicsCommandList* cmd) {\n    if (offline_.beginPending) {",
        "void App::RecordVr180Frame(ID3D12GraphicsCommandList* cmd) {\n    const bool gi = offline_.video.Gi();\n    if (gi && !offline_.beginPending && !offline_.vrGiFacePending) {\n        renderer_.RenderOffline(cmd);\n        return;\n    }\n    if (gi && !renderer_.OfflineReady()) {\n        renderer_.ClearBackBuffer(cmd);\n        if (!renderer_.OfflineSupported()) {\n            LOG_ERROR(\"VR GI: offline renderer unavailable\");\n            toast_ = {\"VR GI unavailable\", \"\", {}, true, timeSeconds_ + 8.0};\n            offline_.cancelRequested = true;\n        }\n        return;\n    }\n    if (offline_.beginPending) {")
replace("src/app/UiOffline.cpp",
        "        offline_.vrFace = 0;\n        offline_.iter = 0;",
        "        offline_.vrFace = 0;\n        offline_.vrGiFacePending = true;\n        offline_.iter = 0;")
replace("src/app/UiOffline.cpp",
        "    view.ptPassIndex = offline_.iter;\n    renderer_.Render(cmd, view);\n}\n\nvoid App::AfterVr180Frame() {",
        "    view.ptPassIndex = offline_.iter;\n    if (gi) {\n        OfflineJobDesc jd = MakeJobDesc(options_, settings_, cfg, true, true);\n        jd.width = jd.height = vr180::FaceSize(cfg.VrResolution());\n        jd.sphericalFace = true;\n        jd.dof = false;\n        jd.bloom = false;\n        jd.bloomConvolution = false;\n        jd.volumetric = false;\n        jd.effects.clear();\n        jd.mmeEffects.clear();\n        jd.exportAlpha = false;\n        jd.debugView = OfflineDebug::None;\n        jd.sceneTime = view.sceneTime;\n        jd.effectReset = true;\n        // The same posed models are uploaded above; no additional physics step per face.\n        // BeginOffline waits for the GPU and starts a fresh irradiance cache and accumulation.\n        renderer_.CancelOffline();\n        if (!renderer_.BeginOffline(cmd, view, jd) || renderer_.OfflineStatus().phase == OfflinePhase::Idle) {\n            LOG_ERROR(\"VR GI: failed to begin face %d\", offline_.vrFace);\n            toast_ = {\"VR GI face initialization failed\", \"\", {}, true, timeSeconds_ + 8.0};\n            renderer_.ClearBackBuffer(cmd);\n            offline_.cancelRequested = true;\n            return;\n        }\n        offline_.vrGiFacePending = false;\n        LOG_INFO(\"VR GI: frame %d/%d face %d/%d (%ux%u, %u-%u samples)\",\n                 offline_.frame + 1, offline_.frameCount, offline_.vrFace + 1,\n                 vr180::ViewCount(cfg.vrLayout), jd.width, jd.height, jd.minSamples, jd.maxSamples);\n        return;\n    }\n    renderer_.Render(cmd, view);\n}\n\nvoid App::AfterVr180Frame() {")
replace("src/app/UiOffline.cpp",
        "    if (++offline_.iter < offline_.iterCount) return;\n    ImageRGBA8 face;\n    if (!renderer_.ReadFinalImage(face, false) || face.Empty() ||",
        "    const bool gi = offline_.video.Gi();\n    if (gi) {\n        if (offline_.vrGiFacePending || renderer_.OfflineStatus().phase != OfflinePhase::Done) return;\n    } else if (++offline_.iter < offline_.iterCount) return;\n    ImageRGBA8 face;\n    const bool read = gi ? renderer_.ReadOfflineImage(face, false) : renderer_.ReadFinalImage(face, false);\n    if (!read || face.Empty() ||")
replace("src/app/UiOffline.cpp",
        "        LOG_ERROR(\"VR180: face readback failed\");\n        toast_ = {\"VR180 face readback failed\", \"\", {}, true, timeSeconds_ + 8.0};",
        "        LOG_ERROR(\"VR: face readback failed\");\n        toast_ = {\"VR face readback failed\", \"\", {}, true, timeSeconds_ + 8.0};\n        if (gi) renderer_.CancelOffline();")
replace("src/app/UiOffline.cpp",
        "    offline_.vrFaces[offline_.vrFace++] = std::move(face);\n    offline_.iter = 0;",
        "    offline_.vrFaces[offline_.vrFace++] = std::move(face);\n    if (gi) { renderer_.CancelOffline(); offline_.vrGiFacePending = true; }\n    offline_.iter = 0;")
replace("src/app/UiOffline.cpp",
        "    for (auto& f : offline_.vrFaces) f = ImageRGBA8{};\n    const double sec =",
        "    for (auto& f : offline_.vrFaces) f = ImageRGBA8{};\n    offline_.vrFace = 0;\n    const double sec =")
replace("src/app/UiOffline.cpp",
        "        pr.fraction = offline_.iterCount > 0 ? (float)offline_.iter / (float)offline_.iterCount : 0.0f;\n    }",
        "        pr.fraction = offline_.iterCount > 0 ? (float)offline_.iter / (float)offline_.iterCount : 0.0f;\n    }\n    if (video && offline_.video.vr180) {\n        const int views = vr180::ViewCount(offline_.video.vrLayout);\n        const float local = offline_.beginPending || (!offline_.realtime && offline_.vrGiFacePending) ? 0.0f : pr.fraction;\n        pr.fraction = std::clamp((float(offline_.vrFace) + local) / float(views), 0.0f, 1.0f);\n    }")
replace("src/app/UiVideoDialog.cpp",
        "            ImGui::TextWrapped(\"Raster / RT / PT. GI and alpha unavailable. Automatic spherical V2 metadata; player support varies.\");",
        "            ImGui::TextWrapped(\"Raster / RT / PT / Offline GI. Alpha unavailable. Automatic spherical V2 metadata; player support varies.\");\n            if (cfg.Gi()) ImGui::TextWrapped(\"VR GI: independent adaptive sampling per face. Motion blur, DoF and face-local post effects disabled. Start with a short low-resolution draft.\");")

# V13 experimental hardware AV1 via Media Foundation; no software fallback.
replace("src/app/VideoConfig.h",
        "    bool hevc = false;\n    int VrResolution()",
        "    bool hevc = false;\n    bool av1 = false;\n    int VrResolution()")
replace("src/app/VideoConfig.h",
        "        if (vr180) { alpha = false; if (VrResolution() >= 4) hevc = true; }",
        "        if (av1) hevc = false;\n        if (vr180) { alpha = false; if (VrResolution() >= 4 && !av1) hevc = true; }")
replace("src/app/VideoConfig.h",
        "    if (c.hevc) { const int codec = 1; mix(&codec, sizeof(codec)); }",
        "    if (c.hevc || c.av1) { const int codec = c.av1 ? 2 : 1; mix(&codec, sizeof(codec)); }")
replace("src/app/Settings.cpp",
        "    std::fprintf(f, \"videoVrLayout=%d\\nvideoVrResolution=%d\\nvideoHevc=%d\\n\", video.vrLayout, video.vrResolution, video.hevc ? 1 : 0);",
        "    std::fprintf(f, \"videoVrLayout=%d\\nvideoVrResolution=%d\\nvideoHevc=%d\\nvideoAv1=%d\\n\", video.vrLayout, video.vrResolution, video.hevc ? 1 : 0, video.av1 ? 1 : 0);")
replace("src/app/VideoEncoder.h",
        "        bool hevc = false;",
        "        bool hevc = false;\n        bool av1 = false;")
replace("src/app/UiOffline.cpp",
        "    d.hevc = cfg.hevc;",
        "    d.hevc = cfg.hevc;\n    d.av1 = cfg.av1;")
replace("src/app/UiVideoDialog.cpp",
        "        const char* codecLabels[] = {\"H.264 / AVC\", \"H.265 / HEVC\"};\n        int codec=cfg.hevc?1:0;\n        const bool forceHevc=cfg.vr180 && cfg.VrResolution()>=4;\n        ImGui::BeginDisabled(forceHevc);\n        if (Segmented(\"##vcodec\",codecLabels,2,&codec,colW/Dpi(),36.0f)) { cfg.hevc=codec==1; formatChanged=true; }\n        ImGui::EndDisabled();\n        if (forceHevc) ImGui::TextWrapped(\"6K/8K require HEVC; encoder availability depends on the system.\");",
        "        const char* codecLabels[] = {\"H.264 / AVC\", \"H.265 / HEVC\", \"AV1 (HW)\"};\n        int codec=cfg.av1?2:cfg.hevc?1:0;\n        const bool largeVr=cfg.vr180 && cfg.VrResolution()>=4;\n        const bool codecDisabled[]={largeVr,false,false};\n        if (Segmented(\"##vcodec\",codecLabels,3,&codec,colW/Dpi(),36.0f,nullptr,codecDisabled)) {\n            cfg.av1=codec==2; cfg.hevc=codec==1; cfg.Clamp(); formatChanged=true;\n        }\n        if (largeVr) ImGui::TextWrapped(\"6K/8K require HEVC or AV1; encoder limits depend on the system.\");\n        if (cfg.av1) ImGui::TextWrapped(\"Experimental hardware-only AV1 MP4. Requires registered hardware encoder and compatible MP4 sink. Use HEVC if unsupported.\");")
replace("src/app/VideoEncoder.cpp",
        "#include <mfreadwrite.h>",
        "#include <mfreadwrite.h>\n#include <mftransform.h>")
replace("src/app/VideoEncoder.cpp",
        "constexpr uint32_t kAudioChannels = 2;",
        "constexpr uint32_t kAudioChannels = 2;\nconstexpr GUID kArcAv1Subtype={0x31305641,0x0000,0x0010,{0x80,0x00,0x00,0xAA,0x00,0x38,0x9B,0x71}};\nconst char* CodecName(const VideoEncoder::Desc& d) { return d.av1?\"AV1\":d.hevc?\"HEVC\":\"H264\"; }\nbool HasHardwareAv1() {\n    MFT_REGISTER_TYPE_INFO output={MFMediaType_Video,kArcAv1Subtype};\n    IMFActivate** list=nullptr; UINT32 count=0;\n    const HRESULT hr=MFTEnumEx(MFT_CATEGORY_VIDEO_ENCODER,MFT_ENUM_FLAG_HARDWARE,nullptr,&output,&list,&count);\n    LOG_INFO(\"AV1: hardware enumeration HRESULT 0x%08X, %u candidates\",(unsigned)hr,count);\n    for(UINT32 i=0;list&&i<count;++i) {\n        WCHAR* name=nullptr; UINT32 length=0;\n        if(SUCCEEDED(list[i]->GetAllocatedString(MFT_FRIENDLY_NAME_Attribute,&name,&length))&&name) {\n            LOG_INFO(\"AV1: candidate %s\",PathToUtf8(std::filesystem::path(name)).c_str());\n            CoTaskMemFree(name);\n        }\n        list[i]->Release();\n    }\n    CoTaskMemFree(list);\n    return SUCCEEDED(hr)&&count>0;\n}\nbool ConfirmHardwareEncoder(IMFSinkWriter* writer,DWORD stream) {\n    Microsoft::WRL::ComPtr<IMFSinkWriterEx> ex;\n    if(!writer||FAILED(writer->QueryInterface(IID_PPV_ARGS(ex.GetAddressOf()))))return false;\n    for(DWORD i=0;i<32;++i) {\n        GUID category{};\n        Microsoft::WRL::ComPtr<IMFTransform> tr;\n        if(FAILED(ex->GetTransformForStream(stream,i,&category,tr.GetAddressOf())))break;\n        if(!IsEqualGUID(category,MFT_CATEGORY_VIDEO_ENCODER)||!tr)continue;\n        Microsoft::WRL::ComPtr<IMFAttributes> attrs;\n        UINT32 length=0;\n        if(SUCCEEDED(tr->GetAttributes(attrs.GetAddressOf()))&&attrs&&\n           SUCCEEDED(attrs->GetStringLength(MFT_ENUM_HARDWARE_URL_Attribute,&length))&&length>0) {\n            LOG_INFO(\"AV1: selected encoder exposes hardware device URL\");\n            return true;\n        }\n    }\n    LOG_WARN(\"AV1: selected encoder hardware identity could not be verified\");\n    return false;\n}")
replace("src/app/VideoEncoder.cpp",
        "out->SetGUID(MF_MT_SUBTYPE, desc.hevc ? MFVideoFormat_HEVC : MFVideoFormat_H264);",
        "out->SetGUID(MF_MT_SUBTYPE, desc.av1 ? kArcAv1Subtype : desc.hevc ? MFVideoFormat_HEVC : MFVideoFormat_H264);")
replace("src/app/VideoEncoder.cpp",
        "    if (SUCCEEDED(hr)) hr = out->SetUINT32(MF_MT_MPEG2_PROFILE, desc.hevc ? (UINT32)eAVEncH265VProfile_Main_420_8 : (UINT32)eAVEncH264VProfile_High);",
        "    if (SUCCEEDED(hr) && !desc.av1) hr = out->SetUINT32(MF_MT_MPEG2_PROFILE, desc.hevc ? (UINT32)eAVEncH265VProfile_Main_420_8 : (UINT32)eAVEncH264VProfile_High);")
replace("src/app/VideoEncoder.cpp",
        "    std::error_code ec;\n    std::filesystem::create_directories(mp4Path.parent_path(), ec);",
        "    if (desc.av1 && !HasHardwareAv1()) {\n        if (error) *error = \"AV1: no hardware encoder registered in Media Foundation. Select H.265/HEVC.\";\n        MFShutdown(); impl.mfStarted=false;\n        if (impl.comInit) { CoUninitialize(); impl.comInit=false; }\n        return false;\n    }\n    std::error_code ec;\n    std::filesystem::create_directories(mp4Path.parent_path(), ec);")
replace("src/app/VideoEncoder.cpp",
        "        if (error) *error = std::string(desc.hevc ? \"HEVC encoder: \" : \"H.264 encoder: \") + buf;",
        "        if (error) *error = std::string(CodecName(desc)) + \" encoder: \" + buf;")
replace("src/app/VideoEncoder.cpp",
        "    if (FAILED(hr) && impl.decoderOk) {",
        "    if (FAILED(hr) && impl.decoderOk && !desc.av1) {")
replace("src/app/VideoEncoder.cpp",
        "    hr = impl.writer->BeginWriting();\n    if (FAILED(hr)) return failWith(hr);",
        "    hr = impl.writer->BeginWriting();\n    if (FAILED(hr)) return failWith(hr);\n    if (desc.av1 && !ConfirmHardwareEncoder(impl.writer.Get(),impl.videoStream)) {\n        impl.writer.Reset();\n        if (error) *error = \"AV1: selected encoder hardware identity cannot be verified. Select H.265/HEVC.\";\n        cleanup();\n        std::filesystem::remove(mp4Path,ec);\n        return false;\n    }")
replace("src/app/VideoEncoder.cpp",
        "desc.width, desc.height, desc.fps, desc.hevc ? \"HEVC\" : \"H264\", impl.hasAudio ? \"yes\" : \"no\");",
        "desc.width, desc.height, desc.fps, CodecName(desc), impl.hasAudio ? \"yes\" : \"no\");")

# V14: local vocal feature extraction, optional high-quality physics and raster quality.
(root / "src/audio/VocalFeatures.h").write_text("#pragma once\n// Local stereo-center / harmonic vocal feature extraction, not neural stem separation.\n#include <algorithm>\n#include <array>\n#include <cmath>\n#include <complex>\n\nnamespace mmdx::vocal {\nconstexpr int kSampleRate=16000, kHop=640, kRate=25, kFft=1024;\nusing Frame=std::array<float,5>; // a i u e o\nusing Spectrum=std::array<std::complex<float>,kFft>;\ninline void Fft(Spectrum& a) {\n    for(int i=1,j=0;i<kFft;++i) {\n        int bit=kFft>>1;\n        for(;j&bit;bit>>=1) j^=bit;\n        j^=bit;\n        if(i<j) std::swap(a[i],a[j]);\n    }\n    for(int len=2;len<=kFft;len*=2) {\n        const float ang=-6.28318530718f/float(len);\n        const std::complex<float> step(std::cos(ang),std::sin(ang));\n        for(int i=0;i<kFft;i+=len) {\n            std::complex<float> w(1,0);\n            for(int j=0;j<len/2;++j) {\n                const auto u=a[i+j], v=a[i+j+len/2]*w;\n                a[i+j]=u+v; a[i+j+len/2]=u-v; w*=step;\n            }\n        }\n    }\n}\ninline Frame Analyze(const float* stereo,int count) {\n    Spectrum mid{},side{};\n    for(int i=0;i<count && i<kHop;++i) {\n        const float l=std::isfinite(stereo[2*i])?stereo[2*i]:0, r=std::isfinite(stereo[2*i+1])?stereo[2*i+1]:0;\n        const float w=0.5f-0.5f*std::cos(6.28318530718f*(i+0.5f)/kHop);\n        mid[i]=0.5f*(l+r)*w; side[i]=0.5f*(l-r)*w;\n    }\n    Fft(mid); Fft(side);\n    std::array<float,kFft/2> power{};\n    float sum=0;\n    for(int i=8;i<256;++i) { // 125 Hz - 4 kHz\n        const float m=std::norm(mid[i]), s=std::norm(side[i]);\n        const float mask=std::clamp((m-s*0.85f)/(m+s+1e-8f),0.0f,1.0f);\n        power[i]=m*mask*mask;\n        sum+=power[i];\n    }\n    if(sum<1e-6f) return {};\n    // Normalized autocorrelation via local mid-channel (voice pitches 75..400 Hz).\n    // Reject broad-band/percussive frames; retain soft consonants via timeline smoothing.\n    float best=0;\n    for(int lag=40;lag<=213;lag+=2) {\n        float cross=0,x2=0,y2=0;\n        for(int i=lag;i<count;++i) {\n            const float x=0.5f*(stereo[2*i]+stereo[2*i+1]);\n            const float y=0.5f*(stereo[2*(i-lag)]+stereo[2*(i-lag)+1]);\n            cross+=x*y; x2+=x*x; y2+=y*y;\n        }\n        best=std::max(best,cross/std::sqrt(x2*y2+1e-10f));\n    }\n    const float gate=std::clamp((best-0.25f)/0.55f,0.0f,1.0f);\n    const float rms=std::sqrt(2.0f*sum/(kFft*kHop*0.375f));\n    const float open=std::clamp((rms-0.003f)*7.0f,0.0f,1.0f)*gate;\n    // Gaussian formant templates, approximate vowel probabilities, not phoneme recognition.\n    constexpr float f1[]={750,300,350,500,500}, f2[]={1250,2300,850,1900,1000};\n    Frame weights{};\n    float total=0;\n    for(int v=0;v<5;++v) {\n        float a=0,b=0;\n        for(int i=12;i<225;++i) {\n            const float hz=float(i)*kSampleRate/kFft;\n            const float x=(hz-f1[v])/220.0f,y=(hz-f2[v])/350.0f;\n            a+=power[i]*std::exp(-0.5f*x*x);\n            b+=power[i]*std::exp(-0.5f*y*y);\n        }\n        weights[v]=std::sqrt((a+sum*0.003f)*(b+sum*0.003f));\n        total+=weights[v];\n    }\n    for(float& w:weights) w=w*open/std::max(total,1e-8f);\n    return weights;\n}\n} // namespace mmdx::vocal\n", encoding='utf-8')
replace("src/audio/AudioPlayer.h",
        "    static bool BuildWaveform(",
        "    static bool BuildVocalFeatures(const std::filesystem::path& path, std::vector<float>& out);\n    static bool BuildWaveform(")
replace("src/audio/AudioPlayer.cpp",
        "#include \"audio/AudioPlayer.h\"",
        "#include \"audio/AudioPlayer.h\"\n#include \"audio/VocalFeatures.h\"")
replace("src/audio/AudioPlayer.cpp",
        "bool AudioPlayer::IsLoaded() const",
        "bool AudioPlayer::BuildVocalFeatures(const std::filesystem::path& path, std::vector<float>& out) {\n    out.clear();\n    if(path.empty()) return false;\n    ma_decoder_config cfg=ma_decoder_config_init(ma_format_f32,2,vocal::kSampleRate);\n    ma_decoder dec{};\n    if(ma_decoder_init_file_w(path.c_str(),&cfg,&dec)!=MA_SUCCESS) return false;\n    struct Guard { ma_decoder* d; ~Guard(){ma_decoder_uninit(d);} } guard{&dec};\n    std::array<float,vocal::kHop*2> buf{};\n    for(;;) {\n        ma_uint64 got=0;\n        const ma_result rr=ma_decoder_read_pcm_frames(&dec,buf.data(),vocal::kHop,&got);\n        if(rr!=MA_SUCCESS && rr!=MA_AT_END) {out.clear();return false;}\n        if(got) {\n            const auto v=vocal::Analyze(buf.data(),int(got));\n            out.insert(out.end(),v.begin(),v.end());\n        }\n        if(rr==MA_AT_END || got==0 || got<vocal::kHop) break;\n    }\n    return !out.empty();\n}\n\nbool AudioPlayer::IsLoaded() const")
replace("src/anim/AutoFace.h",
        "#include \"audio/AudioPlayer.h\"",
        "#include \"audio/AudioPlayer.h\"\n#include \"audio/VocalFeatures.h\"")
replace("src/anim/AutoFace.h",
        "\"お\",\"オ\",\"oh\",\"o\"});",
        "\"お\",\"オ\",\"oh\",\"o\",\"い\",\"イ\",\"i\",\"ih\",\"う\",\"ウ\",\"u\",\"ou\",\"え\",\"エ\",\"e\",\"ee\",\"vrc.v_ih\",\"vrc.v_ou\",\"vrc.v_ee\",\"vrc.v_oh\"});")
replace("src/anim/AutoFace.h",
        "} // namespace mmdx::autoface",
        "inline void ApplyVocal(ModelInstance& inst,const BoundMotion* motion,float strength,\n                       const vocal::Frame& weights,bool manualMouth) {\n    if(manualMouth || HasAuthored(inst,motion,true)) return;\n    const auto& p=inst.Model();\n    int ids[]={Find(p,{\"あ\",\"ア\",\"a\",\"aa\",\"vrc.v_aa\",\"viseme_aa\"}),\n               Find(p,{\"い\",\"イ\",\"i\",\"ih\",\"vrc.v_ih\",\"viseme_ih\"}),\n               Find(p,{\"う\",\"ウ\",\"u\",\"ou\",\"vrc.v_ou\",\"viseme_ou\"}),\n               Find(p,{\"え\",\"エ\",\"e\",\"ee\",\"vrc.v_ee\",\"viseme_ee\"}),\n               Find(p,{\"お\",\"オ\",\"o\",\"oh\",\"vrc.v_oh\",\"viseme_oh\"})};\n    const int fallback=Mouth(p);\n    for(int& id:ids) if(id<0) id=fallback;\n    for(int i=0;i<5;++i) {\n        if(ids[i]<0) continue;\n        float w=weights[i];\n        for(int j=i+1;j<5;++j) if(ids[j]==ids[i]) {w+=weights[j];ids[j]=-1;}\n        if(w>0) inst.SetProceduralMorph(ids[i],std::clamp(w*strength,0.0f,1.0f));\n    }\n}\nclass VocalEnvelope {\n    std::filesystem::path path_,pending_;\n    std::future<std::vector<float>> future_;\n    std::vector<float> frames_;\n    bool running_=false;\n    void Collect(bool wait) {\n        if(!running_ || (!wait && future_.wait_for(std::chrono::seconds(0))!=std::future_status::ready)) return;\n        try {frames_=future_.get();} catch(...) {frames_.clear();}\n        path_=pending_; pending_.clear(); running_=false;\n        if(frames_.empty()) LOG_WARN(\"V14: vocal feature decode failed\");\n        else LOG_INFO(\"V14: vocal features ready (%zu frames)\",frames_.size()/5);\n    }\npublic:\n    vocal::Frame Sample(const std::filesystem::path& path,double sec,bool wait) {\n        Collect(wait);\n        if(path.empty()) return {};\n        if(path_!=path && !running_) {\n            pending_=path;\n            try {\n                future_=std::async(std::launch::async,[path] {\n                    std::vector<float> w;\n                    AudioPlayer::BuildVocalFeatures(path,w);\n                    return w;\n                });\n                running_=true;\n            } catch(...) {path_=path;frames_.clear();pending_.clear();}\n            Collect(wait);\n        }\n        vocal::Frame out{};\n        if(path_!=path || frames_.empty() || !std::isfinite(sec) || sec<0) return out;\n        const double pos=sec*vocal::kRate;\n        const size_t n=frames_.size()/5;\n        if(pos>=double(n)) return out;\n        const int64_t i=int64_t(pos);\n        const float frac=float(pos-double(i));\n        const auto get=[&](int64_t j,int v){return j>=0 && uint64_t(j)<n?frames_[size_t(j)*5+v]:0.0f;};\n        constexpr float kernel[]={1,2,3,2,1};\n        for(int v=0;v<5;++v)\n            for(int k=-2;k<=2;++k)\n                out[v]+=(get(i+k,v)*(1-frac)+get(i+k+1,v)*frac)*kernel[k+2]/9.0f;\n        return out;\n    }\n};\n} // namespace mmdx::autoface")
replace("src/app/App.h",
        "    autoface::AudioEnvelope faceEnvelope_;",
        "    autoface::AudioEnvelope faceEnvelope_;\n    autoface::VocalEnvelope vocalEnvelope_;")
replace("src/studio/StudioProject.h",
        "    float lipStrength = 1.0f;",
        "    bool vocalLipSync = false;\n    float lipStrength = 1.0f;")
# Two StudioDoc model structs contain the V9 settings.
p = root / "src/studio/StudioDoc.h"
s = p.read_bytes()
assert s.count(b"    float lipStrength = 1.0f;") == 2
p.write_bytes(s.replace(b"    float lipStrength = 1.0f;", b"    bool vocalLipSync = false;\n    float lipStrength = 1.0f;"))
replace("src/studio/StudioProject.cpp",
        "            if (m.autoBlink) jm[\"autoBlink\"] = true;",
        "            if (m.autoBlink) jm[\"autoBlink\"] = true;\n            if (m.vocalLipSync) jm[\"vocalLipSync\"] = true;")
replace("src/studio/StudioProject.cpp",
        "                pm.autoBlink = ReadBool(m, \"autoBlink\", false);",
        "                pm.autoBlink = ReadBool(m, \"autoBlink\", false);\n                pm.vocalLipSync = ReadBool(m, \"vocalLipSync\", false);")
replace("src/studio/StudioLoader.cpp",
        "            m.autoBlink = pm.autoBlink;",
        "            m.autoBlink = pm.autoBlink;\n            m.vocalLipSync = pm.vocalLipSync;")
replace("src/app/UiStudioProject.cpp",
        "        pm.autoBlink = m.autoBlink;",
        "        pm.autoBlink = m.autoBlink;\n        pm.vocalLipSync = m.vocalLipSync;")
replace("src/app/UiStudio.cpp",
        "        sm->autoBlink = m.autoBlink;",
        "        sm->autoBlink = m.autoBlink;\n        sm->vocalLipSync = m.vocalLipSync;")
replace("src/app/UiStudio.cpp",
        "const float env=m.autoLipSync && d.hasAudio",
        "const float env=m.autoLipSync && !m.vocalLipSync && d.hasAudio")
replace("src/app/UiStudio.cpp",
        "        autoface::Apply(inst,m.bound.get(),m.autoLipSync,m.autoBlink,m.lipStrength,env,t,m.uid,manualMouth,manualEye);",
        "        if (m.autoLipSync && m.vocalLipSync && d.hasAudio)\n            autoface::ApplyVocal(inst,m.bound.get(),m.lipStrength,\n                vocalEnvelope_.Sample(d.audioPath,t-d.audioOffset,offline_.mode!=OfflineMode::None),manualMouth);\n        autoface::Apply(inst,m.bound.get(),m.autoLipSync && !m.vocalLipSync,m.autoBlink,m.lipStrength,env,t,m.uid,manualMouth,manualEye);")
replace("src/app/UiStudio.cpp",
        "                if (m->autoLipSync) {\n                    changed |= SliderRow",
        "                if (m->autoLipSync) {\n                    changed |= Switch(\"##vocallipsync\",\"Vocal Focus / 5 vowels\",&m->vocalLipSync,\"Local center-channel and harmonic analysis; approximate, not AI stem separation.\");\n                    changed |= SliderRow")
replace("src/app/Settings.h",
        "    bool physics = true;",
        "    bool highPrecisionPhysics = false;\n    bool rasterHQShadows = false, rasterHQAA = false;\n    bool physics = true;")
replace("src/app/Settings.cpp",
        "        else if (key == \"physics\" && ParseBool(value, b)) physics = b;",
        "        else if (key == \"physics\" && ParseBool(value, b)) physics = b;")
replace("src/app/Settings.cpp",
        "    std::fprintf(f, \"physics=%d\\n\", physics ? 1 : 0);",
        "    std::fprintf(f, \"physics=%d\\n\", physics ? 1 : 0);\n    std::fprintf(f, \"highPrecisionPhysics=%d\\nrasterHQShadows=%d\\nrasterHQAA=%d\\n\",\n                 highPrecisionPhysics ? 1 : 0, rasterHQShadows ? 1 : 0, rasterHQAA ? 1 : 0);")
replace("src/anim/Physics.h",
        "    void Step(const std::vector<DirectX::XMFLOAT4X4>& boneWorld, float dt, int maxSubsteps = 10);",
        "    void Step(const std::vector<DirectX::XMFLOAT4X4>& boneWorld, float dt, int maxSubsteps = 10);\n    bool SetHighPrecision(bool enabled);")
replace("src/anim/Physics.cpp",
        "    btDiscreteDynamicsWorld world{&dispatcher, &broadphase, &solver, &config};",
        "    btDiscreteDynamicsWorld world{&dispatcher, &broadphase, &solver, &config};\n    const int baseIterations = world.getSolverInfo().m_numIterations;\n    bool highPrecision = false;\n    float Substep() const { return highPrecision ? kSubstep * 0.5f : kSubstep; }\n    int Substeps(int n) const { return highPrecision ? n * 2 : n; }")
replace("src/anim/Physics.cpp",
        "void PhysicsWorld::Reset(",
        "bool PhysicsWorld::SetHighPrecision(bool enabled) {\n    Impl& s=*impl_;\n    if(s.highPrecision==enabled) return false;\n    s.highPrecision=enabled;\n    s.world.getSolverInfo().m_numIterations=enabled?std::max(24,s.baseIterations):s.baseIterations;\n    return true;\n}\n\nvoid PhysicsWorld::Reset(")
replace("src/anim/Physics.cpp",
        "s.world.stepSimulation(1.0f / 60.0f, kMaxSubsteps, kSubstep);",
        "s.world.stepSimulation(1.0f / 60.0f, s.Substeps(kMaxSubsteps), s.Substep());")
replace("src/anim/Physics.cpp",
        "s.world.stepSimulation(dt, maxSubsteps, kSubstep);",
        "s.world.stepSimulation(dt, s.Substeps(maxSubsteps), s.Substep());")
replace("src/anim/ModelInstance.h",
        "    void SetPhysicsMaxSubsteps(int n)",
        "    void SetHighPrecisionPhysics(bool enabled);\n    void SetPhysicsMaxSubsteps(int n)")
replace("src/anim/ModelInstance.cpp",
        "void ModelInstance::SetGravity(",
        "void ModelInstance::SetHighPrecisionPhysics(bool enabled) {\n    if (physics_ && physics_->SetHighPrecision(enabled)) physicsResetPending_=true;\n}\n\nvoid ModelInstance::SetGravity(")
replace("src/app/UiStudio.cpp",
        "        inst.SetPhysicsMaxSubsteps(offline_.mode == OfflineMode::None ? 4 : 10);",
        "        inst.SetHighPrecisionPhysics(settings_.highPrecisionPhysics);\n        inst.SetPhysicsMaxSubsteps(offline_.mode == OfflineMode::None ? 4 : 10);")
replace("src/app/UiStudio.cpp",
        "            Switch(\"##physalways\", Tr(\"물리 항상 계산\"), &d.physicsAlways);",
        "            if (Switch(\"##hqphysics\",\"High precision physics (V14)\",&settings_.highPrecisionPhysics,\n                       \"240 Hz / 24 solver iterations; affects hair, clothing and other PMX rigid bodies. CPU cost increases.\")) {\n                d.physicsFrame=-1.0f;\n                settings_.Save(settingsPath_);\n            }\n            Switch(\"##physalways\", Tr(\"물리 항상 계산\"), &d.physicsAlways);")
replace("src/app/App.cpp",
        "    const int physicsMaxSubsteps =",
        "    const bool highPrecisionPhysics = settings_.highPrecisionPhysics && !benchMode;\n    const int physicsMaxSubsteps =")
replace("src/app/App.cpp",
        "                inst->SetPhysicsMaxSubsteps(physicsMaxSubsteps);",
        "                inst->SetHighPrecisionPhysics(highPrecisionPhysics);\n                inst->SetPhysicsMaxSubsteps(physicsMaxSubsteps);")
replace("src/app/App.cpp",
        "    ch.SetPhysicsMaxSubsteps(physicsMaxSubsteps);",
        "    ch.SetHighPrecisionPhysics(highPrecisionPhysics);\n    ch.SetPhysicsMaxSubsteps(physicsMaxSubsteps);")
replace("src/studio/PhysicsBake.h",
        "    PhysicsEnv env;",
        "    bool highPrecisionPhysics = false;\n    PhysicsEnv env;")
replace("src/studio/PhysicsBake.cpp",
        "    inst.EnablePhysics(true);",
        "    inst.EnablePhysics(true);\n    inst.SetHighPrecisionPhysics(options.highPrecisionPhysics);")
replace("src/app/UiStudioBake.cpp",
        "    o.env = d.physicsEnv;",
        "    o.highPrecisionPhysics = settings_.highPrecisionPhysics;\n    o.env = d.physicsEnv;")
replace("src/render/RenderTypes.h",
        "    uint32_t shadowMapSize = 2048;",
        "    bool rasterHQShadows = false, rasterHQAA = false;\n    uint32_t shadowMapSize = 2048;")
replace("src/app/App.cpp",
        "    rs.shadowMapSize = (uint32_t)settings_.shadowMapSize;",
        "    rs.shadowMapSize = (uint32_t)settings_.shadowMapSize;\n    rs.rasterHQShadows = settings_.rasterHQShadows;\n    rs.rasterHQAA = settings_.rasterHQAA;")
replace("src/render/Renderer.cpp",
        "    const uint64_t budgetLights = (uint64_t)kPointShadowFullResLights * (settings_.shadowMapSize >= 4096 ? 2 : 1);",
        "    const bool hqRaster = !offscreen && EffectivePath()==RenderPath::Raster && settings_.rasterHQShadows;\n    const uint64_t budgetLights = (uint64_t)kPointShadowFullResLights * ((settings_.shadowMapSize >= 4096 || hqRaster) ? 2 : 1);")
replace("src/render/Renderer.cpp",
        "    uint32_t msaa = (up || path == RenderPath::PathTraced) ? 1u : SupportedMsaa(*ctx_, settings_.msaaSamples);",
        "    const uint32_t requestedMsaa = path==RenderPath::Raster && settings_.rasterHQAA\n        ? std::max(4u,settings_.msaaSamples) : settings_.msaaSamples;\n    uint32_t msaa = (up || path == RenderPath::PathTraced) ? 1u : SupportedMsaa(*ctx_, requestedMsaa);")
replace("src/render/Renderer.cpp",
        "    EnsureShadowMap(settings_.shadowMapSize);\n    if (!targets_.colorMsaa) return;",
        "    const uint32_t shadowSize = path==RenderPath::Raster && settings_.shadows && settings_.rasterHQShadows\n        ? std::max(4096u,settings_.shadowMapSize) : settings_.shadowMapSize;\n    EnsureShadowMap(shadowSize);\n    if (!targets_.colorMsaa) return;")
replace("src/app/UiStudioRender.cpp",
        "        changed |= Switch(\"##ssao\", Tr(\"앰비언트 오클루전\"), &settings_.ssao);",
        "        changed |= Switch(\"##v14shadow\",\"High quality raster lighting\",&settings_.rasterHQShadows,\n                          \"4096 shadow cascades, 1024 spot maps and larger point shadow budget. Raster only; more VRAM.\");\n        changed |= Switch(\"##v14aa\",\"High quality raster edges\",&settings_.rasterHQAA,\n                          \"At least 4x MSAA if supported; ignored with an active upscaler and in RT/PT.\");\n        changed |= Switch(\"##ssao\", Tr(\"앰비언트 오클루전\"), &settings_.ssao);")
replace("src/anim/AutoFace.h", "\"vrc.v_oh\",\"viseme_aa\"});", "\"vrc.v_oh\",\"viseme_aa\",\"viseme_ih\",\"viseme_ou\",\"viseme_ee\",\"viseme_oh\"});")
(root / "tools/arc_v14_vocal_test.cpp").write_text("#include \"audio/VocalFeatures.h\"\n#include <iostream>\n#include <numeric>\nusing namespace mmdx::vocal;\nfloat Sum(const Frame& f) {return std::accumulate(f.begin(),f.end(),0.0f);}\nint main() {\n    std::array<float,kHop*2> b{};\n    if(Sum(Analyze(b.data(),kHop))!=0) return 1;\n    for(int i=0;i<kHop;++i) {\n        float t=6.28318530718f*160.0f*i/kSampleRate;\n        float x=0.16f*std::sin(t)+0.13f*std::sin(4*t)+0.1f*std::sin(8*t);\n        b[2*i]=x; b[2*i+1]=-x;\n    }\n    if(Sum(Analyze(b.data(),kHop))>1e-5f) return 2;\n    for(int i=0;i<kHop;++i) b[2*i+1]=b[2*i];\n    const Frame f=Analyze(b.data(),kHop);\n    const float energy=Sum(f);\n    if(!(energy>0.1f && energy<=1.0001f)) return 3;\n    for(float x:f) if(!std::isfinite(x)||x<0||x>1) return 4;\n    if(f!=Analyze(b.data(),kHop)) return 5;\n    std::cout<<\"V14 vocal test: silence, side rejection, centered harmonics, bounds, deterministic OK\\n\";\n}\n", encoding='utf-8')
replace("src/anim/AutoFace.h", "\"vrc.v_oh\"});", "\"vrc.v_oh\",\"viseme_ih\",\"viseme_ou\",\"viseme_ee\",\"viseme_oh\"});")

# V15: opt-in original scene ray tracing on Intel, with conservative DXC and crash recovery.
(root / "src/render/ArcCompat.h").write_text("#pragma once\n#include <windows.h>\n#include <atomic>\n#include <filesystem>\n\nnamespace mmdx::arc_compat {\ninline std::atomic<bool> intelAdapter{false};\ninline std::atomic<int> sceneMode{1};\ninline std::atomic<int> originalOpt{0};\ninline std::atomic<bool> explicitOpt{false};\ninline std::atomic<bool> forceHybrid{false}, rejectedOriginal{false}, originalReady{false};\n// Configuration and marker ownership are on the app's main thread. The\n// renderer reads the mode and can request fallback from its pipeline worker.\ninline HANDLE originalMarker = INVALID_HANDLE_VALUE;\nenum class StartResult { Compatible, Original, Recovered, Unavailable };\n\ninline int EnvDigit(const char* key, int lo, int hi, int fallback) {\n    char value[8] = {};\n    if (GetEnvironmentVariableA(key, value, sizeof(value)) == 1 &&\n        value[0] >= '0'+lo && value[0] <= '0'+hi) return value[0]-'0';\n    return fallback;\n}\ninline bool SceneRtEnabled() {\n    return intelAdapter.load() && !forceHybrid.load() &&\n           EnvDigit(\"MMDX12_ARC_FULL_SHADOWS\", 0, 1, 1) != 0;\n}\ninline int SceneMode() { return sceneMode.load(); }\ninline int OriginalOpt() { return originalOpt.load(); }\ninline bool TryAlternateOriginal() {\n    if (SceneMode()!=4 || explicitOpt.load()) return false;\n    int expected=0;\n    return originalOpt.compare_exchange_strong(expected,1);\n}\ninline void RejectOriginal() {\n    sceneMode.store(1);\n    rejectedOriginal.store(true);\n}\ninline bool TakeOriginalRejected() { return rejectedOriginal.exchange(false); }\ninline void ForceHybrid() { forceHybrid.store(true); }\n\n// Delete only a file we own exclusively. Setting disposition before closing\n// prevents a second process acquiring the marker between close and deletion.\n// If deletion fails, retaining a stale marker is deliberately conservative.\ninline bool RemoveOwnedMarker(HANDLE h) {\n    FILE_DISPOSITION_INFO info{};\n    info.DeleteFile=TRUE;\n    const bool removed=SetFileInformationByHandle(h,FileDispositionInfo,&info,sizeof(info))!=FALSE;\n    CloseHandle(h);\n    return removed;\n}\ninline StartResult ConfigureSession(bool requested, const std::filesystem::path& marker) {\n    if (originalMarker!=INVALID_HANDLE_VALUE) return StartResult::Unavailable;\n    sceneMode.store(1);\n    forceHybrid.store(false);\n    rejectedOriginal.store(false);\n    originalReady.store(false);\n    const int overrideMode=EnvDigit(\"MMDX12_ARC_RT_MODE\",1,4,0);\n    const int selected=overrideMode ? overrideMode : requested ? 4 : 1;\n    if (!SceneRtEnabled()) return StartResult::Compatible;\n    if (selected!=4) {\n        sceneMode.store(selected);\n        return StartResult::Compatible;\n    }\n    // OPEN_ALWAYS atomically distinguishes a fresh marker from a previously\n    // abandoned marker. Sharing is denied for the entire original RT session.\n    HANDLE h=CreateFileW(marker.c_str(),GENERIC_READ|GENERIC_WRITE|DELETE,0,\n                          nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);\n    const DWORD result=GetLastError();\n    if (h==INVALID_HANDLE_VALUE) return StartResult::Unavailable;\n    if (result==ERROR_ALREADY_EXISTS) {\n        RemoveOwnedMarker(h);\n        return StartResult::Recovered;\n    }\n    originalMarker=h;\n    const int opt=EnvDigit(\"MMDX12_ARC_DXC_OPT\",0,3,-1);\n    explicitOpt.store(opt>=0);\n    originalOpt.store(opt>=0 ? opt : 0);\n    sceneMode.store(4);\n    return StartResult::Original;\n}\ninline void EndOriginalSession() {\n    if (originalMarker==INVALID_HANDLE_VALUE) return;\n    RemoveOwnedMarker(originalMarker);\n    originalMarker=INVALID_HANDLE_VALUE;\n}\n} // namespace mmdx::arc_compat\n", encoding="utf-8")
replace("src/render/ShaderCompiler.cpp",
        "    char opt[8] = {};",
        "    // V15: original scene RT has its own compiler/cache variant. No HLSL\n    // algorithm is changed by this define.\n    for (const auto& d : defines)\n        if (d.first == \"ARC_RT_ORIGINAL_OPT\" && d.second.size()==1 &&\n            d.second[0]>='0' && d.second[0]<='3') return d.second[0]-'0';\n    char opt[8] = {};")
replace("src/render/ShaderCompiler.cpp",
        "            char mode[8] = {};\n            const DWORD len = GetEnvironmentVariableA(\"MMDX12_ARC_RT_MODE\", mode, sizeof(mode));\n            const char m = len == 1 && mode[0] >= '1' && mode[0] <= '4' ? mode[0] : '1';\n            ShaderDefines adjusted = defines;",
        "            const char m = static_cast<char>('0'+arc_compat::SceneMode());\n            ShaderDefines adjusted = defines;\n            if (m == '4') adjusted.push_back({\"ARC_RT_ORIGINAL_OPT\", std::to_string(arc_compat::OriginalOpt())});")
replace("src/render/Passes.cpp",
        "    if (RtPipelinesSupported(ctx) && !ArcSkipSceneRtShadows(ctx)) {\n        const ShaderDefines rtDefines = {{\"RT_SHADOWS\", \"1\"}};",
        "    if (RtPipelinesSupported(ctx) && !ArcSkipSceneRtShadows(ctx)) {\n      for (;;) {\n        psoCullBackRt_.Reset();\n        psoNoCullRt_.Reset();\n        psoFloorRt_.Reset();\n        psoAddBackRt_.Reset();\n        psoAddNoCullRt_.Reset();\n        psoNdBackRt_.Reset();\n        psoNdNoCullRt_.Reset();\n        vsRt_.Reset();\n        const ShaderDefines rtDefines = {{\"RT_SHADOWS\", \"1\"}};")
replace("src/render/Passes.cpp",
        "        if (!psoCullBackRt_ || !psoNoCullRt_ || !psoFloorRt_)\n            LOG_WARN(\"ScenePass: ray-traced shadow pipelines unavailable\");\n    }",
        "        if (psoCullBackRt_ && psoNoCullRt_ && psoFloorRt_ &&\n            psoAddBackRt_ && psoAddNoCullRt_ && psoNdBackRt_ && psoNdNoCullRt_) {\n            if (ctx.Caps().vendorId==0x8086) {\n                if (arc_compat::SceneMode()==4) {\n                    arc_compat::originalReady.store(true);\n                    LOG_INFO(\"ARC FIX V15: original scene RT ready (DXC O%d)\",arc_compat::OriginalOpt());\n                } else LOG_INFO(\"ARC FIX V15: compatible scene RT mode %d ready\",arc_compat::SceneMode());\n            }\n            break;\n        }\n        LOG_WARN(\"ScenePass: ray-traced shadow pipelines unavailable\");\n        if (ctx.Caps().vendorId!=0x8086) break; // upstream behavior on other GPUs\n        if (FAILED(device->GetDeviceRemovedReason())) {\n            LOG_ERROR(\"ARC FIX V15: device removed; restart required\");\n            return false; // original marker intentionally survives failed startup\n        }\n        if (arc_compat::SceneMode()==4 && arc_compat::originalReady.load()) {\n            // Another renderer/previous target configuration already owns original\n            // PSOs. Do not mix those with compatible PSOs: switch all scene draws\n            // to hybrid until restart.\n            arc_compat::RejectOriginal();\n            arc_compat::ForceHybrid();\n            LOG_WARN(\"ARC FIX V15: original RT rebuild failed; global hybrid fallback\");\n            break;\n        }\n        if (arc_compat::SceneMode()==4) {\n            if (arc_compat::TryAlternateOriginal()) {\n                LOG_WARN(\"ARC FIX V15: original RT O0 failed; trying O1\");\n                continue;\n            }\n            arc_compat::RejectOriginal();\n            LOG_WARN(\"ARC FIX V15: original RT rejected; trying compatible scene RT\");\n            continue;\n        }\n        // Compatible PSOs also failed. Keep the initialized raster scene PSOs\n        // and enable the raster shadow map for the hybrid RT path.\n        vsRt_.Reset();\n        psoCullBackRt_.Reset(); psoNoCullRt_.Reset(); psoFloorRt_.Reset();\n        psoAddBackRt_.Reset(); psoAddNoCullRt_.Reset();\n        psoNdBackRt_.Reset(); psoNdNoCullRt_.Reset();\n        arc_compat::ForceHybrid();\n        LOG_WARN(\"ARC FIX V15: using raster scene shadows + compute DXR\");\n        break;\n      }\n    }")
replace("src/app/Settings.h",
        "    bool highPrecisionPhysics = false;",
        "    bool highPrecisionPhysics = false;\n    bool arcOriginalRt = false;")
replace("src/app/Settings.cpp",
        "        if (key == \"rasterHQAA\") { if (ParseBool(value, b)) rasterHQAA = b; continue; }",
        "        if (key == \"rasterHQAA\") { if (ParseBool(value, b)) rasterHQAA = b; continue; }\n        if (key == \"arcOriginalRt\") { if (ParseBool(value, b)) arcOriginalRt = b; continue; }")
replace("src/app/Settings.cpp",
        "    std::fprintf(f, \"highPrecisionPhysics=%d\\nrasterHQShadows=%d\\nrasterHQAA=%d\\n\",",
        "    std::fprintf(f, \"arcOriginalRt=%d\\n\", arcOriginalRt ? 1 : 0);\n    std::fprintf(f, \"highPrecisionPhysics=%d\\nrasterHQShadows=%d\\nrasterHQAA=%d\\n\",")
replace("src/app/App.cpp",
        "#include \"render/MmeSemantics.h\"",
        "#include \"render/MmeSemantics.h\"\n#include \"render/ArcCompat.h\"")
replace("src/app/App.cpp",
        "    startupPhase(\"device\");",
        "    startupPhase(\"device\");\n\n    // Persist only the failed opt-in, not temporary command-line overrides.\n    const auto disableArcOriginal = [&] {\n        settings_.arcOriginalRt = false;\n        if (!settings_.readOnly && persisted.arcOriginalRt) {\n            AppSettings safe = persisted;\n            safe.arcOriginalRt = false;\n            if (!safe.Save(settingsPath_)) LOG_WARN(\"ARC FIX V15: could not save safe RT setting\");\n        }\n    };\n    if (ctx_.Caps().vendorId==0x8086 &&\n        ctx_.Caps().raytracingTier!=D3D12_RAYTRACING_TIER_NOT_SUPPORTED) {\n        const auto start=arc_compat::ConfigureSession(settings_.arcOriginalRt,\n                              settingsPath_.parent_path()/L\"arc-original-rt.pending\");\n        if (start==arc_compat::StartResult::Recovered || start==arc_compat::StartResult::Unavailable) {\n            disableArcOriginal();\n            pendingGuardToast_ = start==arc_compat::StartResult::Recovered\n                ? \"Original Arc RT: unclean exit detected; compatible RT restored.\"\n                : \"Original Arc RT: safety marker busy or unavailable; compatible RT restored.\";\n            LOG_WARN(\"ARC FIX V15: %s\",pendingGuardToast_.c_str());\n        }\n        LOG_INFO(\"ARC FIX V15: Arc scene RT mode %d (enabled=%d)\",arc_compat::SceneMode(),\n                 arc_compat::SceneRtEnabled()?1:0);\n    }")
replace("src/app/App.cpp",
        "    {  // a resize during loading was deferred",
        "    if (arc_compat::TakeOriginalRejected()) {\n        disableArcOriginal();\n        pendingGuardToast_ = \"Original Arc RT did not initialize; fallback active.\";\n        LOG_WARN(\"ARC FIX V15: %s\",pendingGuardToast_.c_str());\n    }\n    {  // a resize during loading was deferred")
replace("src/app/App.cpp",
        "    settings_.Save(settingsPath_);\n\n    ctx_.Shutdown();",
        "    if (arc_compat::TakeOriginalRejected()) settings_.arcOriginalRt=false;\n    settings_.Save(settingsPath_);\n\n    const bool lostArcDevice = ctx_.DeviceLost() ||\n        (ctx_.Device() && FAILED(ctx_.Device()->GetDeviceRemovedReason()));\n    ctx_.Shutdown();\n    if (!lostArcDevice) arc_compat::EndOriginalSession();\n    else LOG_WARN(\"ARC FIX V15: GPU lost; preserving any original RT crash marker\");")
replace("src/app/UiStudioRender.cpp",
        "#include \"app/App.h\"",
        "#include \"app/App.h\"\n#include \"render/ArcCompat.h\"")
replace("src/app/UiStudioRender.cpp",
        "        changed |= Switch(\"##v14shadow\",\"High quality raster lighting\",&settings_.rasterHQShadows,",
        "        if (ctx_.Caps().vendorId==0x8086 &&\n            ctx_.Caps().raytracingTier!=D3D12_RAYTRACING_TIER_NOT_SUPPORTED) {\n            changed |= Switch(\"##arcOriginalRt\",\"Original RT (experimental)\",&settings_.arcOriginalRt,\n                              \"Full tinted ray shadows and hit-radiance glass. Restart to apply. Crash guard restores compatible RT.\");\n            const int mode=arc_compat::SceneMode();\n            const bool native=arc_compat::SceneRtEnabled();\n            if (!native) ImGui::TextWrapped(\"Arc RT: hybrid (raster shadows + compute DXR)\");\n            else if (mode==4) ImGui::TextWrapped(\"Arc RT: original / DXC O%d\",arc_compat::OriginalOpt());\n            else ImGui::TextWrapped(\"Arc RT: compatible (mode %d)\",mode);\n            if (settings_.arcOriginalRt != (native && mode==4))\n                ImGui::TextWrapped(\"Restart MMDX12 to apply the requested RT mode.\");\n        }\n        changed |= Switch(\"##v14shadow\",\"High quality raster lighting\",&settings_.rasterHQShadows,")
replace("src/render/Passes.cpp",
        "    const bool rt = pc.path == RenderPath::RayTraced && pc.rt && psoCullBackRt_;",
        "    const bool rt = pc.path == RenderPath::RayTraced && pc.rt && psoCullBackRt_ && !ArcSkipSceneRtShadows(pc.ctx);")
replace("src/render/Passes.cpp",
        "    if (vsRt_) {\n        const ShaderDefines rtIdDefines",
        "    if (vsRt_ && !ArcSkipSceneRtShadows(ctx)) {\n        const ShaderDefines rtIdDefines")
(root / "tools/arc_v15_rt_guard_test.cpp").write_text("#include \"render/ArcCompat.h\"\n#include <iostream>\n#include <string>\nusing namespace mmdx::arc_compat;\nint main() {\n    SetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\",nullptr);\n    SetEnvironmentVariableA(\"MMDX12_ARC_RT_MODE\",nullptr);\n    SetEnvironmentVariableA(\"MMDX12_ARC_DXC_OPT\",nullptr);\n    auto marker=std::filesystem::temp_directory_path() /\n        (L\"mmdx12-v15-test-\"+std::to_wstring(GetCurrentProcessId())+L\".pending\");\n    std::filesystem::remove(marker);\n    intelAdapter.store(true);\n    if(ConfigureSession(false,marker)!=StartResult::Compatible || SceneMode()!=1 ||\n       std::filesystem::exists(marker)) return 1;\n    if(ConfigureSession(true,marker)!=StartResult::Original || SceneMode()!=4 ||\n       OriginalOpt()!=0 || !std::filesystem::exists(marker)) return 2;\n    HANDLE other=CreateFileW(marker.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,\n                            FILE_ATTRIBUTE_NORMAL,nullptr);\n    if(other!=INVALID_HANDLE_VALUE) {CloseHandle(other); return 3;}\n    if(!TryAlternateOriginal() || OriginalOpt()!=1 || TryAlternateOriginal()) return 4;\n    RejectOriginal();\n    if(SceneMode()!=1 || !TakeOriginalRejected() || TakeOriginalRejected()) return 5;\n    ForceHybrid();\n    if(SceneRtEnabled()) return 6;\n    EndOriginalSession();\n    if(std::filesystem::exists(marker)) return 7;\n    // Simulate process termination: the OS closes the handle, but not the file.\n    if(ConfigureSession(true,marker)!=StartResult::Original) return 8;\n    CloseHandle(originalMarker);\n    originalMarker=INVALID_HANDLE_VALUE;\n    if(ConfigureSession(true,marker)!=StartResult::Recovered || SceneMode()!=1 ||\n       std::filesystem::exists(marker)) return 9;\n    SetEnvironmentVariableA(\"MMDX12_ARC_RT_MODE\",\"4\");\n    SetEnvironmentVariableA(\"MMDX12_ARC_DXC_OPT\",\"2\");\n    if(ConfigureSession(false,marker)!=StartResult::Original || OriginalOpt()!=2 ||\n       TryAlternateOriginal()) return 10;\n    EndOriginalSession();\n    SetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\",\"0\");\n    if(ConfigureSession(true,marker)!=StartResult::Compatible || SceneRtEnabled() ||\n       std::filesystem::exists(marker)) return 11;\n    intelAdapter.store(false);\n    SetEnvironmentVariableA(\"MMDX12_ARC_FULL_SHADOWS\",nullptr);\n    if(ConfigureSession(true,marker)!=StartResult::Compatible || SceneRtEnabled()) return 12;\n    std::cout<<\"V15 guard: opt-in, exclusive marker, retry, fallback, clean exit, recovery and overrides OK\\n\";\n}\n", encoding="utf-8")

# V16.2: make the experimental original-RT opt-in crash-safe across process exits.
# Persist a compatible default before attempting risky GPU startup; re-enable only
# on a clean exit with a healthy device. Crashes can no longer leave the setting on.
replace("src/app/App.cpp",
        "        const auto start=arc_compat::ConfigureSession(settings_.arcOriginalRt,",
        """        // V16.2: keep original RT enabled in memory for this run but persist a
        // safe fallback before DXR pipeline construction. A process crash cannot
        // re-arm the experimental mode on the next launch.
        if (settings_.arcOriginalRt && !settings_.readOnly) {
            AppSettings safe = persisted;
            safe.arcOriginalRt = false;
            if (!safe.Save(settingsPath_))
                LOG_WARN("ARC FIX V16.2: could not persist safe RT startup fallback");
        }
        const auto start=arc_compat::ConfigureSession(settings_.arcOriginalRt,""")
replace("src/app/App.cpp",
        "    if (arc_compat::TakeOriginalRejected()) settings_.arcOriginalRt=false;\n    settings_.Save(settingsPath_);",
        """    if (arc_compat::TakeOriginalRejected()) settings_.arcOriginalRt=false;
    // Keep original RT off after a recoverable device loss as well.
    if (settings_.arcOriginalRt &&
        (ctx_.DeviceLost() || (ctx_.Device() && FAILED(ctx_.Device()->GetDeviceRemovedReason()))))
        settings_.arcOriginalRt=false;
    // A clean shutdown restores the user's preference; failed/crashed startups
    // have already persisted the safe default before loading GPU pipelines.
    settings_.Save(settingsPath_);""")


# V17.1: improve opt-in high precision PMX physics without changing model data.
# Preserve the original Bullet settings in Standard mode.
replace("src/anim/Physics.cpp",
        "    const int baseIterations = world.getSolverInfo().m_numIterations;",
        """    const int baseIterations = world.getSolverInfo().m_numIterations;
    const bool baseSplitImpulse = world.getSolverInfo().m_splitImpulse;
    const btScalar baseSplitThreshold = world.getSolverInfo().m_splitImpulsePenetrationThreshold;""")
replace("src/anim/Physics.cpp",
        "    s.world.getSolverInfo().m_numIterations=enabled?std::max(24,s.baseIterations):s.baseIterations;",
        """    auto& solverInfo = s.world.getSolverInfo();
    solverInfo.m_numIterations = enabled ? std::max(40, s.baseIterations) : s.baseIterations;
    // Resolve penetration separately from velocity impulses to reduce collision-induced jitter.
    solverInfo.m_splitImpulse = enabled ? true : s.baseSplitImpulse;
    solverInfo.m_splitImpulsePenetrationThreshold = enabled ? btScalar(-0.02) : s.baseSplitThreshold;""")
replace("src/anim/Physics.cpp",
        "        if (b.mode != 0) b.motion->setWorldTransform(t);",
        """        if (b.mode != 0) b.motion->setWorldTransform(t);
        if (s.highPrecision) {
            // Clear stale contacts after a seek or a teleport before settling the new pose.
            if (auto* proxy = b.rb->getBroadphaseHandle())
                s.broadphase.getOverlappingPairCache()->cleanProxyFromPairs(proxy, &s.dispatcher);
            s.world.updateSingleAabb(b.rb.get());
        }""")
replace("src/app/UiStudio.cpp",
        "240 Hz / 24 solver iterations; affects hair, clothing and other PMX rigid bodies. CPU cost increases.",
        "240 Hz / 40 solver iterations, split-impulse contact correction and improved seek reset. Affects PMX hair, clothing and body physics; higher CPU cost.")
replace("src/app/UiStudio.cpp",
        "High precision physics (V14)",
        "High precision physics (V17)")


# V17.2a: opt-in raster quality improvements; preserve the upscaler's single-sample input.
replace("src/render/Renderer.cpp",
        "        ? std::max(4u,settings_.msaaSamples) : settings_.msaaSamples;",
        "        ? std::max(8u,settings_.msaaSamples) : settings_.msaaSamples;")
replace("src/render/Renderer.cpp",
        "    const bool hqRaster = !offscreen && EffectivePath()==RenderPath::Raster && settings_.rasterHQShadows;",
        "    const bool hqRaster = EffectivePath()==RenderPath::Raster && settings_.rasterHQShadows;")
replace("src/app/UiStudioRender.cpp",
        "At least 4x MSAA if supported; ignored with an active upscaler and in RT/PT.",
        "Requests 8x MSAA with hardware capability fallback; disabled with active upscaling and in RT/PT.")


# V17.2b: improve the existing screen-space AO estimator and edge-aware filtering.
# No change to ray-traced AO or the upscaler resource contract.
replace("shaders/ssao.hlsl",
        "float3 T = normalize(rnd - N * dot(rnd, N));",
        """float3 tangent = rnd - N * dot(rnd, N);
    if (dot(tangent, tangent) < 1e-5)
        tangent = cross(N, abs(N.z) < 0.9 ? float3(0,0,1) : float3(0,1,0));
    float3 T = normalize(tangent);""")
replace("shaders/ssao.hlsl",
        "    float occlusion = 0;\n    const int count = 16;",
        "    float occlusion = 0;\n    float validWeight = 0;\n    const int count = 16;")
replace("shaders/ssao.hlsl",
        """        float sz = LinearZ(sd);
        float range = smoothstep(0.0, 1.0, radius / max(abs(P.z - sz), 1e-3));
        occlusion += (sz <= sp.z - 0.02 * P.z * 0.01 - 0.03 ? 1.0 : 0.0) * range;
    }
    float ao = 1.0 - occlusion / count;""",
        """        validWeight += 1.0;
        if (sd >= 1.0) continue;
        float3 Q = ViewPosFromDepth(suv, sd);
        float3 delta = Q - P;
        float dist = length(delta);
        float range = saturate(1.0 - dist / max(radius, 1e-3));
        float horizon = saturate(dot(N, delta / max(dist, 1e-4)) - 0.05);
        occlusion += (Q.z <= sp.z - 0.03 ? 1.0 : 0.0) * range * horizon;
    }
    float ao = 1.0 - occlusion / max(validWeight, 1.0);""")


# V17.3: optional ACES-inspired filmic curve (SDR output).
replace("shaders/post.hlsl", "float3 PbrNeutral(float3 color) {", """float3 ArcFilmic(float3 x) {
    return saturate((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14));
}
float3 PbrNeutral(float3 color) {""")
replace("shaders/post.hlsl", "    c = PbrNeutral(c);",
        "    c = gP3.y > 0.5 ? ArcFilmic(c) : PbrNeutral(c);")
replace("src/render/RenderTypes.h", "    uint32_t shadowMapSize = 2048;",
        "    bool arcFilmic = false;\n    uint32_t shadowMapSize = 2048;")
replace("src/app/Settings.h", "    bool physics = true;",
        "    bool arcFilmic = false;\n    bool physics = true;")
replace("src/app/Settings.cpp", '        if (key == "libraryPath") libraryPath = value;',
        '        if (key == "arcFilmic") { if (ParseBool(value, b)) arcFilmic = b; continue; }\n        if (key == "libraryPath") libraryPath = value;')
replace("src/app/Settings.cpp", '    std::fprintf(f, "arcOriginalRt=%d\\n", arcOriginalRt ? 1 : 0);',
        '    std::fprintf(f, "arcFilmic=%d\\n", arcFilmic ? 1 : 0);\n    std::fprintf(f, "arcOriginalRt=%d\\n", arcOriginalRt ? 1 : 0);')
replace("src/app/App.cpp", "    rs.rasterHQAA = settings_.rasterHQAA;",
        "    rs.rasterHQAA = settings_.rasterHQAA;\n    rs.arcFilmic = settings_.arcFilmic;")
replace("src/render/Passes.cpp",
        "s.bloomThreshold, std::clamp(s.bloomIntensity, 0.0f, 1.0f), 0, 0, 0};",
        "s.bloomThreshold, std::clamp(s.bloomIntensity, 0.0f, 1.0f), s.arcFilmic ? 1.0f : 0.0f, 0, 0};")
replace("src/app/UiStudioRender.cpp",
        '        changed |= Switch("##ssao", Tr("앰비언트 오클루전"), &settings_.ssao);',
        '        changed |= Switch("##arcfilmic","Filmic tone mapping (V17.3)",&settings_.arcFilmic,"ACES-inspired SDR curve; off restores PBR Neutral.");\n        changed |= Switch("##ssao", Tr("앰비언트 오클루전"), &settings_.ssao);')


# V17.4: separate dockable Arc Enhanced panel.
replace("src/app/UiStudio.cpp",
        '    panel(Tr("효과"), "studio_effects", true, true, [&](float x0, float y0, float x1, float y1) { DrawStudioEffectsPanel(x0, y0, x1, y1); });',
        '''    panel(Tr("효과"), "studio_effects", true, true, [&](float x0, float y0, float x1, float y1) { DrawStudioEffectsPanel(x0, y0, x1, y1); });
    panel("Arc Enhanced", "studio_arc_enhanced", true, true, [&](float x0, float y0, float x1, float y1) {
        ImGui::SetCursorScreenPos(ImVec2(x0, y0));
        ImGui::BeginChild("##arc_enhanced_content", ImVec2(x1-x0, y1-y0));
        bool changed = false;
        ImGui::TextUnformatted("Graphics");
        changed |= ImGui::Checkbox("High quality raster lighting", &settings_.rasterHQShadows);
        changed |= ImGui::Checkbox("High quality raster edges", &settings_.rasterHQAA);
        changed |= ImGui::Checkbox("Filmic tone mapping", &settings_.arcFilmic);
        ImGui::Separator();
        ImGui::TextUnformatted("Ray tracing");
        changed |= ImGui::Checkbox("Original RT (experimental; restart)", &settings_.arcOriginalRt);
        if (changed) settings_.Save(settingsPath_);
        ImGui::EndChild();
    });''')


# V17.4: Arc Enhanced ribbon access, independent horizon-based GTAO, presets and no duplicate Arc switches.
# Remove opt-in Arc-only switches from the stock effects panel (stock SSAO master toggle remains).
replace("src/app/UiStudioRender.cpp",
        '''        changed |= Switch("##arcOriginalRt","Original RT (experimental)",&settings_.arcOriginalRt,
                              "Full tinted ray shadows and hit-radiance glass. Restart to apply. Crash guard restores compatible RT.");''',
        '''        // Arc Original RT is managed in Arc Enhanced (Render ribbon).''')
replace("src/app/UiStudioRender.cpp",
        '''        changed |= Switch("##v14shadow","High quality raster lighting",&settings_.rasterHQShadows,
                          "4096 shadow cascades, 1024 spot maps and larger point shadow budget. Raster only; more VRAM.");
        changed |= Switch("##v14aa","High quality raster edges",&settings_.rasterHQAA,
                          "Requests 8x MSAA with hardware capability fallback; disabled with active upscaling and in RT/PT.");''',
        '''        // Arc raster quality options moved to Arc Enhanced.''')
replace("src/app/UiStudioRender.cpp",
        '''        changed |= Switch("##arcfilmic","Filmic tone mapping (V17.3)",&settings_.arcFilmic,"ACES-inspired SDR curve; off restores PBR Neutral.");''',
        '''        // Arc filmic control moved to Arc Enhanced.''')
replace("src/app/UiStudio.cpp",
        '''            if (Switch("##hqphysics","High precision physics (V17)",&settings_.highPrecisionPhysics,
                       "240 Hz / 40 solver iterations, split-impulse contact correction and improved seek reset. Affects PMX hair, clothing and body physics; higher CPU cost.")) {
                d.physicsFrame=-1.0f;
                settings_.Save(settingsPath_);
            }''',
        '''            // Arc physics quality options moved to Arc Enhanced.''')
replace("src/app/UiStudioRibbon.cpp",
        '''        group(Tr("효과"), [&] {''',
        '''        group("Arc Enhanced", [&] {
            if (RibbonButton("##rbarcenhanced", icon::Sparkle, "Arc Enhanced",
                             "Advanced Arc graphics, ambient occlusion and physics presets"))
                ImGui::SetWindowFocus("###studio_arc_enhanced");
        });
        group(Tr("효과"), [&] {''')
replace("src/app/Settings.h",
        "    bool arcFilmic = false;",
        "    bool arcFilmic = false;\n    bool arcGtao = false;\n    int arcPhysicsPreset = 0;")


# V17.4 AO: GTAO mode is explicitly opt-in. The original SSAO shader remains the fallback;
# RT AO follows the pre-existing RTAO / temporal path and is not changed.
replace("src/render/RenderTypes.h",
        "    bool arcFilmic = false;",
        "    bool arcFilmic = false;\n    bool arcGtao = false;")
replace("src/app/Settings.cpp",
        '        if (key == "arcFilmic") { if (ParseBool(value, b)) arcFilmic = b; continue; }',
        '        if (key == "arcFilmic") { if (ParseBool(value, b)) arcFilmic = b; continue; }\n        if (key == "arcGtao") { if (ParseBool(value, b)) arcGtao = b; continue; }\n        if (key == "arcPhysicsPreset") { if (ParseInt(value, i)) arcPhysicsPreset = std::clamp(i, 0, 3); continue; }')
replace("src/app/Settings.cpp",
        '    std::fprintf(f, "arcFilmic=%d\\n", arcFilmic ? 1 : 0);',
        '    std::fprintf(f, "arcFilmic=%d\\narcGtao=%d\\narcPhysicsPreset=%d\\n", arcFilmic ? 1 : 0, arcGtao ? 1 : 0, arcPhysicsPreset);')
replace("src/app/App.cpp",
        "    rs.arcFilmic = settings_.arcFilmic;",
        "    rs.arcFilmic = settings_.arcFilmic;\n    rs.arcGtao = settings_.arcGtao;")
replace("src/render/Passes.cpp",
        "const float c0[4] = {pc.settings.ssaoRadius, 16.0f, 1.0f / t.width, 1.0f / t.height};",
        "const float c0[4] = {pc.settings.ssaoRadius, pc.settings.arcGtao ? -16.0f : 16.0f, 1.0f / t.width, 1.0f / t.height};")
replace("shaders/ssao.hlsl",
        "    float radius = gP0.x;",
        """    float radius = gP0.x;
    // Horizon-based directional GTAO, reconstructed from depth/normal in view space.
    // 8 azimuthal slices, 6 depth steps per direction; distance-weighted horizon integral.
    if (gP0.y < 0.0) {
        const int directions = 8;
        const int steps = 6;
        float rotation = Ign(i.pos.xy + gFrameIndex * 1.73) * 6.28318530718;
        // Project a view-space radius to pixel space; cap to avoid pathological far plane work.
        float2 offset = ViewToUv(P + float3(radius, 0, 0)) - i.uv;
        float uvRadius = clamp(length(offset), max(gP0.z, gP0.w) * 2.0, 0.15);
        float visibility = 0.0;
        [loop] for (int k = 0; k < directions; ++k) {
            float theta = (k + 0.5) * 6.28318530718 / directions + rotation;
            float2 dir = float2(cos(theta), sin(theta));
            float horizon = 0.0;
            [loop] for (int j = 1; j <= steps; ++j) {
                float t = (j - 0.35) / steps;
                float2 suv = i.uv + dir * (t * uvRadius);
                if (any(suv <= 0.0) || any(suv >= 1.0)) continue;
                float sd = gDepthTex.SampleLevel(gPoint, suv, 0);
                if (sd >= 1.0) continue;
                float3 Q = ViewPosFromDepth(suv, sd);
                float3 v = Q - P;
                float dist2 = dot(v, v);
                if (dist2 < 1e-5 || dist2 > radius * radius) continue;
                float cosH = saturate(dot(N, v) * rsqrt(dist2) - 0.02);
                float attenuation = saturate(1.0 - dist2 / max(radius * radius, 1e-4));
                horizon = max(horizon, cosH * attenuation);
            }
            visibility += horizon;
        }
        float ao = 1.0 - visibility / directions;
        return saturate(pow(ao, 1.35));
    }""")
replace("src/app/UiStudio.cpp",
        '''        changed |= ImGui::Checkbox("Filmic tone mapping", &settings_.arcFilmic);''',
        '''        changed |= ImGui::Checkbox("Filmic tone mapping", &settings_.arcFilmic);
        changed |= ImGui::Checkbox("GTAO (raster ambient occlusion)", &settings_.arcGtao);
        ImGui::TextDisabled("GTAO uses SSAO's master switch; RTAO remains separate.");
        ImGui::Separator();
        ImGui::TextUnformatted("Physics");
        const char* arcPhysicsNames[] = {"Standard (120 Hz)", "High (240 Hz)", "Ultra (360 Hz)", "Cinematic (480 Hz)"};
        if (ImGui::Combo("Physics preset", &settings_.arcPhysicsPreset, arcPhysicsNames, 4)) {
            settings_.highPrecisionPhysics = settings_.arcPhysicsPreset != 0;
            d.physicsFrame = -1.0f;
            changed = true;
        }''')
replace("src/app/UiStudio.cpp",
        '''        if (changed) settings_.Save(settingsPath_);
        ImGui::EndChild();
    });''',
        '''        if (changed) {
            ApplyRenderSettings();
            settings_.Save(settingsPath_);
        }
        ImGui::EndChild();
    });''')


# V17.4 real solver presets: retain vanilla Standard, dynamically select more physics
# substeps and solver iterations for High, Ultra, Cinematic. Model PMX parameters unchanged.
replace("src/anim/Physics.h",
        "    bool SetHighPrecision(bool enabled);",
        "    bool SetHighPrecision(bool enabled);\n    bool SetPrecisionPreset(int preset);")
replace("src/anim/Physics.cpp",
        "    bool highPrecision = false;\n    float Substep() const { return highPrecision ? kSubstep * 0.5f : kSubstep; }\n    int Substeps(int n) const { return highPrecision ? n * 2 : n; }",
        """    bool highPrecision = false;
    int arcPreset = 0;
    int ArcFactor() const { return arcPreset == 3 ? 4 : arcPreset == 2 ? 3 : arcPreset == 1 ? 2 : 1; }
    float Substep() const { return kSubstep / ArcFactor(); }
    int Substeps(int n) const { return n * ArcFactor(); }""")
replace("src/anim/Physics.cpp",
        "void PhysicsWorld::Reset(",
        """bool PhysicsWorld::SetPrecisionPreset(int preset) {
    Impl& s = *impl_;
    preset = std::clamp(preset, 0, 3);
    if (s.arcPreset == preset) return false;
    s.arcPreset = preset;
    s.highPrecision = preset != 0;
    auto& solver = s.world.getSolverInfo();
    const int iterations = preset == 3 ? 80 : preset == 2 ? 60 : 40;
    solver.m_numIterations = preset ? std::max(iterations, s.baseIterations) : s.baseIterations;
    solver.m_splitImpulse = preset ? true : s.baseSplitImpulse;
    solver.m_splitImpulsePenetrationThreshold = preset ? btScalar(-0.02) : s.baseSplitThreshold;
    return true;
}

void PhysicsWorld::Reset(""")
replace("src/anim/ModelInstance.h",
        "    void SetHighPrecisionPhysics(bool enabled);",
        "    void SetHighPrecisionPhysics(bool enabled);\n    void SetPhysicsPrecisionPreset(int preset);")
replace("src/anim/ModelInstance.cpp",
        "void ModelInstance::SetGravity(",
        """void ModelInstance::SetPhysicsPrecisionPreset(int preset) {
    if (physics_ && physics_->SetPrecisionPreset(preset)) physicsResetPending_ = true;
}

void ModelInstance::SetGravity(""")
replace("src/app/UiStudio.cpp",
        "        inst.SetHighPrecisionPhysics(settings_.highPrecisionPhysics);",
        "        inst.SetPhysicsPrecisionPreset(settings_.highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);")
replace("src/app/App.cpp",
        "                inst->SetHighPrecisionPhysics(highPrecisionPhysics);",
        "                inst->SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);")
replace("src/app/App.cpp",
        "    ch.SetHighPrecisionPhysics(highPrecisionPhysics);",
        "    ch.SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);")
replace("src/studio/PhysicsBake.h",
        "    bool highPrecisionPhysics = false;",
        "    bool highPrecisionPhysics = false;\n    int arcPhysicsPreset = 0;")
replace("src/app/UiStudioBake.cpp",
        "    o.highPrecisionPhysics = settings_.highPrecisionPhysics;",
        "    o.highPrecisionPhysics = settings_.highPrecisionPhysics;\n    o.arcPhysicsPreset = settings_.arcPhysicsPreset;")
replace("src/studio/PhysicsBake.cpp",
        "    inst.SetHighPrecisionPhysics(options.highPrecisionPhysics);",
        "    inst.SetPhysicsPrecisionPreset(options.highPrecisionPhysics ? std::max(1, options.arcPhysicsPreset) : 0);")


# V17.4.1: conservative physics presets, preserve stock collision response.
replace("src/anim/Physics.cpp",
        "int ArcFactor() const { return arcPreset == 3 ? 4 : arcPreset == 2 ? 3 : arcPreset == 1 ? 2 : 1; }",
        "int ArcFactor() const { return arcPreset >= 2 ? 2 : 1; }")
replace("src/anim/Physics.cpp",
        "const int iterations = preset == 3 ? 80 : preset == 2 ? 60 : 40;",
        "const int iterations = preset == 3 ? 24 : preset == 2 ? 20 : 16;")
replace("src/anim/Physics.cpp",
        "solver.m_splitImpulse = preset ? true : s.baseSplitImpulse;",
        "solver.m_splitImpulse = s.baseSplitImpulse;")
replace("src/anim/Physics.cpp",
        "solver.m_splitImpulsePenetrationThreshold = preset ? btScalar(-0.02) : s.baseSplitThreshold;",
        "solver.m_splitImpulsePenetrationThreshold = s.baseSplitThreshold;")
replace("src/anim/Physics.cpp",
        "s.world.stepSimulation(dt, s.Substeps(maxSubsteps), s.Substep());",
        """const int budget = s.arcPreset ? std::max(s.Substeps(maxSubsteps),
            std::min(32, static_cast<int>(std::ceil(std::min(dt, 0.25f) / s.Substep())) + 1)) : maxSubsteps;
        s.world.stepSimulation(dt, budget, s.Substep());""")
replace("src/anim/Physics.cpp",
        "for (float t = 0; t < settleSeconds; t += 1.0f / 60.0f) {",
        "for (float t = 0; t < (s.arcPreset == 3 ? std::max(settleSeconds, 0.5f) : settleSeconds); t += 1.0f / 60.0f) {")
replace("src/app/UiStudio.cpp",
        '{"Standard (120 Hz)", "High (240 Hz)", "Ultra (360 Hz)", "Cinematic (480 Hz)"}',
        '{"Standard (120 Hz)", "Balanced (120 Hz)", "High Quality (240 Hz)", "Cinematic (240 Hz)"}')

# V17.4.1: independent stock/enhanced SSAO selection, keep the tested GTAO branch.
replace("src/app/Settings.h",
        "    bool arcGtao = false;",
        "    bool arcGtao = false;\n    bool arcEnhancedSsao = true;")
replace("src/render/RenderTypes.h",
        "    bool arcGtao = false;",
        "    bool arcGtao = false;\n    bool arcEnhancedSsao = true;")
replace("src/app/Settings.cpp",
        '        if (key == "arcGtao") { if (ParseBool(value, b)) arcGtao = b; continue; }',
        '        if (key == "arcGtao") { if (ParseBool(value, b)) arcGtao = b; continue; }\n        if (key == "arcEnhancedSsao") { if (ParseBool(value, b)) arcEnhancedSsao = b; continue; }')
replace("src/app/Settings.cpp",
        '    std::fprintf(f, "arcFilmic=%d\\narcGtao=%d\\narcPhysicsPreset=%d\\n", arcFilmic ? 1 : 0, arcGtao ? 1 : 0, arcPhysicsPreset);',
        '    std::fprintf(f, "arcFilmic=%d\\narcGtao=%d\\narcPhysicsPreset=%d\\narcEnhancedSsao=%d\\n", arcFilmic ? 1 : 0, arcGtao ? 1 : 0, arcPhysicsPreset, arcEnhancedSsao ? 1 : 0);')
replace("src/app/App.cpp",
        "    rs.arcGtao = settings_.arcGtao;",
        "    rs.arcGtao = settings_.arcGtao;\n    rs.arcEnhancedSsao = settings_.arcEnhancedSsao;")
replace("src/render/Passes.cpp",
        "pc.settings.arcGtao ? -16.0f : 16.0f",
        "pc.settings.arcGtao ? -16.0f : (pc.settings.arcEnhancedSsao ? 16.0f : 0.0f)")
replace("shaders/ssao.hlsl",
        "        validWeight += 1.0;",
        """        if (gP0.y == 0.0) {
            float sz = LinearZ(sd);
            float range = smoothstep(0.0, 1.0, radius / max(abs(P.z - sz), 1e-3));
            occlusion += (sz <= sp.z - 0.02 * P.z * 0.01 - 0.03 ? 1.0 : 0.0) * range;
            continue;
        }
        validWeight += 1.0;""")
replace("shaders/ssao.hlsl",
        "float ao = 1.0 - occlusion / max(validWeight, 1.0);",
        "float ao = 1.0 - occlusion / (gP0.y == 0.0 ? float(count) : max(validWeight, 1.0));")
replace("src/app/UiStudio.cpp",
        '''        changed |= ImGui::Checkbox("GTAO (raster ambient occlusion)", &settings_.arcGtao);
        ImGui::TextDisabled("GTAO uses SSAO's master switch; RTAO remains separate.");''',
        '''        int aoMode = !settings_.ssao ? 0 : settings_.arcGtao ? 3 : settings_.arcEnhancedSsao ? 2 : 1;
        const char* aoNames[] = {"Off", "Original SSAO", "Enhanced SSAO", "GTAO"};
        if (ImGui::Combo("Ambient occlusion", &aoMode, aoNames, 4)) {
            settings_.ssao = aoMode != 0;
            settings_.arcGtao = aoMode == 3;
            settings_.arcEnhancedSsao = aoMode == 2;
            changed = true;
        }
        ImGui::TextDisabled("Raster AO algorithm; RTAO remains separate.");''')



# =============================================================================
# V17.5 Adaptive Physics — final 25-point bundle
#  1 diagnostics, 2 invalid-joint rejection, 3 finite PMX guards,
#  4 safe shape dimensions, 5 safe masses/damping/friction/restitution,
#  6 normalized joint limits, 7 spring sanity/equilibrium,
#  8 stock Standard mode, 9 Balanced preset, 10 High Quality preset,
# 11 Cinematic preset, 12 adaptive fixed-substep budget, 13 frame-spike guard,
# 14 higher offline budget, 15 reversible CCD, 16 linear-velocity guard,
# 17 angular-velocity guard, 18 NaN/explosion recovery, 19 contact-cache reset,
# 20 breast-body tuning, 21 hair-body tuning, 22 clothing-body tuning,
# 23 automatic secondary-motion recovery for missing/unusable PMX drivers,
# 24 per-category strength + damping controls, 25 bake/offline parity + Restore Original.
# All changes are runtime-only: PMX files are never modified.
# =============================================================================

replace("src/anim/ModelInstance.cpp",
        '#include "anim/ModelInstance.h"',
        '#include "anim/ModelInstance.h"\n#include "core/Log.h"')

(root / "src/anim/ArcPhysics.h").write_text(r'''#pragma once
#include <cstdint>
#include <initializer_list>
#include <string>
#include <string_view>

namespace mmdx {

enum class ArcBodyClass : uint8_t { Generic = 0, Breast, Hair, Clothing };

struct ArcPhysicsOptions {
    bool enabled = false;
    bool autoRecovery = true;
    bool breast = true;
    bool hair = true;
    bool clothing = true;
    bool stabilityGuard = true;
    bool continuousCollision = true;
    bool offline = false;
    float breastStrength = 1.15f;
    float hairStrength = 1.0f;
    float clothingStrength = 1.0f;
    float dampingScale = 1.0f;
    float maxLinearVelocity = 120.0f;
    float maxAngularVelocity = 18.0f;
};

inline std::string ArcAsciiLower(std::string_view value) {
    std::string out(value);
    for (char& c : out)
        if (c >= 'A' && c <= 'Z') c = char(c - 'A' + 'a');
    return out;
}

inline bool ArcNameHas(std::string_view name, std::string_view nameEn,
                       std::initializer_list<std::string_view> tokens) {
    const std::string a = ArcAsciiLower(name);
    const std::string b = ArcAsciiLower(nameEn);
    for (std::string_view token : tokens) {
        const std::string t = ArcAsciiLower(token);
        if ((!a.empty() && a.find(t) != std::string::npos) ||
            (!b.empty() && b.find(t) != std::string::npos))
            return true;
    }
    return false;
}

inline ArcBodyClass ArcClassify(std::string_view name, std::string_view nameEn) {
    if (ArcNameHas(name, nameEn, {"breast", "bust", "boob", "oppai", "chichi", "胸", "乳", "バスト"}))
        return ArcBodyClass::Breast;
    if (ArcNameHas(name, nameEn, {"hair", "bang", "ponytail", "twin tail", "twintail",
                                  "髪", "前髪", "後髪", "横髪", "ツインテ", "ポニー"}))
        return ArcBodyClass::Hair;
    if (ArcNameHas(name, nameEn, {"skirt", "dress", "cloth", "sleeve", "ribbon", "coat", "tie",
                                  "スカート", "袖", "服", "裾", "リボン", "ネクタイ"}))
        return ArcBodyClass::Clothing;
    return ArcBodyClass::Generic;
}

inline const char* ArcBodyClassName(ArcBodyClass c) {
    switch (c) {
    case ArcBodyClass::Breast: return "breast";
    case ArcBodyClass::Hair: return "hair";
    case ArcBodyClass::Clothing: return "clothing";
    default: return "generic";
    }
}

} // namespace mmdx
''', encoding='utf-8')

# Shared options and runtime API.
replace("src/anim/Physics.h",
        '#include "asset/PmxModel.h"',
        '#include "anim/ArcPhysics.h"\n#include "asset/PmxModel.h"')
replace("src/anim/Physics.h",
        "    bool SetHighPrecision(bool enabled);\n    bool SetPrecisionPreset(int preset);",
        "    bool SetHighPrecision(bool enabled);\n    bool SetPrecisionPreset(int preset);\n    void SetArcOptions(const ArcPhysicsOptions& options);")

# Sanitize PMX transforms before they can poison Bullet with NaN/Inf values.
replace("src/anim/Physics.cpp",
        '''XMMATRIX PmxTransform(const XMFLOAT3& position, const XMFLOAT3& rotation) {
    return XMMatrixMultiply(XMMatrixRotationRollPitchYaw(rotation.x, rotation.y, rotation.z),
                            XMMatrixTranslation(position.x, position.y, position.z));
}''',
        '''XMMATRIX PmxTransform(const XMFLOAT3& position, const XMFLOAT3& rotation) {
    const auto safe = [](float v) { return std::isfinite(v) ? v : 0.0f; };
    const XMFLOAT3 p{safe(position.x), safe(position.y), safe(position.z)};
    const XMFLOAT3 r{safe(rotation.x), safe(rotation.y), safe(rotation.z)};
    return XMMatrixMultiply(XMMatrixRotationRollPitchYaw(r.x, r.y, r.z),
                            XMMatrixTranslation(p.x, p.y, p.z));
}''')
replace("src/anim/Physics.cpp",
        '''inline float WindNoise(float t) {
    const float n = WindValueNoise(t) + 0.5f * WindValueNoise(t * 2.0f + 7.13f);
    return n * (2.0f / 1.5f) - 1.0f;
}

}  // namespace''',
        '''inline float WindNoise(float t) {
    const float n = WindValueNoise(t) + 0.5f * WindValueNoise(t * 2.0f + 7.13f);
    return n * (2.0f / 1.5f) - 1.0f;
}

inline bool ArcFinite(const btVector3& v) {
    return std::isfinite((double)v.x()) && std::isfinite((double)v.y()) && std::isfinite((double)v.z());
}
inline bool ArcFinite(const btQuaternion& q) {
    return std::isfinite((double)q.x()) && std::isfinite((double)q.y()) &&
           std::isfinite((double)q.z()) && std::isfinite((double)q.w());
}
inline btVector3 ArcClampMagnitude(const btVector3& v, btScalar maximum) {
    if (maximum <= btScalar(0) || !ArcFinite(v)) return ArcFinite(v) ? v : btVector3(0, 0, 0);
    const btScalar l2 = v.length2();
    if (!std::isfinite((double)l2) || l2 <= btScalar(0)) return btVector3(0, 0, 0);
    if (l2 <= maximum * maximum) return v;
    return v * (maximum / btScalar(std::sqrt((double)l2)));
}

}  // namespace''')

# Keep enough source metadata to make every adaptive change reversible.
replace("src/anim/Physics.cpp",
        "        uint8_t mode = 0;",
        """        uint8_t mode = 0;
        ArcBodyClass arcClass = ArcBodyClass::Generic;
        bool orphan = false;
        bool nativeMechanism = false;
        btScalar originalLinearDamping = 0, originalAngularDamping = 0;
        btScalar originalFriction = 0, originalRestitution = 0;
        btScalar originalCcdThreshold = 0, originalCcdRadius = 0;""")
replace("src/anim/Physics.cpp",
        "    int arcPreset = 0;",
        "    int arcPreset = 0;\n    ArcPhysicsOptions arcOptions{};")

# Validate topology before deciding which rigid bodies can drive bones.
replace("src/anim/Physics.cpp",
        """        if (pj.rigidBodyA >= 0 && pj.rigidBodyA < bodyTotal) jointed[pj.rigidBodyA] = true;
        if (pj.rigidBodyB >= 0 && pj.rigidBodyB < bodyTotal) jointed[pj.rigidBodyB] = true;""",
        """        if (pj.rigidBodyA < 0 || pj.rigidBodyA >= bodyTotal ||
            pj.rigidBodyB < 0 || pj.rigidBodyB >= bodyTotal ||
            pj.rigidBodyA == pj.rigidBodyB)
            continue;
        jointed[pj.rigidBodyA] = true;
        jointed[pj.rigidBodyB] = true;""")
replace("src/anim/Physics.cpp",
        "    int orphans = 0;",
        """    int invalidJointCount = 0, invalidBoneCount = 0, unboundDynamicCount = 0;
    int breastBodies = 0, hairBodies = 0, clothingBodies = 0;
    for (const PmxJoint& pj : model.joints) {
        if (pj.rigidBodyA < 0 || pj.rigidBodyA >= bodyTotal ||
            pj.rigidBodyB < 0 || pj.rigidBodyB >= bodyTotal ||
            pj.rigidBodyA == pj.rigidBodyB)
            ++invalidJointCount;
    }
    for (int i = 0; i < bodyTotal; ++i) {
        const PmxRigidBody& pr = model.rigidBodies[(size_t)i];
        if (pr.boneIndex < 0 || pr.boneIndex >= boneCount) ++invalidBoneCount;
        if (pr.physicsMode != 0 && !jointed[(size_t)i]) ++unboundDynamicCount;
        ArcBodyClass cls = ArcClassify(pr.name, pr.nameEn);
        if (cls == ArcBodyClass::Generic && pr.boneIndex >= 0 && pr.boneIndex < boneCount) {
            const PmxBone& pb = model.bones[(size_t)pr.boneIndex];
            cls = ArcClassify(pb.name, pb.nameEn);
        }
        breastBodies += cls == ArcBodyClass::Breast;
        hairBodies += cls == ArcBodyClass::Hair;
        clothingBodies += cls == ArcBodyClass::Clothing;
    }
    LOG_INFO("Arc physics diagnostics: bones=%d bodies=%d joints=%d invalidJoints=%d invalidBones=%d unjointedDynamic=%d",
             boneCount, bodyTotal, (int)model.joints.size(), invalidJointCount, invalidBoneCount, unboundDynamicCount);
    LOG_INFO("Arc physics classes: breast=%d hair=%d clothing=%d", breastBodies, hairBodies, clothingBodies);
    int orphans = 0;""")
replace("src/anim/Physics.cpp",
        """        b.bone = (pr.boneIndex >= 0 && pr.boneIndex < boneCount) ? pr.boneIndex : -1;
        b.mode = pr.physicsMode <= 2 ? pr.physicsMode : 1;
        if (b.mode != 0 && !jointed[s.bodies.size()]) {
            b.mode = 0;
            ++orphans;
        }""",
        """        b.bone = (pr.boneIndex >= 0 && pr.boneIndex < boneCount) ? pr.boneIndex : -1;
        b.mode = pr.physicsMode <= 2 ? pr.physicsMode : 1;
        b.arcClass = ArcClassify(pr.name, pr.nameEn);
        if (b.arcClass == ArcBodyClass::Generic && b.bone >= 0) {
            const PmxBone& pb = model.bones[(size_t)b.bone];
            b.arcClass = ArcClassify(pb.name, pb.nameEn);
        }
        b.nativeMechanism = jointed[s.bodies.size()];
        b.orphan = b.mode != 0 && !jointed[s.bodies.size()];
        if (b.orphan) {
            // Vanilla compatibility: an unjointed dynamic body would free-fall. Adaptive recovery
            // is provided at the bone layer instead of changing the PMX or inventing a dangerous joint.
            b.mode = 0;
            ++orphans;
        }""")

# Safe geometry and physical material parameters.
replace("src/anim/Physics.cpp",
        "        const float sx = std::max(pr.size.x, 1e-3f), sy = std::max(pr.size.y, 1e-3f), sz = std::max(pr.size.z, 1e-3f);",
        """        const auto safeSize = [](float v) {
            return std::isfinite(v) ? std::max(std::fabs(v), 1e-3f) : 1e-3f;
        };
        const float sx = safeSize(pr.size.x), sy = safeSize(pr.size.y), sz = safeSize(pr.size.z);""")
replace("src/anim/Physics.cpp",
        "            mass = std::clamp(pr.mass, 1e-3f, kMaxMass);",
        "            mass = std::clamp(std::isfinite(pr.mass) ? pr.mass : 1.0f, 1e-3f, kMaxMass);")
replace("src/anim/Physics.cpp",
        """        info.m_linearDamping = pr.linearDamping;
        info.m_angularDamping = pr.angularDamping;
        info.m_restitution = pr.restitution;
        info.m_friction = pr.friction;""",
        """        const auto finiteOr = [](float value, float fallback) {
            return std::isfinite(value) ? value : fallback;
        };
        info.m_linearDamping = std::clamp(finiteOr(pr.linearDamping, 0.0f), 0.0f, 1.0f);
        info.m_angularDamping = std::clamp(finiteOr(pr.angularDamping, 0.0f), 0.0f, 1.0f);
        info.m_restitution = std::clamp(finiteOr(pr.restitution, 0.0f), 0.0f, 1.0f);
        info.m_friction = std::clamp(finiteOr(pr.friction, 0.5f), 0.0f, 10.0f);""")
replace("src/anim/Physics.cpp",
        "        b.rb->setSleepingThresholds(0.01f, XMConvertToRadians(0.1f));",
        """        b.originalLinearDamping = b.rb->getLinearDamping();
        b.originalAngularDamping = b.rb->getAngularDamping();
        b.originalFriction = b.rb->getFriction();
        b.originalRestitution = b.rb->getRestitution();
        b.originalCcdThreshold = b.rb->getCcdMotionThreshold();
        b.originalCcdRadius = b.rb->getCcdSweptSphereRadius();
        b.rb->setSleepingThresholds(0.01f, XMConvertToRadians(0.1f));""")

# Normalize joint limits, ignore non-finite springs, and explicitly establish the rest equilibrium.
replace("src/anim/Physics.cpp",
        """        c->setLinearLowerLimit(btVector3(pj.linearMin.x, pj.linearMin.y, pj.linearMin.z));
        c->setLinearUpperLimit(btVector3(pj.linearMax.x, pj.linearMax.y, pj.linearMax.z));
        c->setAngularLowerLimit(btVector3(pj.angularMin.x, pj.angularMin.y, pj.angularMin.z));
        c->setAngularUpperLimit(btVector3(pj.angularMax.x, pj.angularMax.y, pj.angularMax.z));
        const float springs[6] = {pj.springLinear.x, pj.springLinear.y, pj.springLinear.z,
                                  pj.springAngular.x, pj.springAngular.y, pj.springAngular.z};
        for (int i = 0; i < 6; ++i) {
            if (springs[i] == 0.0f) continue;
            c->enableSpring(i, true);
            c->setStiffness(i, springs[i]);
        }""",
        """        const auto safeJoint = [](float v) { return std::isfinite(v) ? v : 0.0f; };
        btVector3 linearLo(safeJoint(pj.linearMin.x), safeJoint(pj.linearMin.y), safeJoint(pj.linearMin.z));
        btVector3 linearHi(safeJoint(pj.linearMax.x), safeJoint(pj.linearMax.y), safeJoint(pj.linearMax.z));
        btVector3 angularLo(safeJoint(pj.angularMin.x), safeJoint(pj.angularMin.y), safeJoint(pj.angularMin.z));
        btVector3 angularHi(safeJoint(pj.angularMax.x), safeJoint(pj.angularMax.y), safeJoint(pj.angularMax.z));
        // Preserve Bullet free axes: lower > upper is intentional.
        c->setLinearLowerLimit(linearLo);
        c->setLinearUpperLimit(linearHi);
        c->setAngularLowerLimit(angularLo);
        c->setAngularUpperLimit(angularHi);
        const float rawSprings[6] = {pj.springLinear.x, pj.springLinear.y, pj.springLinear.z,
                                     pj.springAngular.x, pj.springAngular.y, pj.springAngular.z};
        for (int i = 0; i < 6; ++i) {
            if (!std::isfinite(rawSprings[i])) continue;
            const float stiffness = rawSprings[i];
            if (stiffness == 0.0f) continue;
            c->enableSpring(i, true);
            c->setStiffness(i, stiffness);
        }""")

# Adaptive per-body tuning is fully reversible; disabling it restores authored PMX behaviour.
replace("src/anim/Physics.cpp",
        "void PhysicsWorld::Reset(",
        """void PhysicsWorld::SetArcOptions(const ArcPhysicsOptions& options) {
    Impl& s = *impl_;
    s.arcOptions = options;
    const float dampingScale = std::clamp(options.dampingScale, 0.5f, 1.5f);
    for (Impl::Body& b : s.bodies) {
        b.rb->setDamping(b.originalLinearDamping, b.originalAngularDamping);
        b.rb->setFriction(b.originalFriction);
        b.rb->setRestitution(b.originalRestitution);
        b.rb->setCcdMotionThreshold(b.originalCcdThreshold);
        b.rb->setCcdSweptSphereRadius(b.originalCcdRadius);
        if (!options.enabled || b.mode == 0 || b.nativeMechanism) continue;

        float linear = (float)b.originalLinearDamping * dampingScale;
        float angular = (float)b.originalAngularDamping * dampingScale;
        float strength = 1.0f;
        bool categoryEnabled = false;
        switch (b.arcClass) {
        case ArcBodyClass::Breast:
            strength = std::clamp(options.breastStrength, 0.0f, 2.0f);
            categoryEnabled = options.breast;
            if (categoryEnabled) {
                linear *= std::clamp(1.08f - 0.16f * strength, 0.72f, 1.05f);
                angular *= std::clamp(1.12f - 0.22f * strength, 0.62f, 1.08f);
            }
            break;
        case ArcBodyClass::Hair:
            strength = std::clamp(options.hairStrength, 0.0f, 2.0f);
            categoryEnabled = options.hair;
            if (categoryEnabled) angular *= std::clamp(0.94f + 0.06f * strength, 0.90f, 1.10f);
            break;
        case ArcBodyClass::Clothing:
            strength = std::clamp(options.clothingStrength, 0.0f, 2.0f);
            categoryEnabled = options.clothing;
            if (categoryEnabled) {
                linear *= std::clamp(0.96f + 0.04f * strength, 0.92f, 1.08f);
                angular *= std::clamp(0.96f + 0.05f * strength, 0.92f, 1.10f);
            }
            break;
        default:
            break;
        }
        b.rb->setDamping(std::clamp(linear, 0.0f, 1.0f), std::clamp(angular, 0.0f, 1.0f));

        const bool wantCcd = options.continuousCollision &&
            (s.arcPreset >= 2 || options.offline || categoryEnabled) &&
            b.arcClass != ArcBodyClass::Breast;
        if (wantCcd) {
            btVector3 center;
            btScalar radius = 0;
            b.shape->getBoundingSphere(center, radius);
            if (std::isfinite((double)radius) && radius > btScalar(0.01)) {
                b.rb->setCcdMotionThreshold(radius * btScalar(0.5));
                b.rb->setCcdSweptSphereRadius(std::max(btScalar(0.005), radius * btScalar(0.1)));
            }
        }
    }
}

void PhysicsWorld::Reset(""")
replace("src/anim/Physics.cpp",
        """    solver.m_splitImpulsePenetrationThreshold = s.baseSplitThreshold;
    return true;
}""",
        """    solver.m_splitImpulsePenetrationThreshold = s.baseSplitThreshold;
    SetArcOptions(s.arcOptions);
    return true;
}""")

# Reset contact caches for adaptive mode too, not only for the old high-precision flag.
replace("src/anim/Physics.cpp",
        """        if (s.highPrecision) {
            // Clear stale contacts after a seek or a teleport before settling the new pose.""",
        """        if (s.highPrecision || s.arcOptions.enabled) {
            // Clear stale contacts after a seek or a teleport before settling the new pose.""")

# Cinematic gets a longer deterministic settle; adaptive modes always get at least half a second.
replace("src/anim/Physics.cpp",
        "for (float t = 0; t < (s.arcPreset == 3 ? std::max(settleSeconds, 0.5f) : settleSeconds); t += 1.0f / 60.0f) {",
        """const float settleTarget = s.arcPreset == 3 ? std::max(settleSeconds, 1.25f)
                               : (s.arcOptions.enabled ? std::max(settleSeconds, 0.5f) : settleSeconds);
    for (float t = 0; t < settleTarget; t += 1.0f / 60.0f) {""")

# Adaptive timestep budget, frame-spike cap, offline headroom, velocity clamps and NaN recovery.
replace("src/anim/Physics.cpp",
        """    if (dt > 0) {
        s.ApplyWind(dt);
        const int budget = s.arcPreset ? std::max(s.Substeps(maxSubsteps),
            std::min(32, static_cast<int>(std::ceil(std::min(dt, 0.25f) / s.Substep())) + 1)) : maxSubsteps;
        s.world.stepSimulation(dt, budget, s.Substep());
    }""",
        """    if (std::isfinite(dt) && dt > 0) {
        const float safeDt = s.arcOptions.enabled ? std::min(dt, 0.25f) : dt;
        s.ApplyWind(safeDt);
        const int hardCap = s.arcOptions.offline ? 64 : 32;
        const int budget = s.arcPreset
            ? std::max(s.Substeps(maxSubsteps),
                       std::min(hardCap, static_cast<int>(std::ceil(safeDt / s.Substep())) + 1))
            : maxSubsteps;
        s.world.stepSimulation(safeDt, budget, s.Substep());

        if (s.arcOptions.enabled && s.arcOptions.stabilityGuard) {
            const btScalar maxLinear = btScalar(std::max(0.0f, s.arcOptions.maxLinearVelocity));
            const btScalar maxAngular = btScalar(std::max(0.0f, s.arcOptions.maxAngularVelocity));
            for (Impl::Body& b : s.bodies) {
                if (b.mode == 0) continue;
                const btTransform world = b.rb->getWorldTransform();
                if (!ArcFinite(world.getOrigin()) || !ArcFinite(world.getRotation())) {
                    const btTransform reset = s.BodyTransform(b);
                    b.rb->setWorldTransform(reset);
                    b.rb->setInterpolationWorldTransform(reset);
                    b.rb->setLinearVelocity(btVector3(0, 0, 0));
                    b.rb->setAngularVelocity(btVector3(0, 0, 0));
                    b.rb->clearForces();
                    b.motion->setWorldTransform(reset);
                    continue;
                }
                b.rb->setLinearVelocity(ArcClampMagnitude(b.rb->getLinearVelocity(), maxLinear));
                b.rb->setAngularVelocity(ArcClampMagnitude(b.rb->getAngularVelocity(), maxAngular));
            }
        }
    }""")

# Wind/gravity receive the same finite-value protection as PMX data.
replace("src/anim/Physics.cpp",
        """    const float len = std::sqrt(dir.x * dir.x + dir.y * dir.y + dir.z * dir.z);
    // Wind at 1.0 should feel clearly strong; strength/gust and jitter are scaled up. Wind stays on when any of
    // strength / gust / jitter is non-zero (gust-only at strength 0 is allowed).
    constexpr float kForceScale = 200.0f;    // strength & gust amplitude
    constexpr float kForceJitter = 160.0f;   // randomness (stronger)
    const float s0 = std::max(0.0f, strength), g0 = std::max(0.0f, gust), j0 = std::clamp(jitter, 0.0f, 1.0f);
    const bool active = len > 1e-6f && (s0 > 0.0f || g0 > 0.0f || j0 > 0.0f);
    if (active) {
        s.windOn = true;
        s.windDir = btVector3(dir.x / len, dir.y / len, dir.z / len);
        s.windBase = s0 * kForceScale;
        s.windGust = g0 * kForceScale;
        s.windGustFreq = std::max(0.05f, gustFreq);""",
        """    const float dx = std::isfinite(dir.x) ? dir.x : 0.0f;
    const float dy = std::isfinite(dir.y) ? dir.y : 0.0f;
    const float dz = std::isfinite(dir.z) ? dir.z : 0.0f;
    const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
    // Wind at 1.0 should feel clearly strong; strength/gust and jitter are scaled up. Wind stays on when any of
    // strength / gust / jitter is non-zero (gust-only at strength 0 is allowed).
    constexpr float kForceScale = 200.0f;    // strength & gust amplitude
    constexpr float kForceJitter = 160.0f;   // randomness (stronger)
    const float s0 = std::isfinite(strength) ? std::max(0.0f, strength) : 0.0f;
    const float g0 = std::isfinite(gust) ? std::max(0.0f, gust) : 0.0f;
    const float j0 = std::isfinite(jitter) ? std::clamp(jitter, 0.0f, 1.0f) : 0.0f;
    const float freq = std::isfinite(gustFreq) ? std::max(0.05f, gustFreq) : 0.05f;
    const bool active = len > 1e-6f && (s0 > 0.0f || g0 > 0.0f || j0 > 0.0f);
    if (active) {
        s.windOn = true;
        s.windDir = btVector3(dx / len, dy / len, dz / len);
        s.windBase = s0 * kForceScale;
        s.windGust = g0 * kForceScale;
        s.windGustFreq = freq;""")
replace("src/anim/Physics.cpp",
        """    const float len = std::sqrt(direction.x * direction.x + direction.y * direction.y + direction.z * direction.z);
    const float a = std::isfinite(acceleration) ? std::max(0.0f, acceleration) : 0.0f;
    btVector3 g(0, 0, 0);
    if (std::isfinite(len) && len > 1e-6f) g = btVector3(direction.x, direction.y, direction.z) * (a * kGravityScale / len);""",
        """    const float dx = std::isfinite(direction.x) ? direction.x : 0.0f;
    const float dy = std::isfinite(direction.y) ? direction.y : 0.0f;
    const float dz = std::isfinite(direction.z) ? direction.z : 0.0f;
    const float len = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float a = std::isfinite(acceleration) ? std::max(0.0f, acceleration) : 0.0f;
    btVector3 g(0, 0, 0);
    if (std::isfinite(len) && len > 1e-6f) g = btVector3(dx, dy, dz) * (a * kGravityScale / len);""")

# ModelInstance keeps a lightweight spring fallback for recognised secondary bones which are
# not already driven by a valid PMX rigid-body chain.
replace("src/anim/ModelInstance.h",
        "    void SetHighPrecisionPhysics(bool enabled);\n    void SetPhysicsPrecisionPreset(int preset);",
        "    void SetHighPrecisionPhysics(bool enabled);\n    void SetPhysicsPrecisionPreset(int preset);\n    void SetArcPhysicsOptions(const ArcPhysicsOptions& options);")
replace("src/anim/ModelInstance.h",
        """        physicsResetPending_ = true;
        physicsResetClock_ = windClock;""",
        """        physicsResetPending_ = true;
        arcSecondaryResetPending_ = true;
        physicsResetClock_ = windClock;""")
replace("src/anim/ModelInstance.h",
        "    void RunPhysics(float dt);",
        "    void RunPhysics(float dt);\n    void ApplyArcSecondaryMotion(float dt);")
replace("src/anim/ModelInstance.h",
        """    std::unique_ptr<PhysicsWorld> physics_;
    bool physicsEnabled_ = false;""",
        """    struct ArcSecondaryRuntime;
    std::unique_ptr<ArcSecondaryRuntime> arcSecondary_;
    ArcPhysicsOptions arcPhysicsOptions_{};
    bool arcSecondaryResetPending_ = true;
    std::unique_ptr<PhysicsWorld> physics_;
    bool physicsEnabled_ = false;""")

replace("src/anim/ModelInstance.cpp",
        "}  // namespace\n\nModelInstance::ModelInstance",
        """}  // namespace

struct ModelInstance::ArcSecondaryRuntime {
    struct Node {
        int bone = -1;
        ArcBodyClass kind = ArcBodyClass::Generic;
        bool initialized = false;
        XMFLOAT3 lastParentPos{};
        XMFLOAT3 lastParentVelocity{};
        XMFLOAT3 lastParentForward{0, 0, 1};
        float a = 0.0f, b = 0.0f;
        float va = 0.0f, vb = 0.0f;
    };
    std::vector<Node> nodes;
    std::vector<bool> physicsDriven;
    float modelScale = 1.0f;
};

ModelInstance::ModelInstance""")
replace("src/anim/ModelInstance.cpp",
        "        physics_ = std::make_unique<PhysicsWorld>(*model_, bind);",
        """        physics_ = std::make_unique<PhysicsWorld>(*model_, bind);
        physics_->SetArcOptions(arcPhysicsOptions_);""")
replace("src/anim/ModelInstance.cpp",
        "void ModelInstance::SetGravity(",
        """void ModelInstance::SetArcPhysicsOptions(const ArcPhysicsOptions& options) {
    const bool resetSecondary = arcPhysicsOptions_.enabled != options.enabled ||
                                arcPhysicsOptions_.autoRecovery != options.autoRecovery;
    arcPhysicsOptions_ = options;
    if (physics_) physics_->SetArcOptions(options);
    if (resetSecondary) arcSecondaryResetPending_ = true;

    if (!arcSecondary_) {
        arcSecondary_ = std::make_unique<ArcSecondaryRuntime>();
        const int bodyCount = (int)model_->rigidBodies.size();
        std::vector<bool> jointed((size_t)bodyCount, false);
        for (const PmxJoint& pj : model_->joints) {
            if (pj.rigidBodyA < 0 || pj.rigidBodyA >= bodyCount ||
                pj.rigidBodyB < 0 || pj.rigidBodyB >= bodyCount ||
                pj.rigidBodyA == pj.rigidBodyB)
                continue;
            jointed[(size_t)pj.rigidBodyA] = true;
            jointed[(size_t)pj.rigidBodyB] = true;
        }

        arcSecondary_->physicsDriven.assign(model_->bones.size(), false);
        std::vector<ArcBodyClass> classByBone(model_->bones.size(), ArcBodyClass::Generic);
        for (size_t i = 0; i < model_->bones.size(); ++i)
            classByBone[i] = ArcClassify(model_->bones[i].name, model_->bones[i].nameEn);

        for (int i = 0; i < bodyCount; ++i) {
            const PmxRigidBody& rb = model_->rigidBodies[(size_t)i];
            if (rb.boneIndex < 0 || rb.boneIndex >= (int)model_->bones.size()) continue;
            ArcBodyClass cls = ArcClassify(rb.name, rb.nameEn);
            auto& boneClass = classByBone[(size_t)rb.boneIndex];
            if (boneClass == ArcBodyClass::Generic) boneClass = cls;
            else if (cls != ArcBodyClass::Generic && cls != boneClass)
                arcSecondary_->physicsDriven[(size_t)rb.boneIndex] = true;
            if (jointed[(size_t)i])
                arcSecondary_->physicsDriven[(size_t)rb.boneIndex] = true;
        }

        // Protect ancestors of native joint participants from fallback motion.
        for (size_t i = 0; i < model_->bones.size(); ++i) {
            if (!arcSecondary_->physicsDriven[i]) continue;
            int p = model_->bones[i].parentIndex;
            for (size_t depth = 0; depth < model_->bones.size() && p >= 0 && p < (int)model_->bones.size(); ++depth) {
                if (arcSecondary_->physicsDriven[(size_t)p]) break;
                arcSecondary_->physicsDriven[(size_t)p] = true;
                p = model_->bones[(size_t)p].parentIndex;
            }
        }
        // V17.6.2: require actual skin influence and a valid parent for fallback nodes.
        std::vector<bool> weighted(model_->bones.size(), false);
        float minY = 1e20f, maxY = -1e20f;
        for (const auto& vertex : model_->vertices) {
            if (std::isfinite(vertex.position.y)) {
                minY = std::min(minY, vertex.position.y);
                maxY = std::max(maxY, vertex.position.y);
            }
            for (int k = 0; k < 4; ++k) {
                const int index = vertex.boneIndex[k];
                if (index >= 0 && index < (int)weighted.size() &&
                    std::isfinite(vertex.boneWeight[k]) && vertex.boneWeight[k] > 0.001f)
                    weighted[(size_t)index] = true;
            }
        }
        if (maxY > minY)
            arcSecondary_->modelScale = std::clamp((maxY - minY) / 16.0f, 0.1f, 10.0f);
        int breast = 0, hair = 0, clothing = 0;
        for (size_t i = 0; i < classByBone.size(); ++i) {
            const auto& bone = model_->bones[i];
            if (!weighted[i] || bone.parentIndex < 0 ||
                bone.parentIndex >= (int)classByBone.size() || bone.parentIndex == (int)i ||
                (bone.flags & (PmxBone_IK | PmxBone_FixedAxis | PmxBone_AppendRotate | PmxBone_AppendTranslate)))
                continue;
            const ArcBodyClass cls = classByBone[i];
            if (cls == ArcBodyClass::Generic || arcSecondary_->physicsDriven[i]) continue;
            ArcSecondaryRuntime::Node n;
            n.bone = (int)i;
            n.kind = cls;
            arcSecondary_->nodes.push_back(n);
            breast += cls == ArcBodyClass::Breast;
            hair += cls == ArcBodyClass::Hair;
            clothing += cls == ArcBodyClass::Clothing;
        }
        LOG_INFO("Arc secondary recovery: %d fallback bones (breast=%d hair=%d clothing=%d)",
                 (int)arcSecondary_->nodes.size(), breast, hair, clothing);
    }
}

void ModelInstance::SetGravity(""")
replace("src/anim/ModelInstance.cpp",
        "    if (physicsEnabled_ && physics_ && physics_->HasDynamicBodies()) RunPhysics(physicsDt);",
        """    if (physicsEnabled_ && physics_ && physics_->HasDynamicBodies()) RunPhysics(physicsDt);
    if (physicsEnabled_ && arcPhysicsOptions_.enabled && arcPhysicsOptions_.autoRecovery)
        ApplyArcSecondaryMotion(physicsDt);""")
replace("src/anim/ModelInstance.cpp",
        """XMFLOAT3 ModelInstance::BoneWorldPosition(int bone) const {""",
        """void ModelInstance::ApplyArcSecondaryMotion(float dt) {
    if (!arcSecondary_ || arcSecondary_->nodes.empty()) return;
    if (arcSecondaryResetPending_) {
        for (auto& n : arcSecondary_->nodes) {
            n.initialized = false;
            n.a = n.b = n.va = n.vb = 0.0f;
            n.lastParentVelocity = {0, 0, 0};
        }
        arcSecondaryResetPending_ = false;
    }
    if (!std::isfinite(dt) || dt <= 1e-5f) return;
    if (dt > 0.1f) {
        for (auto& n : arcSecondary_->nodes) {
            n.initialized = false;
            n.a = n.b = n.va = n.vb = 0.0f;
            n.lastParentVelocity = {0, 0, 0};
        }
        return;
    }

    // V17.6: preserve elapsed time and bound the integration step to 240 Hz.
    const auto spring = [dt, this](float& x, float& v, float target, float stiffness, float damping) {
        const float scale = arcPhysicsOptions_.dampingScale;
        damping *= std::isfinite(scale) ? std::clamp(scale, 0.5f, 1.5f) : 1.0f;
        if (!std::isfinite(x) || !std::isfinite(v)) x = v = 0.0f;
        if (!std::isfinite(target)) target = 0.0f;
        const int steps = std::max(1, (int)std::ceil(dt * 240.0f));
        const float h = dt / steps;
        for (int step = 0; step < steps; ++step) {
            v += (target - x) * stiffness * h;
            v *= std::exp(-damping * h);
            x += v * h;
        }
        if (std::fabs(target) < 1e-5f && std::fabs(x) < 1e-5f && std::fabs(v) < 1e-4f) x = v = 0.0f;
    };
    const auto posOf = [](const XMFLOAT4X4& m) { return XMFLOAT3{m._41, m._42, m._43}; };
    const auto forwardOf = [](const XMFLOAT4X4& m) {
        const float len = std::sqrt(m._31 * m._31 + m._32 * m._32 + m._33 * m._33);
        return len > 1e-6f ? XMFLOAT3{m._31 / len, m._32 / len, m._33 / len} : XMFLOAT3{0, 0, 1};
    };

    for (auto& n : arcSecondary_->nodes) {
        if (n.bone < 0 || n.bone >= (int)bones_.size()) continue;
        const bool enabled = n.kind == ArcBodyClass::Breast ? arcPhysicsOptions_.breast :
                             n.kind == ArcBodyClass::Hair ? arcPhysicsOptions_.hair :
                             n.kind == ArcBodyClass::Clothing ? arcPhysicsOptions_.clothing : false;
        if (!enabled) {
            n.initialized = false;
            n.a = n.b = n.va = n.vb = 0.0f;
            continue;
        }

        const int parent = model_->bones[(size_t)n.bone].parentIndex;
        const XMFLOAT4X4& parentWorld = (parent >= 0 && parent < (int)bones_.size() && parent != n.bone)
                                          ? bones_[(size_t)parent].world : root_;
        const XMFLOAT3 p = posOf(parentWorld);
        const XMFLOAT3 forward = forwardOf(parentWorld);
        if (!n.initialized) {
            n.lastParentPos = p;
            n.lastParentForward = forward;
            n.lastParentVelocity = {0, 0, 0};
            n.initialized = true;
            continue;
        }

        XMFLOAT3 velocity{(p.x - n.lastParentPos.x) / dt, (p.y - n.lastParentPos.y) / dt,
                          (p.z - n.lastParentPos.z) / dt};
        XMFLOAT3 accel{(velocity.x - n.lastParentVelocity.x) / dt,
                       (velocity.y - n.lastParentVelocity.y) / dt,
                       (velocity.z - n.lastParentVelocity.z) / dt};
        const float invScale = 1.0f / arcSecondary_->modelScale;
        const auto safeAccel = [invScale](float a) {
            return std::isfinite(a) ? std::clamp(a * invScale, -600.0f, 600.0f) : 0.0f;
        };
        accel.x = safeAccel(accel.x);
        accel.y = safeAccel(accel.y);
        accel.z = safeAccel(accel.z);
        const XMFLOAT3 forwardRate{(forward.x - n.lastParentForward.x) / dt,
                                   (forward.y - n.lastParentForward.y) / dt,
                                   (forward.z - n.lastParentForward.z) / dt};
        n.lastParentPos = p;
        n.lastParentVelocity = velocity;
        n.lastParentForward = forward;

        float strength = n.kind == ArcBodyClass::Breast ? arcPhysicsOptions_.breastStrength :
                         n.kind == ArcBodyClass::Hair ? arcPhysicsOptions_.hairStrength :
                                                       arcPhysicsOptions_.clothingStrength;
        strength = std::clamp(strength, 0.0f, 2.0f);
        if (!std::isfinite(strength) || strength <= 0.0f) {
            n.a = n.b = n.va = n.vb = 0.0f;
            continue;
        }

        XMFLOAT4X4& local = bones_[(size_t)n.bone].local;
        const float tx = local._41, ty = local._42, tz = local._43;
        if (n.kind == ArcBodyClass::Breast) {
            const float targetY = std::clamp((-accel.y * 0.00045f - forwardRate.y * 0.020f) * strength,
                                             -0.16f * strength, 0.16f * strength);
            const float targetZ = std::clamp((-accel.z * 0.00030f - forwardRate.y * 0.012f) * strength,
                                             -0.12f * strength, 0.12f * strength);
            spring(n.a, n.va, targetY, 42.0f, 7.5f);
            spring(n.b, n.vb, targetZ, 38.0f, 7.0f);
            XMFLOAT4X4 adjusted;
            XMStoreFloat4x4(&adjusted, XMMatrixMultiply(
                XMMatrixRotationRollPitchYaw(std::clamp(-n.b * 0.35f, -0.07f, 0.07f), 0.0f, 0.0f),
                XMLoadFloat4x4(&local)));
            adjusted._41 = tx;
            adjusted._42 = ty + n.a * arcSecondary_->modelScale;
            adjusted._43 = tz + n.b * arcSecondary_->modelScale;
            local = adjusted;
        } else {
            const float limit = (n.kind == ArcBodyClass::Hair ? 0.30f : 0.38f) * strength;
            const float gain = n.kind == ArcBodyClass::Hair ? 0.00085f : 0.00105f;
            const float targetPitch = std::clamp((-accel.z * gain - forwardRate.y * 0.045f) * strength, -limit, limit);
            const float targetRoll = std::clamp((accel.x * gain + forwardRate.x * 0.040f) * strength, -limit, limit);
            const float stiffness = n.kind == ArcBodyClass::Hair ? 19.0f : 15.0f;
            const float damping = n.kind == ArcBodyClass::Hair ? 5.2f : 4.5f;
            spring(n.a, n.va, targetPitch, stiffness, damping);
            spring(n.b, n.vb, targetRoll, stiffness, damping);
            XMFLOAT4X4 adjusted;
            XMStoreFloat4x4(&adjusted, XMMatrixMultiply(
                XMMatrixRotationRollPitchYaw(n.a, 0.0f, n.b), XMLoadFloat4x4(&local)));
            adjusted._41 = tx; adjusted._42 = ty; adjusted._43 = tz;
            local = adjusted;
        }

        UpdateWorld(n.bone);
        std::vector<int> stack(children_[(size_t)n.bone].begin(), children_[(size_t)n.bone].end());
        while (!stack.empty()) {
            const int child = stack.back();
            stack.pop_back();
            if (child < 0 || child >= (int)bones_.size()) continue;
            if (child < (int)arcSecondary_->physicsDriven.size() && arcSecondary_->physicsDriven[(size_t)child])
                continue;
            UpdateWorld(child);
            for (int grandChild : children_[(size_t)child]) stack.push_back(grandChild);
        }
    }
}

XMFLOAT3 ModelInstance::BoneWorldPosition(int bone) const {""")

# Persist and expose the adaptive profile. Defaults favour quality but Restore Original is one click.
replace("src/app/Settings.h",
        "    int arcPhysicsPreset = 0;",
        """    int arcPhysicsPreset = 0;
    bool arcAdaptivePhysics = true;
    bool arcPhysicsAutoRecovery = true;
    bool arcBreastPhysics = true, arcHairPhysics = true, arcClothingPhysics = true;
    bool arcPhysicsStabilityGuard = true, arcPhysicsCcd = true;
    float arcBreastStrength = 1.15f, arcHairStrength = 1.0f, arcClothingStrength = 1.0f;
    float arcPhysicsDampingScale = 1.0f;
    float arcPhysicsMaxLinearVelocity = 120.0f, arcPhysicsMaxAngularVelocity = 18.0f;""")
replace("src/app/Settings.cpp",
        '        if (key == "arcPhysicsPreset") { if (ParseInt(value, i)) arcPhysicsPreset = std::clamp(i, 0, 3); continue; }',
        '''        if (key == "arcPhysicsPreset") { if (ParseInt(value, i)) arcPhysicsPreset = std::clamp(i, 0, 3); continue; }
        if (key == "arcAdaptivePhysics") { if (ParseBool(value, b)) arcAdaptivePhysics = b; continue; }
        if (key == "arcPhysicsAutoRecovery") { if (ParseBool(value, b)) arcPhysicsAutoRecovery = b; continue; }
        if (key == "arcBreastPhysics") { if (ParseBool(value, b)) arcBreastPhysics = b; continue; }
        if (key == "arcHairPhysics") { if (ParseBool(value, b)) arcHairPhysics = b; continue; }
        if (key == "arcClothingPhysics") { if (ParseBool(value, b)) arcClothingPhysics = b; continue; }
        if (key == "arcPhysicsStabilityGuard") { if (ParseBool(value, b)) arcPhysicsStabilityGuard = b; continue; }
        if (key == "arcPhysicsCcd") { if (ParseBool(value, b)) arcPhysicsCcd = b; continue; }
        if (key == "arcBreastStrength") { if (ParseFloat(value, f)) arcBreastStrength = std::clamp(f, 0.0f, 2.0f); continue; }
        if (key == "arcHairStrength") { if (ParseFloat(value, f)) arcHairStrength = std::clamp(f, 0.0f, 2.0f); continue; }
        if (key == "arcClothingStrength") { if (ParseFloat(value, f)) arcClothingStrength = std::clamp(f, 0.0f, 2.0f); continue; }
        if (key == "arcPhysicsDampingScale") { if (ParseFloat(value, f)) arcPhysicsDampingScale = std::clamp(f, 0.5f, 1.5f); continue; }
        if (key == "arcPhysicsMaxLinearVelocity") { if (ParseFloat(value, f)) arcPhysicsMaxLinearVelocity = std::clamp(f, 10.0f, 500.0f); continue; }
        if (key == "arcPhysicsMaxAngularVelocity") { if (ParseFloat(value, f)) arcPhysicsMaxAngularVelocity = std::clamp(f, 2.0f, 80.0f); continue; }''')
replace("src/app/Settings.cpp",
        '''    std::fprintf(f, "arcFilmic=%d\\narcGtao=%d\\narcPhysicsPreset=%d\\narcEnhancedSsao=%d\\n", arcFilmic ? 1 : 0, arcGtao ? 1 : 0, arcPhysicsPreset, arcEnhancedSsao ? 1 : 0);''',
        '''    std::fprintf(f, "arcFilmic=%d\\narcGtao=%d\\narcPhysicsPreset=%d\\narcEnhancedSsao=%d\\n", arcFilmic ? 1 : 0, arcGtao ? 1 : 0, arcPhysicsPreset, arcEnhancedSsao ? 1 : 0);
    std::fprintf(f, "arcAdaptivePhysics=%d\\narcPhysicsAutoRecovery=%d\\narcBreastPhysics=%d\\narcHairPhysics=%d\\narcClothingPhysics=%d\\n",
                 arcAdaptivePhysics ? 1 : 0, arcPhysicsAutoRecovery ? 1 : 0, arcBreastPhysics ? 1 : 0,
                 arcHairPhysics ? 1 : 0, arcClothingPhysics ? 1 : 0);
    std::fprintf(f, "arcPhysicsStabilityGuard=%d\\narcPhysicsCcd=%d\\narcBreastStrength=%.3f\\narcHairStrength=%.3f\\narcClothingStrength=%.3f\\n",
                 arcPhysicsStabilityGuard ? 1 : 0, arcPhysicsCcd ? 1 : 0, arcBreastStrength, arcHairStrength, arcClothingStrength);
    std::fprintf(f, "arcPhysicsDampingScale=%.3f\\narcPhysicsMaxLinearVelocity=%.3f\\narcPhysicsMaxAngularVelocity=%.3f\\n",
                 arcPhysicsDampingScale, arcPhysicsMaxLinearVelocity, arcPhysicsMaxAngularVelocity);''')

# Arc Enhanced UI: one place for solver quality, adaptive recovery and category tuning.
replace("src/app/UiStudio.cpp",
        '''        const char* arcPhysicsNames[] = {"Standard (120 Hz)", "Balanced (120 Hz)", "High Quality (240 Hz)", "Cinematic (240 Hz)"};
        if (ImGui::Combo("Physics preset", &settings_.arcPhysicsPreset, arcPhysicsNames, 4)) {
            settings_.highPrecisionPhysics = settings_.arcPhysicsPreset != 0;
            d.physicsFrame = -1.0f;
            changed = true;
        }''',
        '''        bool physicsChanged = false;
        ImGui::Separator();
        ImGui::TextUnformatted("Physics");
        const char* engineNames[] = {"Original", "Adaptive", "Recovery"};
        int engine = !settings_.arcAdaptivePhysics ? 0 : settings_.arcPhysicsAutoRecovery ? 2 : 1;
        if (ImGui::Combo("Engine", &engine, engineNames, 3)) {
            settings_.arcAdaptivePhysics = engine != 0;
            settings_.arcPhysicsAutoRecovery = engine == 2;
            physicsChanged = true;
        }
        int quality = settings_.arcPhysicsPreset == 3 ? 2 : settings_.arcPhysicsPreset == 2 ? 1 : 0;
        const char* qualityNames[] = {"Standard (120 Hz)", "High (240 Hz)", "Cinematic (240 Hz)"};
        if (ImGui::Combo("Quality", &quality, qualityNames, 3)) {
            settings_.arcPhysicsPreset = quality == 2 ? 3 : quality == 1 ? 2 : 0;
            settings_.highPrecisionPhysics = quality != 0;
            physicsChanged = true;
        }
        if (ImGui::CollapsingHeader("Advanced physics")) {
            physicsChanged |= ImGui::Checkbox("Breast physics", &settings_.arcBreastPhysics);
            if (settings_.arcBreastPhysics) {
                ImGui::SetNextItemWidth(220.0f);
                physicsChanged |= ImGui::SliderFloat("Breast strength", &settings_.arcBreastStrength, 0.0f, 2.0f, "%.2f");
            }
            physicsChanged |= ImGui::Checkbox("Hair physics", &settings_.arcHairPhysics);
            if (settings_.arcHairPhysics) {
                ImGui::SetNextItemWidth(220.0f);
                physicsChanged |= ImGui::SliderFloat("Hair strength", &settings_.arcHairStrength, 0.0f, 2.0f, "%.2f");
            }
            physicsChanged |= ImGui::Checkbox("Clothing physics", &settings_.arcClothingPhysics);
            if (settings_.arcClothingPhysics) {
                ImGui::SetNextItemWidth(220.0f);
                physicsChanged |= ImGui::SliderFloat("Clothing strength", &settings_.arcClothingStrength, 0.0f, 2.0f, "%.2f");
            }
            ImGui::SetNextItemWidth(220.0f);
            physicsChanged |= ImGui::SliderFloat("Damping scale", &settings_.arcPhysicsDampingScale, 0.5f, 1.5f, "%.2f");
            physicsChanged |= ImGui::Checkbox("Stability guard", &settings_.arcPhysicsStabilityGuard);
            physicsChanged |= ImGui::Checkbox("Continuous collision detection", &settings_.arcPhysicsCcd);
        }
        if (ImGui::Button("Restore Defaults")) {
            settings_.arcPhysicsPreset = 0;
            settings_.highPrecisionPhysics = false;
            settings_.arcAdaptivePhysics = false;
            settings_.arcPhysicsAutoRecovery = false;
            settings_.arcBreastPhysics = true;
            settings_.arcHairPhysics = true;
            settings_.arcClothingPhysics = true;
            settings_.arcPhysicsStabilityGuard = true;
            settings_.arcPhysicsCcd = false;
            settings_.arcBreastStrength = 1.15f;
            settings_.arcHairStrength = 1.0f;
            settings_.arcClothingStrength = 1.0f;
            settings_.arcPhysicsDampingScale = 1.0f;
            physicsChanged = true;
        }
        ImGui::TextDisabled("Recovery only augments missing secondary motion.");
        if (physicsChanged) {
            d.physicsFrame = -1.0f;
            changed = true;
        }''')

# Viewport and Studio offline renders share exactly the same adaptive configuration.
replace("src/app/UiStudio.cpp",
        "        inst.SetPhysicsPrecisionPreset(settings_.highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);",
        """        inst.SetPhysicsPrecisionPreset(settings_.highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);
        ArcPhysicsOptions arcPhysics;
        arcPhysics.enabled = settings_.arcAdaptivePhysics;
        arcPhysics.autoRecovery = settings_.arcPhysicsAutoRecovery;
        arcPhysics.breast = settings_.arcBreastPhysics;
        arcPhysics.hair = settings_.arcHairPhysics;
        arcPhysics.clothing = settings_.arcClothingPhysics;
        arcPhysics.stabilityGuard = settings_.arcPhysicsStabilityGuard;
        arcPhysics.continuousCollision = settings_.arcPhysicsCcd;
        arcPhysics.offline = offline_.mode != OfflineMode::None;
        arcPhysics.breastStrength = settings_.arcBreastStrength;
        arcPhysics.hairStrength = settings_.arcHairStrength;
        arcPhysics.clothingStrength = settings_.arcClothingStrength;
        arcPhysics.dampingScale = settings_.arcPhysicsDampingScale;
        arcPhysics.maxLinearVelocity = settings_.arcPhysicsMaxLinearVelocity;
        arcPhysics.maxAngularVelocity = settings_.arcPhysicsMaxAngularVelocity;
        inst.SetArcPhysicsOptions(arcPhysics);""")

# Play mode parity for the center character and extras.
replace("src/app/App.cpp",
        "                inst->SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);",
        """                inst->SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);
                ArcPhysicsOptions arcPhysics;
                arcPhysics.enabled = settings_.arcAdaptivePhysics;
                arcPhysics.autoRecovery = settings_.arcPhysicsAutoRecovery;
                arcPhysics.breast = settings_.arcBreastPhysics;
                arcPhysics.hair = settings_.arcHairPhysics;
                arcPhysics.clothing = settings_.arcClothingPhysics;
                arcPhysics.stabilityGuard = settings_.arcPhysicsStabilityGuard;
                arcPhysics.continuousCollision = settings_.arcPhysicsCcd;
                arcPhysics.breastStrength = settings_.arcBreastStrength;
                arcPhysics.hairStrength = settings_.arcHairStrength;
                arcPhysics.clothingStrength = settings_.arcClothingStrength;
                arcPhysics.dampingScale = settings_.arcPhysicsDampingScale;
                arcPhysics.maxLinearVelocity = settings_.arcPhysicsMaxLinearVelocity;
                arcPhysics.maxAngularVelocity = settings_.arcPhysicsMaxAngularVelocity;
                inst->SetArcPhysicsOptions(arcPhysics);""")
replace("src/app/App.cpp",
        "    ch.SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);",
        """    ch.SetPhysicsPrecisionPreset(highPrecisionPhysics ? std::max(1, settings_.arcPhysicsPreset) : 0);
    ArcPhysicsOptions arcPhysics;
    arcPhysics.enabled = settings_.arcAdaptivePhysics;
    arcPhysics.autoRecovery = settings_.arcPhysicsAutoRecovery;
    arcPhysics.breast = settings_.arcBreastPhysics;
    arcPhysics.hair = settings_.arcHairPhysics;
    arcPhysics.clothing = settings_.arcClothingPhysics;
    arcPhysics.stabilityGuard = settings_.arcPhysicsStabilityGuard;
    arcPhysics.continuousCollision = settings_.arcPhysicsCcd;
    arcPhysics.breastStrength = settings_.arcBreastStrength;
    arcPhysics.hairStrength = settings_.arcHairStrength;
    arcPhysics.clothingStrength = settings_.arcClothingStrength;
    arcPhysics.dampingScale = settings_.arcPhysicsDampingScale;
    arcPhysics.maxLinearVelocity = settings_.arcPhysicsMaxLinearVelocity;
    arcPhysics.maxAngularVelocity = settings_.arcPhysicsMaxAngularVelocity;
    ch.SetArcPhysicsOptions(arcPhysics);""")

replace("src/studio/PhysicsBake.h",
        '#include "anim/Motion.h"',
        '#include "anim/ArcPhysics.h"\n#include "anim/Motion.h"')

# Physics bake carries the same profile and uses a longer preroll for Cinematic.
replace("src/studio/PhysicsBake.h",
        "    int arcPhysicsPreset = 0;",
        "    int arcPhysicsPreset = 0;\n    ArcPhysicsOptions arcPhysics;")
replace("src/app/UiStudioBake.cpp",
        "    o.arcPhysicsPreset = settings_.arcPhysicsPreset;",
        """    o.arcPhysicsPreset = settings_.arcPhysicsPreset;
    o.preroll = settings_.arcPhysicsPreset == 3 ? 90 : 60;
    o.arcPhysics.enabled = settings_.arcAdaptivePhysics;
    o.arcPhysics.autoRecovery = settings_.arcPhysicsAutoRecovery;
    o.arcPhysics.breast = settings_.arcBreastPhysics;
    o.arcPhysics.hair = settings_.arcHairPhysics;
    o.arcPhysics.clothing = settings_.arcClothingPhysics;
    o.arcPhysics.stabilityGuard = settings_.arcPhysicsStabilityGuard;
    o.arcPhysics.continuousCollision = settings_.arcPhysicsCcd;
    o.arcPhysics.offline = true;
    o.arcPhysics.breastStrength = settings_.arcBreastStrength;
    o.arcPhysics.hairStrength = settings_.arcHairStrength;
    o.arcPhysics.clothingStrength = settings_.arcClothingStrength;
    o.arcPhysics.dampingScale = settings_.arcPhysicsDampingScale;
    o.arcPhysics.maxLinearVelocity = settings_.arcPhysicsMaxLinearVelocity;
    o.arcPhysics.maxAngularVelocity = settings_.arcPhysicsMaxAngularVelocity;""")
replace("src/studio/PhysicsBake.cpp",
        "    inst.SetPhysicsPrecisionPreset(options.highPrecisionPhysics ? std::max(1, options.arcPhysicsPreset) : 0);",
        """    inst.SetPhysicsPrecisionPreset(options.highPrecisionPhysics ? std::max(1, options.arcPhysicsPreset) : 0);
    inst.SetArcPhysicsOptions(options.arcPhysics);""")


# V17.9.2: clothing is a group within Morphs, not an inspector tab.
replace("src/app/UiStudioPose.cpp",
        "    std::vector<int> slots[4];",
        "    std::vector<int> slots[6];")
replace("src/app/UiStudioPose.cpp",
        "        slots[MorphPanelSlot(pmx.morphs[i].panel)].push_back((int)i);",
        """        std::string name = pmx.morphs[i].name + " " + pmx.morphs[i].nameEn;
        for (char& ch : name) if (ch >= 'A' && ch <= 'Z') ch += 'a' - 'A';
        bool clothing = false;
        for (const char* token : {\"panty\", \"panties\", \"underwear\", \"lingerie\", \"bra_\", \"bra \", \"[off]bra\", \"[on]bra\", \"bikini\", \"swimsuit\", \"stocking\", \"tights\", \"bodysuit\", \"corset\", \"harness\", \"bondage\", \"garter\", \"shorts\", \"belt\", \"choker\", \"necklace\", \"earring\", \"sleeve\", \"cape\", \"hood\", \"veil\", \"uniform\", \"下着\", \"パンツ\", \"ブラジャー\", \"水着\", \"ストッキング\", \"内衣\", \"内裤\", \"泳衣\", \"бельё\", \"белье\", \"трус\", \"лифчик\", \"купальник\", \"чулк\", \"cloth\", \"outfit\", \"costume\", \"dress\", \"skirt\", \"shirt\", \"jacket\", \"coat\", \"pants\", \"trousers\", \"shoe\", \"boot\", \"sock\", \"glove\", \"hat\", \"ribbon\", \"accessory\", \"accessories\", \"suit\", \"armor\", \"armour\", \"bodice\", \"leotard\", \"vest\", \"blouse\", \"trenchcoat\", \"cardigan\", \"sweater\", \"hoodie\", \"sandal\", \"heel\", \"bracelet\", \"anklet\", \"headband\", \"hairpin\", \"衣類\", \"装飾品\", \"饰品\", \"配饰\", \"аксессуар\", \"衣装\", \"服\", \"スカート\", \"靴\", \"帽子\", \"衣服\", \"裙\", \"鞋\", \"одеж\", \"костюм\", \"юбк\", \"обув\", \"плать\", \"куртк\", \"перчат\", \"clothing\", \"clothes\", \"garment\", \"garments\", \"apparel\", \"attire\", \"overcoat\", \"raincoat\", \"parka\", \"poncho\", \"cloak\", \"mantle\", \"jumper\", \"pullover\", \"sweatshirt\", \"tshirt\", \"t-shirt\", \"tanktop\", \"tank_top\", \"camisole\", \"tunic\", \"waistcoat\", \"bolero\", \"upperwear\", \"miniskirt\", \"jeans\", \"leggings\", \"culottes\", \"bottomwear\", \"gown\", \"sundress\", \"jumpsuit\", \"romper\", \"overalls\", \"dungarees\", \"catsuit\", \"unitard\", \"tuxedo\", \"blazer\", \"breastplate\", \"bustier\", \"underpants\", \"briefs\", \"knickers\", \"boxer\", \"boxers\", \"brassiere\", \"bralette\", \"swimwear\", \"swimdress\", \"trunks\", \"sarong\", \"stockings\", \"pantyhose\", \"socks\", \"kneehigh\", \"thighhigh\", \"legwarmer\", \"shoes\", \"footwear\", \"boots\", \"sandals\", \"slipper\", \"slippers\", \"sneaker\", \"sneakers\", \"loafer\", \"heels\", \"pumps\", \"bonnet\", \"beret\", \"helmet\", \"headwear\", \"tiara\", \"crown\", \"scarf\", \"shawl\", \"muffler\", \"necktie\", \"bowtie\", \"gloves\", \"mitten\", \"mittens\", \"buckle\", \"suspenders\", \"braces\", \"pendant\", \"earrings\", \"bangle\", \"brooch\", \"hairclip\", \"cuff\", \"collar\", \"lapel\", \"zipper\", \"pocket\", \"hem\", \"strap\", \"shoulderpad\", \"epaulette\", \"apron\", \"上着\", \"上衣\", \"トップス\", \"ボトム\", \"ボトムス\", \"パンティ\", \"パンティー\", \"ショーツ\", \"肌着\", \"インナー\", \"アウター\", \"シャツ\", \"ブラウス\", \"Ｔシャツ\", \"Tシャツ\", \"キャミソール\", \"タンクトップ\", \"セーター\", \"ニット\", \"カーディガン\", \"パーカー\", \"ジャケット\", \"コート\", \"マント\", \"ケープ\", \"ポンチョ\", \"ベスト\", \"チョッキ\", \"ズボン\", \"ジーンズ\", \"デニム\", \"スラックス\", \"ミニスカ\", \"ワンピース\", \"ドレス\", \"スーツ\", \"制服\", \"着物\", \"浴衣\", \"袴\", \"帯\", \"ビキニ\", \"レオタード\", \"ボディスーツ\", \"タイツ\", \"靴下\", \"ソックス\", \"ニーソ\", \"ニーハイ\", \"ガーター\", \"ブーツ\", \"サンダル\", \"スニーカー\", \"ヒール\", \"キャップ\", \"フード\", \"ヘルメット\", \"手袋\", \"グローブ\", \"ベルト\", \"リボン\", \"ネクタイ\", \"蝶ネクタイ\", \"マフラー\", \"スカーフ\", \"アクセサリー\", \"アクセサリ\", \"アクセ\", \"イヤリング\", \"ピアス\", \"ネックレス\", \"チョーカー\", \"ブレスレット\", \"指輪\", \"髪飾り\", \"ヘアピン\", \"袖\", \"襟\", \"裾\", \"ボタン\", \"ファスナー\", \"ポケット\", \"肩紐\", \"肩ひも\", \"エプロン\", \"鎧\", \"甲冑\", \"服装\", \"服裝\", \"衣裝\", \"外套\", \"大衣\", \"风衣\", \"風衣\", \"夹克\", \"夾克\", \"衬衫\", \"襯衫\", \"毛衣\", \"卫衣\", \"衛衣\", \"背心\", \"吊带\", \"吊帶\", \"裤子\", \"褲子\", \"长裤\", \"長褲\", \"短裤\", \"短褲\", \"牛仔裤\", \"牛仔褲\", \"裙子\", \"短裙\", \"连衣裙\", \"連衣裙\", \"礼服\", \"禮服\", \"西装\", \"西裝\", \"內衣\", \"內褲\", \"文胸\", \"胸罩\", \"泳装\", \"泳裝\", \"比基尼\", \"袜子\", \"襪子\", \"丝袜\", \"絲襪\", \"连裤袜\", \"連褲襪\", \"鞋子\", \"靴子\", \"凉鞋\", \"涼鞋\", \"高跟鞋\", \"头盔\", \"頭盔\", \"手套\", \"腰带\", \"腰帶\", \"领带\", \"領帶\", \"围巾\", \"圍巾\", \"披风\", \"披風\", \"飾品\", \"配飾\", \"耳环\", \"耳環\", \"项链\", \"項鏈\", \"手链\", \"手鏈\", \"戒指\", \"发饰\", \"髮飾\", \"袖子\", \"衣领\", \"衣領\", \"纽扣\", \"紐扣\", \"拉链\", \"拉鏈\", \"围裙\", \"圍裙\", \"盔甲\", \"의상\", \"상의\", \"하의\", \"외투\", \"코트\", \"재킷\", \"자켓\", \"셔츠\", \"블라우스\", \"티셔츠\", \"스웨터\", \"후드\", \"조끼\", \"바지\", \"청바지\", \"반바지\", \"치마\", \"스커트\", \"원피스\", \"드레스\", \"정장\", \"교복\", \"속옷\", \"팬티\", \"브라\", \"브래지어\", \"수영복\", \"비키니\", \"스타킹\", \"양말\", \"신발\", \"부츠\", \"샌들\", \"구두\", \"모자\", \"장갑\", \"벨트\", \"넥타이\", \"스카프\", \"목걸이\", \"귀걸이\", \"팔찌\", \"반지\", \"액세서리\", \"악세사리\", \"장신구\", \"소매\", \"옷깃\", \"단추\", \"지퍼\", \"앞치마\", \"갑옷\", \"одежда\", \"куртка\", \"пальто\", \"плащ\", \"накидка\", \"рубашка\", \"блузка\", \"футболка\", \"майка\", \"свитер\", \"джемпер\", \"кардиган\", \"толстовка\", \"худи\", \"жилет\", \"брюки\", \"штаны\", \"джинсы\", \"шорты\", \"юбка\", \"платье\", \"сарафан\", \"комбинезон\", \"униформа\", \"трусы\", \"трусики\", \"бюстгальтер\", \"плавки\", \"чулки\", \"колготки\", \"носки\", \"гольфы\", \"обувь\", \"сапоги\", \"ботинки\", \"туфли\", \"кроссовки\", \"сандалии\", \"тапочки\", \"шляпа\", \"кепка\", \"шапка\", \"капюшон\", \"перчатки\", \"варежки\", \"ремень\", \"пояс\", \"галстук\", \"шарф\", \"платок\", \"украшение\", \"серьги\", \"ожерелье\", \"браслет\", \"кольцо\", \"брошь\", \"заколка\", \"рукав\", \"воротник\", \"манжета\", \"пуговица\", \"молния\", \"карман\", \"фартук\", \"броня\", \"доспех\"}) {
            if (name.find(token) != std::string::npos) { clothing = true; break; }
        }
        // Short aliases are restricted to explicit toggle forms to avoid substring collisions.
        for (const char* token : {"braoff", "braon", "bra off", "bra on", "ブラoff", "ブラon", "ブラ off", "ブラ on", "capoff", "capon", "ringoff", "ringon"}) {
            if (name.find(token) != std::string::npos) { clothing = true; break; }
        }
        bool tattoo = false;
        for (const char* token : {"tattoo", "bitch marking", "body marking", "skin marking", "body paint", "bodypaint", "temporary tattoo", "タトゥー", "刺青", "入れ墨", "纹身", "紋身", "тату", "татуировка"}) {
            if (name.find(token) != std::string::npos) { tattoo = true; break; }
        }
        const int panel = MorphPanelSlot(pmx.morphs[i].panel);
        slots[tattoo ? 4 : clothing ? 3 : (panel == 3 ? 5 : panel)].push_back((int)i);""")
replace("src/app/UiStudioPose.cpp",
        "    for (int s = 0; s < 4; ++s) {",
        "    for (int s = 0; s < 6; ++s) {")
replace("src/app/UiStudioPose.cpp",
        "Tr(kMorphPanelNames[s]), (int)slots[s].size()",
        "(s == 3 ? \"Clothing\" : s == 4 ? \"Tattoo\" : Tr(kMorphPanelNames[s == 5 ? 3 : s])), (int)slots[s].size()")
replace("src/app/UiStudioPose.cpp",
        "slots[2].empty() && slots[3].empty()",
        "slots[2].empty() && slots[3].empty() && slots[4].empty() && slots[5].empty()")

# V17.9.3: bounded automatic physics trace; no UI or settings changes.
replace("src/anim/Physics.cpp",
        "    int arcPreset = 0;",
        "    unsigned arcTraceSamples = 0;\n    int arcPreset = 0;")
replace("src/anim/Physics.cpp",
        "    out.clear();\n    for (const Impl::Body& b : impl_->bodies) {",
        """    out.clear();
    const unsigned sample = impl_->arcTraceSamples++;
    const bool trace = sample < 600 && sample % 30 == 0;
    if (trace) LOG_INFO("ArcTrace world=%p sample=%u bodies=%d", (void*)impl_.get(), sample, (int)impl_->bodies.size());
    if (trace) {
        for (size_t i = 0; i < impl_->bodies.size(); ++i) {
            const auto& b = impl_->bodies[i];
            if (b.mode == 0) continue;
            const auto& t = b.rb->getWorldTransform();
            const auto p = t.getOrigin();
            const auto q = t.getRotation();
            LOG_INFO("ArcTrace body=%d bone=%d mode=%d p=%.5f,%.5f,%.5f q=%.5f,%.5f,%.5f,%.5f",
                     (int)i, b.bone, (int)b.mode, (double)p.x(), (double)p.y(), (double)p.z(),
                     (double)q.x(), (double)q.y(), (double)q.z(), (double)q.w());
        }
    }
    for (const Impl::Body& b : impl_->bodies) {""")
replace("src/anim/ModelInstance.h",
        "    void RunPhysics(float dt);",
        "    unsigned arcTracePoseSamples_ = 0;\n    void RunPhysics(float dt);")
replace("src/anim/ModelInstance.cpp",
        "    if (physicsEnabled_ && physics_ && physics_->HasDynamicBodies()) RunPhysics(physicsDt);",
        """    physicsResult_.assign(n, -1);
    const bool arcTrace = physicsEnabled_ && physics_ && physics_->HasDynamicBodies() && arcTracePoseSamples_ < 600 && arcTracePoseSamples_ % 30 == 0;
    if (physicsEnabled_ && physics_ && physics_->HasDynamicBodies()) ++arcTracePoseSamples_;
    if (physicsEnabled_ && physics_ && physics_->HasDynamicBodies()) RunPhysics(physicsDt);""")
replace("src/anim/ModelInstance.cpp",
        "    for (size_t i = afterPhysicsBegin_; i < order_.size(); ++i) EvaluateAppendAndIk(order_[i]);",
        """    const auto arcTraceBones = [&](const char* stage) {
        if (!arcTrace) return;
        for (int i = 0; i < n; ++i) {
            if (physicsResult_[i] < 0) continue;
            const auto& w = bones_[i].world;
            XMFLOAT4 qr;
            XMStoreFloat4(&qr, XMQuaternionRotationMatrix(XMLoadFloat4x4(&w)));
            LOG_INFO("ArcTrace model=%p sample=%u stage=%s bone=%d name=%s p=%.5f,%.5f,%.5f q=%.5f,%.5f,%.5f,%.5f",
                     (void*)this, arcTracePoseSamples_-1, stage, i, pbones[i].name.c_str(),
                     w._41,w._42,w._43,qr.x,qr.y,qr.z,qr.w);
        }
    };
    arcTraceBones("before-post");
    for (size_t i = afterPhysicsBegin_; i < order_.size(); ++i) EvaluateAppendAndIk(order_[i]);
    arcTraceBones("after-post");""")

# V18.1: opt-in legacy PMX material shading, reversible via Arc Enhanced.
replace("src/app/Settings.h",
        "    bool arcEnhancedSsao = true;",
        "    bool arcEnhancedSsao = true;\n    int arcMaterialMode = 0;")
replace("src/render/RenderTypes.h",
        "    bool arcEnhancedSsao = true;",
        "    bool arcEnhancedSsao = true;\n    int arcMaterialMode = 0;")
replace("src/app/Settings.cpp",
        "        if (key == \"arcFilmic\") { if (ParseBool(value, b)) arcFilmic = b; continue; }",
        "        if (key == \"arcMaterialMode\") { if (ParseInt(value, i)) arcMaterialMode = std::clamp(i, 0, 2); continue; }\n        if (key == \"arcFilmic\") { if (ParseBool(value, b)) arcFilmic = b; continue; }")
replace("src/app/Settings.cpp",
        "    std::fprintf(f, \"arcOriginalRt=%d\\n\", arcOriginalRt ? 1 : 0);",
        "    std::fprintf(f, \"arcMaterialMode=%d\\n\", arcMaterialMode);\n    std::fprintf(f, \"arcOriginalRt=%d\\n\", arcOriginalRt ? 1 : 0);")
replace("src/app/App.cpp",
        "    rs.arcEnhancedSsao = settings_.arcEnhancedSsao;",
        "    rs.arcEnhancedSsao = settings_.arcEnhancedSsao;\n    rs.arcMaterialMode = settings_.arcMaterialMode;")
replace("src/app/UiStudio.cpp",
        "        changed |= ImGui::Checkbox(\"Filmic tone mapping\", &settings_.arcFilmic);",
        "        changed |= ImGui::Checkbox(\"Filmic tone mapping\", &settings_.arcFilmic);\n        const char* materialModes[] = {\"Original\", \"Enhanced\", \"Cinematic\"};\n        changed |= ImGui::Combo(\"Material shading\", &settings_.arcMaterialMode, materialModes, 3);")
replace("src/render/Renderer.cpp",
        "(settings_.ssr && EffectivePath() == RenderPath::RayTraced) ? 1.0f : 0.0f, 0.0f, 0.0f};",
        "(settings_.ssr && EffectivePath() == RenderPath::RayTraced) ? 1.0f : 0.0f, float(settings_.arcMaterialMode), 0.0f};")


# V18.3 Universal Material Rendering: preserve authored toon and PBR paths.

(root / 'src/render/ArcMaterialClass.h').parent.mkdir(parents=True, exist_ok=True)
(root / 'src/render/ArcMaterialClass.h').write_text('#pragma once\n#include <cstdint>\n#include <string>\n#include <initializer_list>\nnamespace mmdx {\nenum class ArcMaterialClass : uint32_t { Generic, Skin, Hair, Cloth, Metal, Glass, Eye, Preserve };\n// No overlap with 0..13 material flags, 16..20 RT flags, or 24..31 model ID.\nconstexpr uint32_t ArcMaterialClassShift = 21;\nconstexpr uint32_t ArcMaterialClassMask = 7u << ArcMaterialClassShift;\ninline ArcMaterialClass ArcClassifyMaterial(const std::string& jp, const std::string& en) {\n    std::string name = jp + " " + en;\n    for (char& c : name) if (c >= \'A\' && c <= \'Z\') c = char(c - \'A\' + \'a\');\n    auto has = [&](std::initializer_list<const char*> names) {\n        for (auto s : names) if (name.find(s) != std::string::npos) return true;\n        return false;\n    };\n    if (has({"eyelash","eyebrow","lash","brow","lineart","outline","shadow","highlight","glow","emissive","decal","眉","まつげ","睫毛","眉毛","影","発光","ресниц","бров","контур"})) return ArcMaterialClass::Preserve;\n    if (has({"iris","pupil","sclera","cornea","eye","瞳","眼球","白目","虹彩","眼睛","глаз","зрач"})) return ArcMaterialClass::Eye;\n    if (has({"glass","lens","crystal","gem","ガラス","玻璃","水晶","стекл","линз","кристалл"})) return ArcMaterialClass::Glass;\n    if (has({"metal","steel","silver","gold","chrome","brass","armor","armour","buckle","chain","金属","鋼","銀","金属","盔甲","鎧","металл","сталь","золото","серебро","броня"})) return ArcMaterialClass::Metal;\n    if (has({"hair","bangs","fringe","ponytail","髪","前髪","毛髪","头发","頭髮","刘海","волос","чёл","челк"})) return ArcMaterialClass::Hair;\n    if (has({"cloth","fabric","dress","skirt","shirt","coat","jacket","pants","glove","stocking","sock","shoe","boot","ribbon","uniform","sleeve","silk","cotton","leather","denim","服","衣装","衣服","布","スカート","シャツ","靴","手袋","裙","袜","襪","皮革","одеж","ткан","плать","юбк","рубаш","куртк","кожан","ботин","перчат"})) return ArcMaterialClass::Cloth;\n    if (has({"skin","face","body","head","neck","hands","arms","legs","ears","肌","素肌","顔","体","皮膚","皮肤","脸","臉","身体","кожа","лицо","тело","рука","нога"})) return ArcMaterialClass::Skin;\n    return ArcMaterialClass::Generic;\n}\ninline uint32_t ArcMaterialBits(ArcMaterialClass c) { return uint32_t(c) << ArcMaterialClassShift; }\n}\n', encoding='utf-8')

replace('src/render/GpuModel.cpp',
        '#include "render/ShaderInterop.h"',
        '#include "render/ShaderInterop.h"\n#include "render/ArcMaterialClass.h"')

replace('src/render/GpuModel.cpp',
        '        c.edgeColor = m.edgeColor;',
        '        c.edgeColor = m.edgeColor;\n        // Classify once at model load, without texture-name or skin-colour assumptions.\n        if (role != ModelRole::Stage) c.flags |= ArcMaterialBits(ArcClassifyMaterial(m.name, m.nameEn));')

replace('src/render/ShaderInterop.h',
        'zw unused',
        'z = Arc material mode, w unused')

replace('shaders/common.hlsli',
        'zw unused',
        'z = Arc material mode, w unused')

replace('shaders/common.hlsli',
        '    return base * strength * kAutoLumGain;\n}',
        '    return base * strength * kAutoLumGain;\n}\n\n// Arc V18.3 shares the same legacy-PMX material parameters in raster, RT and GI.\n// The source texture/alpha, effect flags and authored PBR records stay authoritative.\nstruct ArcMaterial {\n    uint kind;\n    float weight;\n    float rough;\n    float metal;\n    float3 f0;\n};\nArcMaterial ArcMaterialOf(uint flags, float3 spec, float power, float3 albedo, float alpha) {\n    ArcMaterial m;\n    m.kind = (flags >> 21u) & 7u;\n    m.weight = gAutoLumParams.z > 1.5 ? 0.9 : (gAutoLumParams.z > 0.5 ? 0.55 : 0.0);\n    // Stage, emissive, additive, no-depth-write, screen, mirror, preserved decals.\n    if ((flags & (32u | 512u | 1024u | 2048u | 4096u | 8192u)) != 0u || m.kind == 7u)\n        m.weight = 0.0;\n    m.weight *= smoothstep(0.03, 0.65, alpha);\n    // Convert Blinn shininess to a bounded perceptual roughness; blend with category priors.\n    float inferred = clamp(pow(2.0 / (max(power, 0.0) + 2.0), 0.25), 0.24, 0.95);\n    float3 specLin = SrgbToLinear(saturate(spec));\n    float specLum = dot(specLin, float3(0.2126,0.7152,0.0722));\n    m.rough = inferred;\n    m.metal = 0.0;\n    m.f0 = lerp(float3(0.028,0.028,0.028), float3(0.085,0.085,0.085), specLum);\n    if (m.kind == 1u) { m.rough = max(0.53, inferred); m.f0 = 0.032; }\n    else if (m.kind == 2u) { m.rough = clamp(inferred, 0.38, 0.66); m.f0 = 0.055; }\n    else if (m.kind == 3u) { m.rough = max(0.74, inferred); m.f0 = 0.025; }\n    else if (m.kind == 4u) {\n        m.rough = clamp(inferred, 0.28, 0.62);\n        m.metal = lerp(0.48, 0.82, specLum);\n        m.f0 = lerp(float3(0.04,0.04,0.04), max(float3(0.035,0.035,0.035), saturate(albedo)), m.metal);\n    } else if (m.kind == 5u || m.kind == 6u) {\n        m.rough = clamp(inferred, 0.23, 0.40); m.f0 = 0.045;\n    }\n    return m;\n}\nfloat3 ArcSafeNormalize(float3 x) { return x * rsqrt(max(dot(x,x),1e-10)); }\nfloat3 ArcFallbackTangent(float3 n) {\n    float3 axis = abs(n.y) < 0.95 ? float3(0,1,0) : float3(1,0,0);\n    return ArcSafeNormalize(axis - n * dot(axis,n));\n}\nfloat3 ArcFresnel(float3 f0, float vh) {\n    float u = 1.0 - saturate(vh);\n    return f0 + (1.0 - f0) * (u*u*u*u*u);\n}\nfloat ArcReflectivity(ArcMaterial m, float original) {\n    float f = dot(m.f0, float3(0.2126,0.7152,0.0722));\n    return lerp(original, saturate(f * (1.0 - 0.75*m.rough)), m.weight);\n}\n// Geometric specular AA: callers with ray hits use the same material roughness without derivatives.\nfloat ArcFilteredRoughness(float rough, float variance) {\n    return sqrt(saturate(rough * rough + min(max(variance,0.0),0.18)));\n}\nfloat ArcHairLobe(float3 t, float3 n, float3 h, float shift, float exponent) {\n    float3 strand = ArcSafeNormalize(t + n * shift);\n    float th = dot(strand,h);\n    return pow(saturate(1.0-th*th), exponent * 0.5);\n}\n// Added direct response, not a second exposure/whole-model recolouring pass. The original toon\n// diffuse, fill, shadows and effects remain; the legacy Blinn lobe is cross-faded separately.\nfloat3 ArcMaterialDirect(ArcMaterial m, float3 albedo, float3 n, float3 l, float3 v,\n                         float3 tangent, float3 visibility, float flat) {\n    if (m.weight <= 0.0) return 0.0;\n    float nl = dot(n,l);\n    float nv = max(saturate(dot(n,v)),0.02);\n    float3 h = ArcSafeNormalize(l+v);\n    float nh = saturate(dot(n,h));\n    float3 F = ArcFresnel(m.f0,dot(v,h));\n    float a = max(m.rough*m.rough,0.045), a2 = a*a;\n    float d = a2 / max(0.0001, 3.14159265 * pow(1.0 + nh*nh*(a2-1.0),2.0));\n    float k = a*0.5;\n    float gl = saturate(nl) / max(saturate(nl)*(1.0-k)+k,0.001);\n    float gv = nv / max(nv*(1.0-k)+k,0.001);\n    float3 spec = F * d * gl * gv / max(4.0*nv,0.08);\n    // Smooth hair fibres: two shifted longitudinal lobes, one white and one pigment tinted.\n    if (m.kind == 2u) {\n        float e = lerp(55.0,12.0,m.rough);\n        float aLobe = ArcHairLobe(tangent,n,h,0.10,e);\n        float bLobe = ArcHairLobe(tangent,n,h,-0.23,e*0.55);\n        spec = (0.18*aLobe + 0.24*bLobe*lerp(float3(0.25,0.25,0.25),albedo,0.72)) *\n               saturate(nl) * (0.4+0.6*nv) * (0.5+0.5*saturate(dot(n,h)));\n    }\n    float3 scatter = 0.0;\n    // Soft wrap/SSS at the light terminator, attenuated by real visibility. No white ambient lift.\n    if (m.kind == 1u) {\n        float wrap = max(saturate((nl+0.43)/1.43)-saturate(nl),0.0);\n        float back = saturate(-nl)*pow(saturate(dot(-l,v)),3.0)*0.07;\n        scatter = albedo * float3(1.0,0.42,0.25) * (wrap*0.40+back) * (1.0-0.65*flat);\n        spec *= 0.58;\n    } else if (m.kind == 3u) {\n        float sheen = pow(1.0-nh*nh,1.7)*pow(1.0-saturate(dot(v,h)),2.0);\n        scatter = lerp(albedo,float3(0.45,0.45,0.45),0.28)*sheen*saturate(nl)*0.22;\n        spec *= 0.35;\n    } else if (m.kind == 0u) {\n        scatter = albedo * saturate(nl) * 0.12 * (1.0-0.7*flat);\n    }\n    // Reserve diffuse energy for the added specular response, avoid singular grazing highlights.\n    scatter *= (1.0-m.metal)*(1.0-F);\n    float3 key = SrgbToLinear(saturate(gLightColor)) * max(gSunIntensity,0.0);\n    return (min(max(spec,0.0),1.25) + scatter) * saturate(visibility) * key * m.weight;\n}\n')

replace('shaders/mmd.hlsl',
        '    if (gSpecularPower > 0.0) {\n        float3 h = normalize(L + V);\n        c += pow(saturate(dot(h, n)), gSpecularPower) * gSpecular * gLightColor * sh;\n    }\n\n    float3 albedoLin = SrgbToLinear(saturate(albedo));\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;',
        '    ArcMaterial arc = ArcMaterialOf(gFlags, gSpecular, gSpecularPower, SrgbToLinear(saturate(albedo)), alpha);\n    if (gSpecularPower > 0.0) {\n        float3 h = normalize(L + V);\n        c += pow(saturate(dot(h, n)), gSpecularPower) * gSpecular * gLightColor * sh * (1.0-arc.weight);\n    }\n\n    float3 albedoLin = SrgbToLinear(saturate(albedo));\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;\n    // Uniform mode guard avoids extra work in Original; derivatives are not alpha-conditional.\n    if (gAutoLumParams.z > 0.5) {\n    float3 nx = ddx(n), ny = ddy(n);\n    arc.rough = ArcFilteredRoughness(arc.rough, dot(nx,nx)+dot(ny,ny));\n    float3 t, b;\n    PbrTangentFrame(n, i.worldPos, i.uv, t, b);\n    t = dot(b,b) > 1e-6 ? ArcSafeNormalize(b) : ArcFallbackTangent(n);\n    float3 microN = n;\n    // A restrained UV-locked micro-normal only in Cinematic, filtered at pixel footprint.\n    float2 phase = i.uv * 512.0;\n    float footprint = max(length(ddx(phase)),length(ddy(phase)));\n    float grainFilter = 1.0-smoothstep(0.15,0.65,footprint);\n    if (arc.kind == 1u && gAutoLumParams.z > 1.5 && arc.weight > 0.0) {\n        float2 grain = sin(phase * 6.2831853) * cos(phase.yx * 4.712389);\n        float3 across = ArcSafeNormalize(cross(n,t));\n        microN = ArcSafeNormalize(n + (grain.x*t + grain.y*across)*0.025*grainFilter);\n    }\n    color += ArcMaterialDirect(arc, albedoLin, microN, L, V, t, sh, flat);\n    if (arc.weight > 0.0) {\n        float3 f0 = arc.f0 * arc.weight;\n        color += min(PunctualSpecularGGX(i.worldPos,n,V,arc.rough*arc.rough,f0),1.5);\n        color += min(ScreenLightsSpecularGGX(i.worldPos,n,V,arc.rough*arc.rough,f0),1.5);\n    }\n    }')

replace('shaders/mmd.hlsl',
        '    float reflectivity = gReflectivity;\n    if (gFlags & MAT_STAGE)',
        '    float reflectivity = ArcReflectivity(arc, gReflectivity);\n    if (gFlags & MAT_STAGE)')

replace('shaders/mmd.hlsl',
        '    float ao = PbrSlotAo(m.slots[PBR_SLOT_OCCLUSION], uv);',
        '    float ao = PbrSlotAo(m.slots[PBR_SLOT_OCCLUSION], uv);\n    float3 arcDx = ddx(n), arcDy = ddy(n);\n    if (gAutoLumParams.z > 0.5 && !celLike) {\n        float aa = ArcFilteredRoughness(sqrt(rough), dot(arcDx,arcDx)+dot(arcDy,arcDy));\n        rough = max(rough,aa*aa);\n    }')

replace('shaders/mmd.hlsl',
        '    GuideOut o;\n    // alpha = coverage',
        '    if (gPbrActive == 0u && gShading < 0.5) {\n        ArcMaterial arc = ArcMaterialOf(gFlags,gSpecular,gSpecularPower,albedo,alpha);\n        if (arc.weight > 0.0) {\n            rough = lerp(rough,arc.rough,arc.weight);\n            spec = lerp(spec,arc.f0,arc.weight);\n        }\n    }\n    GuideOut o;\n    // alpha = coverage')

replace('shaders/pathtrace.hlsl',
        '    if (g.specularPower > 0.0)\n        c += pow(saturate(dot(normalize(L + V), n)), g.specularPower) * g.specular * gLightColor * sh;\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;',
        '    float3 arcAlbedo = SrgbToLinear(saturate(MaterialAlbedo(g, tex.rgb)));\n    ArcMaterial arc = ArcMaterialOf(g.flags,g.specular,g.specularPower,arcAlbedo,g.diffuse.a*tex.a);\n    if (g.specularPower > 0.0)\n        c += pow(saturate(dot(normalize(L + V), n)), g.specularPower) * g.specular * gLightColor * sh * (1.0-arc.weight);\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;\n    color += ArcMaterialDirect(arc,arcAlbedo,n,L,V,strand,sh,flat);')

replace('shaders/offline_gi.hlsl',
        '    if (g.specularPower > 0.0)\n        c += pow(saturate(dot(normalize(L + V), n)), g.specularPower) * g.specular * gLightColor * sh;\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;',
        '    float3 arcAlbedo = SrgbToLinear(saturate(MaterialAlbedo(g, s.tex.rgb)));\n    ArcMaterial arc = ArcMaterialOf(g.flags,g.specular,g.specularPower,arcAlbedo,g.diffuse.a*s.tex.a);\n    if (g.specularPower > 0.0)\n        c += pow(saturate(dot(normalize(L + V), n)), g.specularPower) * g.specular * gLightColor * sh * (1.0-arc.weight);\n    float3 color = SrgbToLinear(saturate(c)) * gSunIntensity;\n    float3 strand = ArcFallbackTangent(n);\n    if (arc.kind == 2u && arc.weight > 0.0) strand = ArcHitStrand(g,s.prim,n);\n    color += ArcMaterialDirect(arc,arcAlbedo,n,L,V,strand,sh,flat);')

replace('shaders/pathtrace.hlsl',
        '                if (canPbr) {   // PBR record: mapped normal, albedo, GGX, AO, emissive, reflectivity',
        '                if (!canPbr && !isPtPackHit && !screenMat) {\n                    ArcMaterial arc = ArcMaterialOf(g.flags,g.specular,g.specularPower,albedo,g.diffuse.a*tex.a);\n                    rough = lerp(rough,arc.rough,arc.weight);\n                    refl = ArcReflectivity(arc,refl);\n                }\n                if (canPbr) {   // PBR record: mapped normal, albedo, GGX, AO, emissive, reflectivity')

replace('shaders/offline_gi.hlsl',
        '        if (canPbr) {   // PBR record: mapped normal, albedo, GGX, AO, emissive',
        '        if (!canPbr && !packShaded && !(g.flags & MAT_SCREEN)) {\n            ArcMaterial arc = ArcMaterialOf(g.flags,g.specular,g.specularPower,s.albedo,g.diffuse.a*tex.a);\n            s.rough = lerp(s.rough,arc.rough,arc.weight);\n            s.refl = ArcReflectivity(arc,s.refl);\n        }\n        if (canPbr) {   // PBR record: mapped normal, albedo, GGX, AO, emissive')

replace('src/app/UiStudio.cpp',
        '        changed |= ImGui::Combo("Material shading", &settings_.arcMaterialMode, materialModes, 3);',
        '        changed |= ImGui::Combo("Material shading", &settings_.arcMaterialMode, materialModes, 3);\n        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Original: authored shading. Enhanced: automatic PMX material response. Cinematic: stronger lobes and filtered skin microdetail. AO, volumetrics and fog remain independent.");')

(root / 'tools/arc_v18_material_test.cpp').parent.mkdir(parents=True, exist_ok=True)
(root / 'tools/arc_v18_material_test.cpp').write_text('#include "render/ArcMaterialClass.h"\n#include <cassert>\nint main() {\n    using namespace mmdx;\n    static_assert((ArcMaterialClassMask & 0xFF1F3FFFu) == 0, "flags overlap");\n    assert(ArcClassifyMaterial("肌","") == ArcMaterialClass::Skin);\n    assert(ArcClassifyMaterial("","Hair front") == ArcMaterialClass::Hair);\n    assert(ArcClassifyMaterial("衣服","") == ArcMaterialClass::Cloth);\n    assert(ArcClassifyMaterial("","Metal buckle") == ArcMaterialClass::Metal);\n    assert(ArcClassifyMaterial("","glass lens") == ArcMaterialClass::Glass);\n    assert(ArcClassifyMaterial("","eye iris") == ArcMaterialClass::Eye);\n    assert(ArcClassifyMaterial("","eyelash") == ArcMaterialClass::Preserve);\n    assert(ArcClassifyMaterial("","unknown") == ArcMaterialClass::Generic);\n    for (unsigned i=0;i<8;i++) assert((ArcMaterialBits(ArcMaterialClass(i))>>21)==i);\n}\n', encoding='utf-8')

replace('shaders/rt_common.hlsli',
        'static const uint kAddUvStride = 32;',
        '// Arc V18.3: triangle UV-v strand direction, same basis as the raster hair pass.\nfloat3 ArcHitStrand(RtGeometry g, uint prim, float3 n) {\n    float3 p0,p1,p2; float2 uv0,uv1,uv2;\n    LoadTriPosUv(g,prim,p0,p1,p2,uv0,uv1,uv2);\n    float2 du = uv1-uv0, dv = uv2-uv0;\n    float det = du.x*dv.y-du.y*dv.x;\n    float3 strand = (p2-p0)*du.x-(p1-p0)*dv.x;\n    strand *= det < 0.0 ? -1.0 : 1.0;\n    strand -= n*dot(strand,n);\n    return abs(det) > 1e-8 && dot(strand,strand)>1e-10 ? ArcSafeNormalize(strand) : ArcFallbackTangent(n);\n}\n\nstatic const uint kAddUvStride = 32;')

replace('shaders/pathtrace.hlsl',
        'float3 ToonSun(RtGeometry g, float4 tex, float2 uv, float3 n, float3 V, float rawSh) {',
        'float3 ToonSun(RtGeometry g, float4 tex, float2 uv, float3 n, float3 V, float rawSh, float3 strand) {')

replace('shaders/pathtrace.hlsl',
        '                            radiance += throughput * ToonSun(g, tex, sf.uv, n, -dir, sh);',
        '                            float3 strand = ArcFallbackTangent(n);\n                            if (gAutoLumParams.z > 0.5 && ((g.flags >> 21u) & 7u)==2u)\n                                strand = ArcHitStrand(g,hit.prim,n);\n                            radiance += throughput * ToonSun(g, tex, sf.uv, n, -dir, sh, strand);')

replace('shaders/offline_gi.hlsl',
        '    if (!s.character) return 0.0;\n    float3 c = saturate(s.g.ambient + s.g.diffuse.rgb) * s.tex.rgb;',
        '    if (!s.character) return 0.0;\n    // Enhanced profiles replace the old hue heuristic for recognized materials.\n    uint kind = (s.g.flags >> 21u) & 7u;\n    if (gAutoLumParams.z > 0.5 && kind != 0u) return kind == 1u ? 1.0 : 0.0;\n    float3 c = saturate(s.g.ambient + s.g.diffuse.rgb) * s.tex.rgb;')

replace('shaders/ssao.hlsl',
        'float PSAo(FsOut i) : SV_Target {',
        '// Near-contact light visibility. This short depth trace complements the existing AO;\n// no new render target, no extra pass, no change to Original or hardware RTAO.\nfloat ArcContactVisibility(float3 p, float3 n, float radius) {\n    if (gAutoLumParams.z < 0.5 || gP0.y == 0.0 || radius <= 0.0) return 1.0;\n    float3 l = normalize(mul(-gLightDir,(float3x3)gView));\n    if (dot(n,l) <= 0.12) return 1.0;\n    float rayLength = clamp(radius*0.35,0.08,0.75);\n    float block = 0.0;\n    [unroll] for (int j=1; j<=4; ++j) {\n        float f = float(j)*0.25;\n        float3 target = p+n*0.025+l*(rayLength*f);\n        float2 uv = ViewToUv(target);\n        if (all(uv>0.0) && all(uv<1.0)) {\n            float depth = gDepthTex.SampleLevel(gPoint,uv,0);\n            if (depth < 1.0) {\n                float3 q = ViewPosFromDepth(uv,depth);\n                float dz = target.z-q.z;\n                if (dz > 0.025 && dz < rayLength*0.3 && length(q-p)<rayLength)\n                    block = max(block, (1.0-f*0.7)*smoothstep(0.025,0.09,dz));\n            }\n        }\n    }\n    return 1.0-block*(gAutoLumParams.z>1.5 ? 0.32 : 0.20);\n}\n\nfloat PSAo(FsOut i) : SV_Target {')

replace('shaders/ssao.hlsl',
        '        return saturate(pow(ao, 1.35));',
        '        return saturate(pow(ao, 1.35))*ArcContactVisibility(P,N,radius);')

replace('shaders/ssao.hlsl',
        '    return saturate(pow(ao, 1.6));',
        '    return saturate(pow(ao, 1.6))*ArcContactVisibility(P,N,radius);')

# V18.4: infer morph categories from actual PMX targets; cache on the loaded model.
replace("src/asset/PmxModel.h", "    std::vector<PmxMorph> morphs;", "    std::vector<PmxMorph> morphs;\n    mutable std::vector<unsigned char> arcMorphCategories;")
(root / "src/asset/ArcMorphAnalysis.h").write_text(r'''#pragma once
#include "asset/PmxModel.h"
#include "render/ArcMaterialClass.h"
#include <algorithm>
#include <cmath>
namespace mmdx {
inline unsigned char ArcTargetCategory(std::string name) {
    for (char& c : name) if (c >= 'A' && c <= 'Z') c += 'a'-'A';
    for (auto t : {"tattoo","body paint","body marking","刺青","入れ墨","纹身","紋身","тату"})
        if (name.find(t)!=std::string::npos) return 4;
    auto k=ArcClassifyMaterial(name,"");
    if (k==ArcMaterialClass::Cloth) return 3;
    if (k!=ArcMaterialClass::Generic) return 1;
    for (auto t : {"outfit","costume","garment","underwear","bikini","swimsuit","belt","corset","accessory","靴","下着","水着","衣装","服装","обув","бель","костюм"})
        if (name.find(t)!=std::string::npos) return 3;
    return 0;
}
inline const std::vector<unsigned char>& ArcAnalyzeMorphs(const PmxModel& p) {
    auto& result=p.arcMorphCategories;
    if (result.size()==p.morphs.size()) return result;
    result.assign(p.morphs.size(),0);
    std::vector<unsigned char> mat(p.materials.size()), bone(p.bones.size()), vertex(p.vertices.size());
    for (size_t i=0;i<bone.size();++i)
        bone[i]=ArcTargetCategory(p.bones[i].name+" "+p.bones[i].nameEn);
    size_t cursor=0;
    for (size_t i=0;i<mat.size();++i) {
        const auto& m=p.materials[i];
        auto k=ArcTargetCategory(m.name+" "+m.nameEn);
        if (!k && m.textureIndex>=0 && size_t(m.textureIndex)<p.textures.size())
            k=ArcTargetCategory(p.textures[m.textureIndex]);
        const size_t end=cursor+std::min(size_t(m.indexCount),p.indices.size()-cursor);
        if (!k) {
            double cloth=0,total=0;
            for(size_t j=cursor;j<end;++j) if(p.indices[j]<p.vertices.size()) {
                const auto& v=p.vertices[p.indices[j]];
                for(int b=0;b<4;++b) if(v.boneIndex[b]>=0 && size_t(v.boneIndex[b])<bone.size() && v.boneWeight[b]>0) {
                    total+=v.boneWeight[b];
                    if(bone[v.boneIndex[b]]==3) cloth+=v.boneWeight[b];
                }
            }
            if(total>0 && cloth/total>0.65) k=3;
        }
        mat[i]=k;
        for(;cursor<end;++cursor) if(p.indices[cursor]<vertex.size()) {
            auto& v=vertex[p.indices[cursor]];
            unsigned char label=k?k:1;
            if(!v) v=label; else if(v!=label) v=1;
        }
    }
    for(size_t i=0;i<p.morphs.size();++i) {
        const auto& m=p.morphs[i];
        unsigned counts[5]={};
        auto vote=[&](unsigned char k){++counts[k<5?k:0];};
        for(const auto& o:m.materialOffsets) {
            if(o.material<0) vote(1);
            else if(size_t(o.material)<mat.size()) vote(mat[o.material]);
        }
        for(const auto& o:m.vertexOffsets) if(o.vertex>=0 && size_t(o.vertex)<vertex.size()) vote(vertex[o.vertex]);
        for(const auto& o:m.boneOffsets) if(o.bone>=0 && size_t(o.bone)<bone.size()) vote(bone[o.bone]);
        unsigned total=counts[0]+counts[1]+counts[3]+counts[4];
        if(total && counts[4]==total) result[i]=4;
        else if(total && counts[3]==total) result[i]=3;
    }
    // Bounded fixed point: mixed, unresolved and cyclic groups remain unclassified.
    for(size_t pass=0;pass<std::min(p.morphs.size(),size_t(64));++pass) {
        bool changed=false;
        for(size_t i=0;i<p.morphs.size();++i) {
            const auto& m=p.morphs[i];
            if(result[i] || m.groupOffsets.empty()) continue;
            unsigned char k=0; bool valid=true;
            for(const auto& o:m.groupOffsets) {
                if(std::abs(o.weight)<1e-6f) continue;
                if(o.morph<0 || size_t(o.morph)>=result.size() || !result[o.morph]) {valid=false;break;}
                if(k && k!=result[o.morph]) {valid=false;break;}
                k=result[o.morph];
            }
            if(valid && k) {result[i]=k;changed=true;}
        }
        if(!changed) break;
    }
    return result;
}
}
''', encoding="utf-8")
replace("src/app/UiStudioPose.cpp", '#include "anim/ModelInstance.h"', '#include "anim/ModelInstance.h"\n#include "asset/ArcMorphAnalysis.h"')
replace("src/app/UiStudioPose.cpp", "    std::vector<int> slots[6];", "    const auto& arcCategories = ArcAnalyzeMorphs(pmx);\n    std::vector<int> slots[6];")
replace("src/app/UiStudioPose.cpp", "        const int panel = MorphPanelSlot(pmx.morphs[i].panel);\n        slots[tattoo ? 4 : clothing ? 3 : (panel == 3 ? 5 : panel)].push_back((int)i);", "        const int panel = MorphPanelSlot(pmx.morphs[i].panel);\n        const auto inferred = arcCategories[i];\n        slots[tattoo || inferred == 4 ? 4 : clothing || inferred == 3 ? 3 : (panel == 3 ? 5 : panel)].push_back((int)i);")
