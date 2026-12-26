#import <Metal/Metal.h>
#include "frame.hpp"

static const char* shader=R"(
#include <metal_stdlib>
using namespace metal;
kernel void diff(device const uint* a [[buffer(0)]], device const uint* b [[buffer(1)]],
                 device uint* out [[buffer(2)]],constant uint4& sz [[buffer(3)]],
                 uint t [[threadgroup_position_in_grid]],uint lane [[thread_index_in_threadgroup]]) {
    uint x=t%sz.w*32+lane, y=t/sz.w*32;
    bool changed=false;
    for(uint j=y;j<min(y+32,sz.y);j++) {
        uint i=j*sz.z+x;
        if(simd_any(x<sz.x && a[i]!=b[i])) { changed=true; break; }
    }
    if(lane==0) out[t]=changed;
})";
void check(bool ok) { if(!ok) throw Unavailable{}; }
struct Metal:Accelerator {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> pipe;
    id<MTLBuffer> a,b,da,db,result;
    Metal(const Frame& f,bool upload,unsigned adapter) {
        @autoreleasepool {
            device=MTLCreateSystemDefaultDevice();
            check(adapter==0 && device && device.hasUnifiedMemory);
            fprintf(stderr,"Metal %s unified\n",device.name.UTF8String);
            queue=[device newCommandQueue];
            auto lib=[device newLibraryWithSource:[NSString stringWithUTF8String:shader] options:nil error:nil];
            pipe=[device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"diff"] error:nil];
            check(queue && pipe && pipe.threadExecutionWidth==32);
            a=[device newBufferWithBytes:f.a.data() length:f.bytes() options:MTLResourceStorageModeShared];
            b=[device newBufferWithBytes:f.b.data() length:f.bytes() options:MTLResourceStorageModeShared];
            result=[device newBufferWithLength:4*f.count options:MTLResourceStorageModeShared];
            if(upload) {
                da=[device newBufferWithLength:f.bytes() options:MTLResourceStorageModePrivate];
                db=[device newBufferWithLength:f.bytes() options:MTLResourceStorageModePrivate];
                check(da && db);
            }
            check(a && b && result);
        }
    }
    size_t allocated() const override {
        return a.allocatedSize+b.allocatedSize+result.allocatedSize+da.allocatedSize+db.allocatedSize;
    }
    Timing run(const Frame& f,Words& out,bool upload) override {
        @autoreleasepool {
            Timing times;
            auto cmd=[queue commandBuffer];
            check(cmd!=nil);
            if(upload) {
                auto start=Tick::now();
                auto copy=[cmd blitCommandEncoder];
                check(copy!=nil);
                [copy copyFromBuffer:a sourceOffset:0 toBuffer:da destinationOffset:0 size:f.bytes()];
                [copy copyFromBuffer:b sourceOffset:0 toBuffer:db destinationOffset:0 size:f.bytes()];
                [copy endEncoding];
                times.transfer=us(start);
            }
            unsigned dims[]={f.w,f.h,f.pitch,f.cols};
            auto enc=[cmd computeCommandEncoder];
            check(enc!=nil);
            [enc setComputePipelineState:pipe];
            [enc setBuffer:(upload?da:a) offset:0 atIndex:0];
            [enc setBuffer:(upload?db:b) offset:0 atIndex:1];
            [enc setBuffer:result offset:0 atIndex:2];
            [enc setBytes:dims length:sizeof dims atIndex:3];
            [enc dispatchThreadgroups:MTLSizeMake(f.count,1,1) threadsPerThreadgroup:MTLSizeMake(32,1,1)];
            [enc endEncoding];
            auto start=Tick::now();
            [cmd commit];
            [cmd waitUntilCompleted];
            check(cmd.status==MTLCommandBufferStatusCompleted);
            memcpy(out.data(),result.contents,out.size()*4);
            times.sync=us(start);
            times.gpu=(cmd.GPUEndTime-cmd.GPUStartTime)*1e6;
            require(times.gpu>0);
            return times;
        }
    }
};
unique_ptr<Accelerator> create(const Frame& f,bool upload,unsigned adapter) {
    return make_unique<Metal>(f,upload,adapter);
}
