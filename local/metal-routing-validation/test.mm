#include "resident.mm"
#include <cassert>
#include <cstdio>

#ifdef NDEBUG
#error Required assertions
#endif

namespace pilot {
using Clock = std::chrono::steady_clock;
using Words = std::vector<uint32_t>;
constexpr auto ok = [] { return true; };
struct Image {
    CVPixelBufferRef p{};
    Image(Size s, bool shared = true, OSType fmt = kCVPixelFormatType_32BGRA) {
        NSDictionary* props = shared ? @{
            (__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey: @{},
            (__bridge NSString*)kCVPixelBufferMetalCompatibilityKey: @YES
        } : nil;
        assert(!CVPixelBufferCreate(nullptr,s.width,s.height,fmt,
                                    (__bridge CFDictionaryRef)props,&p));
        assert(bool(CVPixelBufferGetIOSurface(p)) == shared);
    }
    Image(const Image&) = delete;
    ~Image() { CVPixelBufferRelease(p); }
    void write(const Words& data, unsigned pad) {
        assert(!CVPixelBufferLockBaseAddress(p,0));
        auto stride = CVPixelBufferGetBytesPerRow(p);
        auto width = CVPixelBufferGetWidth(p);
        auto bytes = static_cast<uint8_t*>(CVPixelBufferGetBaseAddress(p));
        for (unsigned y=0; y<CVPixelBufferGetHeight(p); ++y) {
            std::memcpy(bytes+y*stride,data.data()+width*y,width*4);
            std::memset(bytes+y*stride+width*4,pad,stride-width*4);
        }
        assert(!CVPixelBufferUnlockBaseAddress(p,0));
    }
};

struct Fault : SurfaceMetal {
    int calls = 0;
    std::stop_source* stop = nullptr;
    Result compare_pixels(CVPixelBufferRef,CVPixelBufferRef,Map out) noexcept override {
        ++calls;
        out.front() = 42;
        if (stop) stop->request_stop();
        return Result::invalid;
    }
};

static void checks() {
    Size s{641,481};
    Image a(s), b(s), host(s,false), wrong(s,false,kCVPixelFormatType_32ARGB), small({640,480});
    Words data(s.width*s.height), untouched(s.tiles()+1,7), out = untouched;
    a.write(data,0);
    data.back() ^= 0x80000000;
    b.write(data,1);
    host.write(data,2);
    Fault fault;
    Resident r(s,Policy::adaptive,&fault);
    std::stop_source stop;
    stop.request_stop();
    assert(r.push(a.p,1,out,ok,stop.get_token()).state == State::cancelled);
    assert(r.push(a.p,1,{},ok).state == State::invalid);
    assert(r.push(a.p,1,out,ok).state == State::initial && out == untouched);
    assert(r.push(b.p,2,out,ok).path == Result::fallback);
    Words expected(s.tiles()+1);
    expected.back() = 7;
    expected[s.tiles()-1] = 1;
    assert(out == expected);
    for (unsigned i=3;i<40;++i)
        assert(r.push(i%2?a.p:b.p,i,out,ok).path == Result::cpu && out == expected);
    assert(fault.calls == 1);
    assert(r.push(host.p,40,out,ok).path == Result::cpu && out == expected);
    Fault unavailable;
    Resident mixed(s,Policy::adaptive,&unavailable);
    assert(mixed.push(a.p,1,out,ok).state == State::initial);
    assert(mixed.push(host.p,2,out,ok).path == Result::cpu && out == expected);
    assert(mixed.push(a.p,3,out,ok).path == Result::cpu && out == expected);
    assert(!unavailable.calls);
    assert(mixed.push(a.p,3,out,ok).state == State::stale);
    for (auto bad : {wrong.p,small.p,a.p}) {
        Resident reject(s,Policy::adaptive,nullptr);
        out = untouched;
        assert(reject.push(a.p,1,out,ok).state == State::initial);
        assert(reject.push(bad,bad==a.p?1:2,out,ok).state == State::stale);
        assert(reject.push(b.p,3,out,ok).state == State::stale && out == untouched);
    }
    for (bool cancel : {true,false}) {
        Fault f;
        std::stop_source source;
        if (cancel) f.stop = &source;
        auto state = cancel ? State::cancelled : State::stale;
        Resident second(s,Policy::adaptive,&f);
        assert(second.push(a.p,1,out,ok).state == State::initial);
        int guards = 0;
        assert(second.push(b.p,2,out,[&]{return cancel || ++guards==1;},source.get_token()).state == state);
        assert(second.push(a.p,3,out,ok).state == state && out == untouched);
    }
}

static void bench(Size s) {
    auto start = Clock::now();
    auto device = make_surface_metal(s);
    auto setup = std::chrono::duration<double,std::micro>(Clock::now()-start).count();
    assert(device);
    Resident cpu(s,Policy::cpu,nullptr), legacy(s,Policy::legacy,device.get()),
             adaptive(s,Policy::adaptive,device.get());
    Resident* variants[] = {&cpu,&legacy,&adaptive};
    const char* names[] = {"cpu","legacy","adaptive"};
    Image a(s), b(s), c(s);
    Image* pool[] = {&a,&b,&c};
    Words data(s.width*s.height), out(s.tiles()+1,7);
    unsigned seed = 1923201;
    for (auto& v : data) v = (seed = seed*1664525u+1013904223u);
    a.write(data,0);
    for (auto v: variants) assert(v->push(a.p,1,out,ok).state == State::initial);
    const char* phases[] = {"sparse","dense","late","dense2","still","sparse2","alternating"};
    unsigned n = 0;
    for (unsigned phase=0;phase<7;++phase)
        for (unsigned i=0;i<60;++i) @autoreleasepool {
            ++n;
            Words expected(s.tiles()+1);
            expected.back() = 7;
            unsigned mode = phase==6 ? i%2 : phase;
            for (unsigned y=0;y<s.height;y+=32)
                for (unsigned x=0;x<s.width;x+=32) {
                    auto idx = y/32*((s.width+31)/32)+x/32;
                    if (mode==4 || ((mode==0 || mode==5) && (idx+7*n)%13)) continue;
                    expected[idx] = 1;
                    unsigned endY = std::min(y+32,s.height), endX = std::min(x+32,s.width);
                    if (mode==1 || mode==3) {
                        for (unsigned j=y;j<endY;++j)
                            for (unsigned k=x;k<endX;++k) data[j*s.width+k] ^= 0x01010101;
                    } else data[(endY-1)*s.width+endX-1] ^= 1u<<((idx+n)%32);
                }
            auto next = pool[n%3];
            next->write(data,n);
            for (unsigned order=0;order<3;++order) {
                unsigned id = ((i/3)%2 ? 2-order : order) + i%3;
                id %= 3;
                std::fill(out.begin(),out.end(),7);
                auto before = Clock::now();
                auto r = variants[id]->push(next->p,n+1,out,ok);
                double us = std::chrono::duration<double,std::micro>(Clock::now()-before).count();
                assert(r.state==State::compared && r.stamp==n+1 && out==expected);
                assert(r.path==Result::cpu || (id && r.path==Result::accelerated));
                printf("%u,%u,%s,%u,%u,%s,%s,%.3f,%.3f\n",s.width,s.height,phases[phase],
                       i,order,names[id],r.path==Result::cpu?"cpu":"metal",us,setup);
            }
        }
}
}
int main() {
    @autoreleasepool {
        pilot::checks();
        puts("width,height,phase,round,order,variant,path,us,setup_us");
        pilot::bench({1919,1079});
        pilot::bench({3839,2159});
    }
}
