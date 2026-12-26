#import "Native.h"

int geometry(MDTarget *t, CGRect *rect) {
    int rc = MD_OK;
    id position = attribute(t->window, @"AXPosition", &rc);
    id size = attribute(t->window, @"AXSize", &rc);
    if (rc != MD_OK) return rc;
    if (!position || !size ||
        CFGetTypeID((__bridge CFTypeRef)position) != AXValueGetTypeID() ||
        CFGetTypeID((__bridge CFTypeRef)size) != AXValueGetTypeID() ||
        !AXValueGetValue((__bridge AXValueRef)position, kAXValueCGPointType, &rect->origin) ||
        !AXValueGetValue((__bridge AXValueRef)size, kAXValueCGSizeType, &rect->size) ||
        CGRectIsEmpty(*rect) || !isfinite(rect->origin.x) || !isfinite(rect->origin.y) ||
        !isfinite(rect->size.width) || !isfinite(rect->size.height) ||
        rect->size.width > 32768 || rect->size.height > 32768) return MD_REFUSED;
    return MD_OK;
}

// AX exposes no public WindowServer ID. Require a unique geometric and title match,
// then pin that ID. Do not switch to a different window after a close or rename.
int bindPixels(MDTarget *t) {
    CGRect frame;
    int rc = geometry(t, &frame);
    if (rc != MD_OK) return rc;
    // A desktop-independent filter never follows a new window. Recheck the
    // original AX identity and geometry on warm reads without a server census.
    if (t->stream && CGRectEqualToRect(t->bounds, frame)) return MD_OK;
    if (!CGPreflightScreenCaptureAccess()) return MD_REFUSED;
    NSArray *list = CFBridgingRelease(CGWindowListCopyWindowInfo(
        t->windowID ? kCGWindowListOptionIncludingWindow : kCGWindowListOptionAll, t->windowID));
    CGWindowID found = 0;
    for (NSDictionary *info in list) {
        if ([info[(id)kCGWindowOwnerPID] intValue] != t->pid ||
            [info[(id)kCGWindowLayer] intValue] != 0) continue;
        CGRect b;
        if (!CGRectMakeWithDictionaryRepresentation((__bridge CFDictionaryRef)info[(id)kCGWindowBounds], &b))
            return MD_REFUSED;
        if (!CGRectEqualToRect(b, frame)) continue;
        if (found || ![info[(id)kCGWindowName] isEqual:t->title]) return MD_REFUSED;
        found = [info[(id)kCGWindowNumber] unsignedIntValue];
    }
    if (!found || (t->windowID && found != t->windowID)) return MD_STALE;
    t->windowID = found;
    if (!CGRectEqualToRect(t->bounds, frame)) {
        stopPixels(t);
        t->bounds = frame;
        [t change];
    }
    return MD_OK;
}

@interface MDOutput : NSObject <SCStreamOutput, SCStreamDelegate>
@property (weak) MDTarget *target;
@property (strong) id latest;
@property BOOL failed;
@end

@implementation MDOutput
- (void)stream:(SCStream *)stream didStopWithError:(NSError *)error {
    MDTarget *t = self.target;
    if (!t) return;
    [t->condition lock];
    self.failed = YES;
    self.latest = nil;
    t->generation++;
    [t->condition broadcast];
    [t->condition unlock];
}
- (void)stream:(SCStream *)stream didOutputSampleBuffer:(CMSampleBufferRef)sample
        ofType:(SCStreamOutputType)type {
    MDTarget *t = self.target;
    if (!t) return;
    NSArray *a = (__bridge NSArray *)CMSampleBufferGetSampleAttachmentsArray(sample, false);
    NSNumber *status = a.firstObject[SCStreamFrameInfoStatus];
    if (!status || status.integerValue == SCFrameStatusIdle) return;
    CVPixelBufferRef image = CMSampleBufferGetImageBuffer(sample);
    [t->condition lock];
    self.latest = status.integerValue == SCFrameStatusComplete ? (__bridge id)image : nil;
    t->generation++;
    [t->condition broadcast];
    [t->condition unlock];
}
@end

void stopPixels(MDTarget *t) {
    MDOutput *output = t->sink;
    output.target = nil;
    [t->stream stopCaptureWithCompletionHandler:nil];
    t->stream = nil;
    t->sink = nil;
    t->delivered = NO;
}

