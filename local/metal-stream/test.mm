#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>
#include "window_stream.hpp"
#include <cassert>
#include <algorithm>
#include <cstring>
#include <mach/mach.h>
#include <mach/mach_time.h>
#include <sys/resource.h>
#include <vector>
#include <thread>


using namespace md::graphics;
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
constexpr md::graphics::Size dims{1280,720};
static NSWindow* window;
static NSMutableArray<NSView*>* bits;
static SCWindow* target;
static NSRect frame;
static bool active = true;

static void ui(dispatch_block_t block) {
    dispatch_sync(dispatch_get_main_queue(), ^{
        assert(!NSApp.active && !window.keyWindow);
        block();
        assert(!NSApp.active && !window.keyWindow);
    });
}

static bool valid() {
    __block bool ok;
    ui(^{
        ok = active && window.visible && window.windowNumber == target.windowID &&
             NSEqualRects(frame, window.frame);
    });
    return ok;
}

static void draw(unsigned value) {
    ui(^{
        [CATransaction begin];
        [CATransaction setDisableActions:YES];
        for (unsigned i=0;i<8;i++)
            bits[i].layer.backgroundColor = (value & (1u<<i) ? NSColor.whiteColor : NSColor.blackColor).CGColor;
        [CATransaction commit];
        [window display];
        [CATransaction flush];
    });
}

static bool matches(CVPixelBufferRef p, unsigned value) {
    assert(CVPixelBufferGetWidth(p)==1280 && CVPixelBufferGetHeight(p)==720);
    assert(CVPixelBufferGetPixelFormatType(p)==kCVPixelFormatType_32BGRA);
    assert(CVPixelBufferGetIOSurface(p));
    assert(!CVPixelBufferLockBaseAddress(p,kCVPixelBufferLock_ReadOnly));
    auto row = static_cast<const unsigned char*>(CVPixelBufferGetBaseAddress(p)) +
               CVPixelBufferGetBytesPerRow(p)*336;
    bool ok = true;
    for (unsigned i=0;i<8;i++) {
        auto c = row + 4*(80+64*i);
        bool white = value & (1u<<i);
        ok &= c[3]==255 && (white ? std::min({c[0],c[1],c[2]})>240 : std::max({c[0],c[1],c[2]})<16);
    }
    assert(!CVPixelBufferUnlockBaseAddress(p,kCVPixelBufferLock_ReadOnly));
    return ok;
}

static long cpu() {
    rusage r{};
    assert(!getrusage(RUSAGE_SELF,&r));
    return (r.ru_utime.tv_sec+r.ru_stime.tv_sec)*1000000+r.ru_utime.tv_usec+r.ru_stime.tv_usec;
}
static long rss() {
    mach_task_basic_info_data_t info{};
    mach_msg_type_number_t count=MACH_TASK_BASIC_INFO_COUNT;
    assert(task_info(mach_task_self(),MACH_TASK_BASIC_INFO,(task_info_t)&info,&count)==KERN_SUCCESS);
    return info.resident_size/1024;
}
struct Timing {
    long before=cpu();
    Clock::time_point start=Clock::now();
    void print(const char* mode,const char* test,int n) {
        double wall=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
        long used=cpu()-before;
        printf("%s,%s,%d,%.2f,%ld,%ld\n",mode,test,n,wall,used,rss());
    }
};

struct Shots {
    SCContentFilter* filter = [[SCContentFilter alloc] initWithDesktopIndependentWindow:target];
    std::unique_ptr<SurfaceMetal> gpu = make_surface_metal(dims);
    id baseline = nil;
    void read(unsigned value,Map out) {
        auto deadline=Clock::now()+2s;
        for (;;) @autoreleasepool {
            assert(valid() && Clock::now()<deadline);
            auto config=[SCStreamConfiguration new];
            config.width=dims.width;
            config.height=dims.height;
            config.pixelFormat=kCVPixelFormatType_32BGRA;
            config.showsCursor=NO;
            config.includeChildWindows=NO;
            config.ignoreShadowsSingleWindow=YES;
            auto done=dispatch_semaphore_create(0);
            __block id result=nil;
            [SCScreenshotManager captureSampleBufferWithFilter:filter configuration:config
                completionHandler:^(CMSampleBufferRef sample,NSError* error) {
                    assert(sample && !error);
                    result=(__bridge id)sample;
                    dispatch_semaphore_signal(done);
                }];
            assert(!dispatch_semaphore_wait(done,dispatch_time(DISPATCH_TIME_NOW,2*NSEC_PER_SEC)));
            auto sample=(__bridge CMSampleBufferRef)result;
            if (!matches(CMSampleBufferGetImageBuffer(sample),value)) continue;
            if (baseline) assert(compare_samples(dims,gpu.get(),(__bridge CMSampleBufferRef)baseline,
                                                  sample,out)==Result::accelerated);
            assert(valid());
            baseline=result;
            return;
        }
    }
};

