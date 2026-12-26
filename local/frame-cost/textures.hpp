// Alternative inputs for measuring the Windows side of a possible interop path.
#include <dxgi1_2.h>
struct Textures {
    ComPtr<ID3D11Texture2D> prev,current,shared;
    ComPtr<IDXGIKeyedMutex> mutex;
    HANDLE handle=nullptr;
    ~Textures() { if(handle) CloseHandle(handle); }
    void prepare(ID3D11Device* dev,const Frame& f,bool copy) {
        D3D11_TEXTURE2D_DESC spec{};
        spec.Width=f.w;
        spec.Height=f.h;
        spec.MipLevels=spec.ArraySize=spec.SampleDesc.Count=1;
        spec.Format=DXGI_FORMAT_B8G8R8A8_UNORM;
        spec.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA data{f.a.data(),f.pitch*4,0};
        check(dev->CreateTexture2D(&spec,&data,&prev));
        data.pSysMem=f.b.data();
        check(dev->CreateTexture2D(&spec,&data,&current));
        if(copy) {
            spec.MiscFlags=D3D11_RESOURCE_MISC_SHARED_NTHANDLE|D3D11_RESOURCE_MISC_SHARED_KEYEDMUTEX;
            check(dev->CreateTexture2D(&spec,nullptr,&shared));
            check(shared.As(&mutex));
            ComPtr<IDXGIResource1> resource;
            check(shared.As(&resource));
            check(resource->CreateSharedHandle(nullptr,DXGI_SHARED_RESOURCE_READ|DXGI_SHARED_RESOURCE_WRITE,
                                               nullptr,&handle));
        }
    }
    void acquire(UINT64 key) {
        if(mutex->AcquireSync(key,1000)!=S_OK) throw Unavailable{};
    }
    void handoff(ID3D11DeviceContext* ctx) {
        acquire(0);
        ctx->CopyResource(shared.Get(),current.Get());
        check(mutex->ReleaseSync(1));
        acquire(1);
    }
};
