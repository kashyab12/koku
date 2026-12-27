#import <AppKit/AppKit.h>
#import <ScreenCaptureKit/ScreenCaptureKit.h>
#import "md_driver.h"

#define AX(node) ((__bridge AXUIElementRef)(node))

@class MDProbeIndex;
@interface MDTarget : NSObject {
@public
    pid_t pid;
    uint32_t flags;
    NSString *title;
    uint64_t started;
    id app, window, observer;
    NSThread *thread;
    dispatch_source_t exitSource;
    NSCondition *condition;
    BOOL ready, cancelled, stopped;
    uint64_t generation, frameGeneration;
    CGWindowID windowID;
    CGRect bounds;
    uint32_t pixelWidth, pixelHeight;
    SCStream *stream;
    id sink;
    BOOL delivered;
    BOOL incremental;
    uint64_t topology;
    MDProbeIndex *probe;
}
- (void)listen;
- (void)change;
- (void)notifyChange:(BOOL)structural;
- (int)check:(uint64_t)expected;
@end

id attribute(id node, NSString *key, int *error);
uint64_t processStart(pid_t pid);
int validate(MDTarget *target);
int scan(MDTarget *target, NSString *role, NSString *name, id *match, NSMutableArray *rows);
int geometry(MDTarget *target, CGRect *rect);
int bindPixels(MDTarget *target);
void stopPixels(MDTarget *target);
int postInput(MDTarget *target, uint64_t expected, int op, NSString *value,
              int x, int y, int x2, int y2);

static inline MDTarget *targetOf(md_session *s) {
    return (__bridge MDTarget *)s;
}

NSArray *eventPlan(MDTarget *t, int op, NSString *v, int x, int y, int x2, int y2);