static void verify(Map out,unsigned delta) {
    for (unsigned i=0;i<out.size();i++) {
        unsigned x=i%40;
        bool dirty=i/40==10 && x>=2 && x<=16 && !(x%2) && (delta & (1u<<(x/2-1)));
        assert(out[i]==dirty);
    }
}

struct Oracle {
    id before=nil;
    id current=nil;
    std::vector<uint32_t> expected=std::vector<uint32_t>(dims.tiles());
    void check(Map out,unsigned delta) {
        assert(compare_pixels(dims,(__bridge CVPixelBufferRef)before,
            (__bridge CVPixelBufferRef)current,expected)==Result::cpu);
        assert(std::equal(expected.begin(),expected.end(),out.begin()));
        for (unsigned j=0;j<8;j++)
            if (delta & (1u<<j)) assert(out[402+2*j]);
        before=current;
    }
};

static void regress(std::unique_ptr<WindowStream> stream,Map out,WindowStream::Guard guard) {
    auto any=^bool(CVPixelBufferRef){ return true; };
    auto expected=^bool(CVPixelBufferRef p){ return matches(p,41); };
    assert(stream->read(0,0ms,{},any).state==Observation::failed);
    assert(stream->read(0,0ms,out,nil).state==Observation::failed);
    Timing idle;
    assert(stream->read(UINT64_MAX,1s,out,any).state==Observation::timeout);
    idle.print("stream","idle",0);
    assert(stream->read(0,0ms,out,expected).state==Observation::compared);
    verify(out,0);

    // A static scene may produce no new complete sample at all.
    auto after=mach_absolute_time();
    auto fresh=stream->read(after,100ms,out,expected);
    assert(fresh.state==Observation::timeout ||
           (fresh.state==Observation::compared && fresh.display>after));
    if (fresh.state==Observation::compared) verify(out,0);
    fprintf(stderr,"Static fresh read %s\n",
            fresh.state==Observation::timeout ? "timed out" : "verified");

    // Hold one sample while the producer replaces the pending frame.
    auto fence=mach_absolute_time();
    auto held=stream->read(0,2s,out,^bool(CVPixelBufferRef p) {
        for (int i=42;i<=61;i++) {
            draw(i);
            std::this_thread::sleep_for(24ms);
        }
        return matches(p,41);
    });
    assert(held.state==Observation::compared);
    verify(out,0);
    auto last=^bool(CVPixelBufferRef p){ return matches(p,61); };
    auto next=stream->read(fence,2s,out,last);
    assert(next.state==Observation::compared && next.display>held.display);
    verify(out,41^61);
    assert(stream->read(next.display,40ms,out,expected).state==Observation::timeout);
    assert(stream->read(0,0ms,out,last).state==Observation::compared);
    verify(out,0);

    std::thread cancel([&] {
        @autoreleasepool {
            std::this_thread::sleep_for(30ms);
            stream->cancel();
        }
    });
    auto start=Clock::now();
    assert(stream->read(UINT64_MAX,2s,out,any).state==Observation::cancelled);
    assert(Clock::now()-start<1s);
    cancel.join();
    stream.reset();
    // Admit open and entry to read, then revoke before the pixel predicate.
    __block int checks = 0;
    __block bool exposed = false;
    stream=WindowStream::open(target,dims,^bool{ return guard() && ++checks <= 2; });
    assert(stream);
    auto denied=stream->read(0,2s,out,^bool(CVPixelBufferRef) {
        exposed = true;
        return true;
    });
    assert(denied.state==Observation::stale && !exposed);
    stream.reset();
    stream=WindowStream::open(target,dims,guard);
    assert(stream && stream->read(0,2s,out,last).state==Observation::initial);
    // Resize during acceptance. The second identity check must invalidate it.
    auto resize=^bool(CVPixelBufferRef) {
        ui(^{ [window setContentSize:NSMakeSize(600,350)]; });
        return true;
    };
    assert(stream->read(0,2s,out,resize).state==Observation::stale);
    ui(^{ [window setFrame:frame display:YES]; });
    assert(stream->read(0,0ms,out,any).state==Observation::stale);
    stream.reset();
    stream=WindowStream::open(target,dims,guard);
    assert(stream && stream->read(0,2s,out,last).state==Observation::initial);
    ui(^{ active=false; [window close]; });
    auto closed=stream->read(0,2s,out,any);
    assert(closed.state==Observation::stale || closed.state==Observation::failed);
    assert(!WindowStream::open(target,dims,guard));
    fprintf(stderr,"PASS idle slow consumer fence rejection cancellation resize close\n");
}

