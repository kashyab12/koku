#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif

using namespace std;
using Tick = chrono::steady_clock;
double us(Tick::time_point start) {
    return chrono::duration<double, micro>(Tick::now()-start).count();
}
void require(bool valid) {
    if (!valid) throw runtime_error("frame check failed");
}
struct Usage { double cpu; uint64_t peak,cycles; };
Usage usage() {
#ifdef _WIN32
    FILETIME c,e,k,u;
    PROCESS_MEMORY_COUNTERS m{};
    require(GetProcessTimes(GetCurrentProcess(), &c,&e,&k,&u) &&
            GetProcessMemoryInfo(GetCurrentProcess(), &m,sizeof m));
    auto time = [](FILETIME f) { return (uint64_t(f.dwHighDateTime)<<32)+f.dwLowDateTime; };
    ULONG64 cycles; require(QueryProcessCycleTime(GetCurrentProcess(), &cycles)!=0); return {(time(k)+time(u))/10., m.PeakWorkingSetSize,cycles};
#else
    rusage r{};
    require(!getrusage(RUSAGE_SELF,&r));
    auto time = [](timeval t) { return t.tv_sec*1e6+t.tv_usec; };
    return {time(r.ru_stime)+time(r.ru_utime), uint64_t(r.ru_maxrss),0};
#endif
}
using Words = vector<uint32_t>;
struct Frame {
    unsigned w,h,pitch,cols,count;
    Words a,b,truth;
    Frame(unsigned width,unsigned height,unsigned density):
        w(width),h(height),pitch((w+15)/16*16),cols((w+31)/32),
        count(cols*((h+31)/32)),a(pitch*h),truth(count) {
        uint32_t seed=12345;
        for(auto& pixel:a) pixel=(seed=1664525*seed+1013904223);
        b=a;
        for(unsigned y=0;y<h;y++) {
            for(unsigned x=0;x<pitch;x++) {
                unsigned i=y*pitch+x,t=(y/32)*cols+x/32;
                // Poison padding. Sparse changes land at the last valid pixel.
                if(x>=w || density==100 ||
                   (density && t%10==0 && (x%32==31 || x+1==w) &&
                    (y%32==31 || y+1==h))) b[i]^=1u<<(t%32);
            }
        }
        reference();
    }
    void reference() {
        fill(truth.begin(),truth.end(),0);
        for(unsigned y=0;y<h;y++)
            for(unsigned x=0;x<w;x++)
                truth[(y/32)*cols+x/32] |= a[y*pitch+x]!=b[y*pitch+x];
    }
    size_t bytes() const { return a.size()*4; }
    void cpu(Words& out) const {
        for(unsigned y=0,t=0;y<h;y+=32)
            for(unsigned x=0;x<w;x+=32,t++) {
                size_t n=min(32u,w-x)*4;
                unsigned end=min(y+32,h),r=y;
                for(;r<end;r++) {
                    unsigned i=r*pitch+x;
                    if(memcmp(a.data()+i,b.data()+i,n)) break;
                }
                out[t]=r!=end;
            }
    }
};

struct Timing { double gpu=-1, transfer=0, sync=0; };
struct Accelerator {
    virtual ~Accelerator()=default;
    virtual Timing run(const Frame&, Words&, bool upload)=0;
    virtual size_t allocated() const=0;
};
unique_ptr<Accelerator> create(const Frame&,bool upload,unsigned adapter);
struct Unavailable {};
// A failed device must never silently contribute a CPU row to GPU timings.
Timing compare(const Frame& f,Words& out,Accelerator* gpu,bool upload,bool& fallback) {
    if(gpu) {
        try { return gpu->run(f,out,upload); }
        catch(Unavailable&) { fallback=true; }
    }
    f.cpu(out);
    return {};
}
struct Failed:Accelerator {
    Timing run(const Frame&,Words& out,bool) override {
        fill(out.begin(),out.end(),42);
        throw Unavailable{};
    }
    size_t allocated() const override { return 0; }
};
void test() {
    for(unsigned n:{1,31,32,33,65,127})
        for(unsigned density:{0,10,100}) {
            Frame f(n,n+2,density);
            Words out(f.count,2);
            Failed failed;
            bool fallback=false;
            compare(f,out,&failed,true,fallback);
            require(fallback && out==f.truth);
            f.b=f.a;
            f.b[(f.h-1)*f.pitch+n-1]^=0xff000000;
            f.reference();
            f.cpu(out);
            require(out==f.truth && out.back()==1);
        }
}
unsigned number(const char* arg,unsigned limit) {
    string s(arg);
    require(!s.empty() && s.size()<=5 && s.find_first_not_of("0123456789")==string::npos);
    auto n=stoul(s);
    require(n<=limit);
    return unsigned(n);
}
int experiment(int argc,char** argv) {
    if(argc==2 && string(argv[1])=="test") { test(); return 0; }
    require(argc==8);
    unsigned w=number(argv[1],3840),h=number(argv[2],2160),d=number(argv[3],100);
    unsigned run=number(argv[4],9),adapter=number(argv[5],31);
    string mode=argv[6];
    unsigned rounds=number(argv[7],60);
    require(w && h && (d==0||d==10||d==100) && rounds);
#ifdef TEXTURES
    const string names[]={"cpu","texture","shared"};
#else
    const string names[]={"cpu","resident","upload"};
#endif
    bool warm=mode=="warm";
    require(warm || mode=="cpu" || mode=="resident" || mode=="upload");
    Frame f(w,h,d);
    Words out(f.count);
    unique_ptr<Accelerator> devices[3];
    auto sample=[&](int index,int pair) {
        fill(out.begin(),out.end(),2);
        bool fallback=false;
        auto before=usage();
        auto start=Tick::now();
        auto& device=devices[index];
        if(index && !device) {
            try { device=create(f,index==2,adapter); }
            catch(Unavailable&) { fallback=true; }
        }
        auto t=compare(f,out,device.get(),index==2,fallback);
        double wall=us(start);
        auto after=usage();
        require(out==f.truth);
        if(fallback) throw Unavailable{};
        if(pair) printf("%u,%u,%u,%u,%d,%s,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%llu,%llu,%llu,%u,ok\n",
            w,h,d,run,pair,warm?"warm":"cold",names[index].c_str(),wall,
            after.cpu-before.cpu,t.gpu,t.transfer,t.sync,
            (unsigned long long)after.peak,(unsigned long long)(device?device->allocated():0),
            (unsigned long long)(after.cycles-before.cycles),unsigned(count(out.begin(),out.end(),1u)));
    };
    if(!warm) {
        sample(mode=="cpu"?0:mode=="resident"?1:2,1);
        return 0;
    }
    const int order[][3]={{0,1,2},{1,2,0},{2,0,1},{2,1,0},{0,2,1},{1,0,2}};
    for(unsigned p=0;p<=rounds;p++)
        for(int i:order[(p+run)%6]) sample(i,p);
    return 0;
}
int main(int argc,char** argv) {
    try { return experiment(argc,argv); }
    catch(Unavailable&) { fputs("GPU unavailable, CPU fallback verified\n",stderr); return 3; }
    catch(...) { fputs("Invalid arguments, timing or incorrect output\n",stderr); return 2; }
}
