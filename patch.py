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
        "        // VR settings handled outside the legacy else-if chain (MSVC C1061).\n        if (key == \"videoVr180\") {\n            if (ParseBool(value, b)) video.vr180 = b;\n            continue;\n        }\n        if (key == \"videoVrIpdMm\") {\n            if (ParseFloat(value, f)) video.vrIpdMm = f;\n            continue;\n        }\n        if (key == \"videoVrUnitsPerMeter\") {\n            if (ParseFloat(value, f)) video.vrUnitsPerMeter = f;\n            continue;\n        }\n        if (key == \"videoVrLayout\") { if (ParseInt(value, i)) video.vrLayout = i; continue; }\n        if (key == \"videoVrResolution\") { if (ParseInt(value, i)) video.vrResolution = i; continue; }\n        if (key == \"videoHevc\") { if (ParseBool(value, b)) video.hevc = b; continue; }\n        if (key == \"videoAv1\") { if (ParseBool(value, b)) video.av1 = b; continue; }\n        if (key == \"libraryPath\") libraryPath = value;")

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