static void run(bool persistent) {
    std::vector<uint32_t> out(dims.tiles(),2);
    auto mode=persistent?"stream":"shot";
    WindowStream::Guard guard=^bool{ return valid(); };
    draw(1);
    Timing first;
    std::unique_ptr<Shots> shots;
    std::unique_ptr<WindowStream> stream;
    if (persistent) {
        stream=WindowStream::open(target,dims,guard);
        assert(stream);
    } else shots=std::make_unique<Shots>();
    Oracle oracle;
    auto observed=&oracle;
    auto read=[&](unsigned value,uint64_t fence) {
        if (shots) {
            shots->read(value,out);
            oracle.current=(__bridge id)CMSampleBufferGetImageBuffer((__bridge CMSampleBufferRef)shots->baseline);
            return;
        }
        auto r=stream->read(fence,2s,out,^bool(CVPixelBufferRef p){
            if (!matches(p,value)) return false;
            observed->current=(__bridge id)p;
            return true;
        });
        if (r.state!=Observation::initial && r.state!=Observation::compared)
            fprintf(stderr,"state %d value %u\n",int(r.state),value);
        if (value==1) assert(r.state==Observation::initial);
        else assert(r.state==Observation::compared &&
                    (r.path==Result::accelerated || r.path==Result::cpu || r.path==Result::fallback));
        assert(r.display>fence);
    };
    read(1,0);
    first.print(mode,"first",0);
    oracle.before=oracle.current;
    for (unsigned n=2;n<=41;n++) @autoreleasepool {
        Timing t;
        auto fence=mach_absolute_time();
        draw(n);
        read(n,fence);
        t.print(mode,"transition",n-2);
        oracle.check(out,n^(n-1));
    }
    for (int i=0;i<40;i++) @autoreleasepool {
        Timing t;
        read(41,0);
        t.print(mode,persistent?"latest":"unchanged",i);
        oracle.check(out,0);
    }
    oracle.current=oracle.before=nil;
    if (persistent) regress(std::move(stream),out,guard);
}
int main(int argc,char** argv) {
    @autoreleasepool {
        assert(!WindowStream::open(nil,dims,nil));
        assert(!WindowStream::open(nil,{8193,8193},^bool{ abort(); }));
        if (argc==1) return 0;
        bool persistent=!strcmp(argv[1],"--stream");
        assert(argc==2 && (persistent || !strcmp(argv[1],"--shot")));
        if (!CGPreflightScreenCaptureAccess()) { fprintf(stderr,"Skipped: no access\n"); return 77; }
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        window=[[NSWindow alloc] initWithContentRect:NSMakeRect(20,20,640,360)
            styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:NO];
        window.releasedWhenClosed=NO;
        window.ignoresMouseEvents=YES;
        window.hasShadow=NO;
        window.backgroundColor=NSColor.blackColor;
        bits=[NSMutableArray new];
        for (unsigned i=0;i<8;i++) {
            auto v=[[NSView alloc] initWithFrame:NSMakeRect(34+32*i,186,12,12)];
            v.wantsLayer=YES;
            v.layer.backgroundColor=NSColor.blackColor.CGColor;
            [window.contentView addSubview:v];
            [bits addObject:v];
        }
        [window orderBack:nil];
        [window display];
        [CATransaction flush];
        frame=window.frame;
        assert(!NSApp.active && !window.keyWindow);
        auto wid=window.windowNumber;
        [SCShareableContent getCurrentProcessShareableContentWithCompletionHandler:
            ^(SCShareableContent* content,NSError* error) {
                assert(!error);
                for (SCWindow* w in content.windows)
                    if (w.windowID==wid && w.owningApplication.processID==getpid()) target=w;
                assert(target);
                dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
                    @autoreleasepool {
                        puts("mode,test,round,wall_us,cpu_us,rss_kib");
                        run(persistent);
                        ui(^{ if (active) [window close]; });
                    }
                    exit(0);
                });
            }];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,60*NSEC_PER_SEC),
                       dispatch_get_global_queue(QOS_CLASS_DEFAULT,0), ^{ abort(); });
        [NSApp run];
    }
}