static int start(MDTarget *t) {
    // The reply can outlive a timeout. Keep only the reply box alive.
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    __block SCWindow *match = nil;
    CGWindowID wid = t->windowID;
    [SCShareableContent getShareableContentExcludingDesktopWindows:YES onScreenWindowsOnly:NO
        completionHandler:^(SCShareableContent *content, NSError *error) {
            for (SCWindow *w in content.windows) if (w.windowID == wid) match = w;
            dispatch_semaphore_signal(done);
        }];
    if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 3*NSEC_PER_SEC)))
        return MD_TIMEOUT;
    if (!match || match.owningApplication.processID != t->pid || ![match.title isEqual:t->title] ||
        !CGRectEqualToRect(match.frame, t->bounds)) return MD_STALE;
    SCContentFilter *filter = [[SCContentFilter alloc] initWithDesktopIndependentWindow:match];
    double scale = filter.pointPixelScale;
    if (!isfinite(scale) || scale < 1 || scale > 4) return MD_UNSUPPORTED;
    uint32_t width = (uint32_t)ceil(t->bounds.size.width * scale);
    uint32_t height = (uint32_t)ceil(t->bounds.size.height * scale);
    if (!width || !height || (uint64_t)width * height > 67108864) return MD_REFUSED;
    t->pixelWidth = width;
    t->pixelHeight = height;
    SCStreamConfiguration *config = [SCStreamConfiguration new];
    config.width = width;
    config.height = height;
    config.pixelFormat = kCVPixelFormatType_32BGRA;
    config.ignoreShadowsSingleWindow = YES;
    config.includeChildWindows = NO;
    config.showsCursor = NO;
    config.queueDepth = 3;
    config.minimumFrameInterval = CMTimeMake(1,60);
    MDOutput *output = [MDOutput new];
    output.target = t;
    SCStream *stream = [[SCStream alloc] initWithFilter:filter configuration:config delegate:output];
    if (![stream addStreamOutput:output type:SCStreamOutputTypeScreen
             sampleHandlerQueue:dispatch_queue_create("md.frames", DISPATCH_QUEUE_SERIAL) error:nil])
        return MD_UNSUPPORTED;
    t->stream = stream;
    t->sink = output;
    [stream startCaptureWithCompletionHandler:^(NSError *error) {
        if (error) [output stream:stream didStopWithError:error];
    }];
    return MD_OK;
}

int32_t md_frame(md_session *s, uint8_t *out, uint32_t capacity, uint32_t *width, uint32_t *height) {
    @autoreleasepool {
        if (!s || !width || !height || width == height) return MD_REFUSED;
        *width = *height = 0;
        MDTarget *t = targetOf(s);
        int rc = validate(t);
        if (rc != MD_OK) return rc;

        rc = bindPixels(t);
        if (rc != MD_OK) return rc;
        if (!t->stream) {
            rc = start(t);
            if (rc != MD_OK) return rc;
        }
        *width = t->pixelWidth;
        *height = t->pixelHeight;
        if (!out || capacity < *width * *height * 4) return MD_UNMET;
        MDOutput *output = t->sink;
        NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:2];
        [t->condition lock];
        while (!t->cancelled && !output.failed && !output.latest)
            if (![t->condition waitUntilDate:deadline]) break;
        id __attribute__((objc_precise_lifetime)) image = output.latest;
        uint64_t observed = t->generation;
        rc = t->cancelled ? MD_CANCELLED : output.failed ? MD_UNKNOWN : image ? MD_OK : MD_TIMEOUT;
        [t->condition unlock];
        if (rc != MD_OK) {
            stopPixels(t);
            return rc;
        }
        rc = validate(t);
        if (rc != MD_OK) return rc;
        CGRect current;
        rc = geometry(t, &current);
        if (rc == MD_OK && !CGRectEqualToRect(t->bounds, current)) {
            stopPixels(t);
            [t change];
            return MD_STALE;
        }
        if (rc != MD_OK) return rc;
        CVPixelBufferRef buffer = (__bridge CVPixelBufferRef)image;
        size_t row = *width * 4, stride = CVPixelBufferGetBytesPerRow(buffer);
        if (CVPixelBufferGetWidth(buffer) != *width || CVPixelBufferGetHeight(buffer) != *height ||
            CVPixelBufferGetPixelFormatType(buffer) != kCVPixelFormatType_32BGRA || stride < row ||
            CVPixelBufferLockBaseAddress(buffer, kCVPixelBufferLock_ReadOnly)) return MD_UNKNOWN;
        const uint8_t *src = CVPixelBufferGetBaseAddress(buffer);
        if (src) for (size_t i = 0; i < *height; i++) memcpy(out + i*row, src + i*stride, row);
        CVPixelBufferUnlockBaseAddress(buffer, kCVPixelBufferLock_ReadOnly);
        if (!src) return MD_UNKNOWN;
        t->delivered = YES;
        t->frameGeneration = observed;
        return MD_OK;
    }
}
