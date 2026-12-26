// Windows x64 only. Query a single Vulkan physical device without creating
// a logical device or touching a display. Use vulkaninfo to identify it.
// Narrow ABI declarations from Vulkan 1.1 (see README). No device IDs printed.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdint>
using U=uint32_t;
using Handle=void*;
struct Header { U type; const void* next; };
struct App { Header base; const char* name; U version; const char* engine; U engineVersion,api; };
struct Instance { Header base; U flags; const App* app; U layers; const char** names; U count; const char** extensions; };
struct External { Header base; U handle; };
struct Image { Header base; U format,type,tiling,usage,flags; };
struct ImageLimits { Header base; U width,height,depth,levels,layers,samples; uint64_t maxBytes; };
struct Properties { Header base; U first,second,third; };
static_assert(sizeof(void*)==8 && sizeof(Instance)==64 && sizeof(App)==48 &&
              sizeof(Image)==40 && sizeof(ImageLimits)==48 && sizeof(Properties)==32);
template<class T> T load(HMODULE dll,const char* name) {
    auto fn=GetProcAddress(dll,name);
    if(!fn) throw 1;
    T result;
    memcpy(&result,&fn,sizeof(result));
    return result;
}
int main() try {
    auto dll=LoadLibraryExW(L"vulkan-1.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!dll) return 2;
    auto create=load<int(*)(const Instance*,void*,Handle*)>(dll,"vkCreateInstance");
    auto destroy=load<void(*)(Handle,void*)>(dll,"vkDestroyInstance");
    auto devices=load<int(*)(Handle,U*,Handle*)>(dll,"vkEnumeratePhysicalDevices");
    auto formats=load<int(*)(Handle,const Image*,ImageLimits*)>(dll,"vkGetPhysicalDeviceImageFormatProperties2");
    auto semaphores=load<void(*)(Handle,const External*,Properties*)>(dll,"vkGetPhysicalDeviceExternalSemaphoreProperties");
    App app{{0,nullptr},"frame",1,nullptr,0,(1u<<22)|(1u<<12)};
    Instance info{{1,nullptr},0,&app,0,nullptr,0,nullptr};
    Handle instance=nullptr,device=nullptr;
    if(create(&info,nullptr,&instance)) return 3;
    U n=1;
    if(devices(instance,&n,&device)!=0 || n!=1) {
        destroy(instance,nullptr);
        return 4; // Refuse ambiguous inventories.
    }
    // NT D3D11 texture, BGRA8 UNORM, 2D optimal, sampled + transfer destination.
    External tex{{1000071000,nullptr},8};
    Image image{{1000059004,&tex},44,1,0,6,0};
    Properties memory{{1000071001,nullptr},0,0,0};
    ImageLimits limits{};
    limits.base={1000059003,&memory};
    int rc=formats(device,&image,&limits);
    if(rc==0) printf("BGRA8 sampled transfer-dst D3D11-NT import=%u dedicated=%u max=%ux%u\n",
        !!(memory.first&4),memory.first&1,limits.width,limits.height);
    else printf("Image query failed %d\n",rc);
    External fence{{1000076000,nullptr},8};
    Properties props{{1000076001,nullptr},0,0,0};
    semaphores(device,&fence,&props);
    printf("D3D11 fence import (default binary query)=%u\n",!!(props.third&2));
    destroy(instance,nullptr);
    FreeLibrary(dll);
    return rc!=0;
} catch(int) { return 1; }
