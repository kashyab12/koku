#include "frame.hpp"
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
using Microsoft::WRL::ComPtr;

const char shader[]=R"(
#ifdef TEXTURES
Texture2D<float4> a : register(t0);
Texture2D<float4> b : register(t1);
#else
StructuredBuffer<uint> a : register(t0);
StructuredBuffer<uint> b : register(t1);
#endif
RWStructuredBuffer<uint> result : register(u0);
cbuffer Size { uint w,h,pitch,cols; };
groupshared uint anyDiff;
[numthreads(32,1,1)]
void diff(uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    uint x=g.x%cols*32+lane,y=g.x/cols*32;
    if(!lane) anyDiff=0;
    GroupMemoryBarrierWithGroupSync();
    if(x<w) {
        for(uint j=y;j<min(y+32,h);j++) {
#ifdef TEXTURES
            if(any(a[uint2(x,j)]!=b[uint2(x,j)])) { InterlockedOr(anyDiff,1); break; }
#else
            uint i=j*pitch+x;
            if(a[i]!=b[i]) { InterlockedOr(anyDiff,1); break; }
#endif
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(!lane) result[g.x]=anyDiff;
})";

void check(HRESULT hr) {
    if(FAILED(hr)) {
        fprintf(stderr,"D3D failure 0x%08lx\n",static_cast<unsigned long>(hr));
        throw Unavailable{};
    }
}
#ifdef TEXTURES
#include "textures.hpp"
#endif
struct Direct:Accelerator {
#ifdef TEXTURES
    Textures tex;
#endif
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11ComputeShader> pipe;
    ComPtr<ID3D11Buffer> a,b,dims,out,readback,stageA,stageB;
    ComPtr<ID3D11ShaderResourceView> av,bv;
    ComPtr<ID3D11UnorderedAccessView> target;
    ComPtr<ID3D11Query> clock,start,end;
    size_t bytes;
    Direct(const Frame& f,bool upload,unsigned index):bytes(2*f.bytes()+8*f.count+16) {
        ComPtr<IDXGIFactory1> factory;
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
        ComPtr<IDXGIAdapter1> adapter;
        check(factory->EnumAdapters1(index,&adapter));
        DXGI_ADAPTER_DESC1 desc{};
        check(adapter->GetDesc1(&desc));
        if(desc.Flags&(DXGI_ADAPTER_FLAG_SOFTWARE|DXGI_ADAPTER_FLAG_REMOTE)) throw Unavailable{};
        D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(adapter.Get(),D3D_DRIVER_TYPE_UNKNOWN,nullptr,0,&level,1,
            D3D11_SDK_VERSION,&device,nullptr,&ctx));
        fprintf(stderr,"D3D11 %ls %04x:%04x hardware\n",desc.Description,desc.VendorId,desc.DeviceId);
        ComPtr<ID3DBlob> code;
        const D3D_SHADER_MACRO macros[]={
#ifdef TEXTURES
            {"TEXTURES","1"},
#endif
            {nullptr,nullptr}
        };
        check(D3DCompile(shader,sizeof(shader)-1,nullptr,macros,nullptr,"diff","cs_5_0",
            D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,nullptr));
        check(device->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&pipe));
        auto buffer=[&](UINT n,UINT flags,const void* data,ID3D11Buffer** dst) {
            D3D11_BUFFER_DESC spec{};
            spec.ByteWidth=n;
            spec.BindFlags=flags;
            if(!flags) {
                spec.Usage=D3D11_USAGE_STAGING;
                spec.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
            } else if(flags!=D3D11_BIND_CONSTANT_BUFFER) {
                spec.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
                spec.StructureByteStride=4;
            }
            D3D11_SUBRESOURCE_DATA init{data,0,0};
            check(device->CreateBuffer(&spec,data?&init:nullptr,dst));
        };
#ifdef TEXTURES
        tex.prepare(device.Get(),f,upload);
        bytes=(upload?3:2)*4*f.w*f.h+8*f.count+16;
        check(device->CreateShaderResourceView(tex.prev.Get(),nullptr,&av));
        check(device->CreateShaderResourceView(upload?tex.shared.Get():tex.current.Get(),nullptr,&bv));
#else
        buffer(UINT(f.bytes()),D3D11_BIND_SHADER_RESOURCE,upload?nullptr:f.a.data(),&a);
        buffer(UINT(f.bytes()),D3D11_BIND_SHADER_RESOURCE,upload?nullptr:f.b.data(),&b);
#ifndef DRIVER_UPLOAD
        if(upload) {
            D3D11_BUFFER_DESC spec{};
            spec.ByteWidth=UINT(f.bytes());
            spec.Usage=D3D11_USAGE_STAGING;
            spec.CPUAccessFlags=D3D11_CPU_ACCESS_WRITE;
            check(device->CreateBuffer(&spec,nullptr,&stageA));
            check(device->CreateBuffer(&spec,nullptr,&stageB));
            bytes+=2*f.bytes();
        }
#endif
        check(device->CreateShaderResourceView(a.Get(),nullptr,&av));
        check(device->CreateShaderResourceView(b.Get(),nullptr,&bv));
#endif
        unsigned size[]={f.w,f.h,f.pitch,f.cols};
        buffer(16,D3D11_BIND_CONSTANT_BUFFER,size,&dims);
        buffer(4*f.count,D3D11_BIND_UNORDERED_ACCESS,nullptr,&out);
        buffer(4*f.count,0,nullptr,&readback);
        check(device->CreateUnorderedAccessView(out.Get(),nullptr,&target));
        D3D11_QUERY_DESC q{D3D11_QUERY_TIMESTAMP_DISJOINT,0};
        check(device->CreateQuery(&q,&clock));
        q.Query=D3D11_QUERY_TIMESTAMP;
        check(device->CreateQuery(&q,&start));
        check(device->CreateQuery(&q,&end));
    }
    size_t allocated() const override { return bytes; }
    template<class T> void get(ID3D11Query* q,T& data) {
        auto since=Tick::now();
        for(;;) {
            HRESULT hr=ctx->GetData(q,&data,sizeof data,0);
            check(hr);
            if(hr==S_OK) return;
            if(us(since)>1000000) throw Unavailable{};
            SwitchToThread();
        }
    }
    Timing run(const Frame& f,Words& result,bool upload) override {
        Timing t;
        ctx->Begin(clock.Get());
        ctx->End(start.Get());
        if(upload) {
            auto mark=Tick::now();
#ifdef TEXTURES
            tex.handoff(ctx.Get());
#elif defined(DRIVER_UPLOAD)
            ctx->UpdateSubresource(a.Get(),0,nullptr,f.a.data(),0,0);
            ctx->UpdateSubresource(b.Get(),0,nullptr,f.b.data(),0,0);
#else
            auto copy=[&](ID3D11Buffer* staging,ID3D11Buffer* dst,const Words& pixels) {
                D3D11_MAPPED_SUBRESOURCE mapped{};
                check(ctx->Map(staging,0,D3D11_MAP_WRITE,0,&mapped));
                memcpy(mapped.pData,pixels.data(),f.bytes());
                ctx->Unmap(staging,0);
                ctx->CopyResource(dst,staging);
            };
            copy(stageA.Get(),a.Get(),f.a);
            copy(stageB.Get(),b.Get(),f.b);
#endif
            t.transfer=us(mark);
        }
        ID3D11ShaderResourceView* inputs[]={av.Get(),bv.Get()};
        ctx->CSSetShader(pipe.Get(),nullptr,0);
        ctx->CSSetConstantBuffers(0,1,dims.GetAddressOf());
        ctx->CSSetShaderResources(0,2,inputs);
        ctx->CSSetUnorderedAccessViews(0,1,target.GetAddressOf(),nullptr);
        ctx->Dispatch(f.count,1,1);
#ifdef TEXTURES
        if(upload) {
            ID3D11ShaderResourceView* empty[2]={};
            ctx->CSSetShaderResources(0,2,empty);
            check(tex.mutex->ReleaseSync(0));
        }
#endif
        ctx->CopyResource(readback.Get(),out.Get());
        ctx->End(end.Get());
        ctx->End(clock.Get());
        auto mark=Tick::now();
        D3D11_MAPPED_SUBRESOURCE mapped{};
        check(ctx->Map(readback.Get(),0,D3D11_MAP_READ,0,&mapped));
        memcpy(result.data(),mapped.pData,4*f.count);
        ctx->Unmap(readback.Get(),0);
        UINT64 first,last;
        D3D11_QUERY_DATA_TIMESTAMP_DISJOINT rate;
        get(clock.Get(),rate);
        get(start.Get(),first);
        get(end.Get(),last);
        t.sync=us(mark);
        require(!rate.Disjoint && rate.Frequency && last>first);
        t.gpu=1e6*(last-first)/rate.Frequency;
        return t;
    }
};
unique_ptr<Accelerator> create(const Frame& f,bool upload,unsigned adapter) {
    return make_unique<Direct>(f,upload,adapter);
}
