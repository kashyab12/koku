// Exercise the exact event builder without posting anything.
#import "Native.h"
#include <assert.h>

static CGEventRef event(NSArray *events, NSUInteger i) {
    return (__bridge CGEventRef)events[i];
}

int main(void) {
    @autoreleasepool {
        MDTarget *t = [MDTarget new];
        t->bounds = CGRectMake(-400, 10, 200, 100);
        t->pixelWidth = 400;
        t->pixelHeight = 200;
        assert(!eventPlan(t,MD_CLICK,nil,0,0,0,0));
        t->delivered = YES;
        for (int op = MD_CLICK; op <= MD_MOVE; ++op) {
            if (op == MD_KEY || op == MD_TEXT) continue;
            assert(!eventPlan(t,op,nil,-1,0,1,1));
            assert(!eventPlan(t,op,nil,400,0,1,1));
            assert(!eventPlan(t,op,nil,0,200,1,1));
        }
        NSArray *click = eventPlan(t,MD_CLICK,nil,0,0,0,0);
        assert(click.count == 2 && CGEventGetType(event(click,0)) == kCGEventLeftMouseDown);
        assert(CGEventGetType(event(click,1)) == kCGEventLeftMouseUp);
        assert(CGPointEqualToPoint(CGEventGetLocation(event(click,0)), CGPointMake(-399.75,10.25)));
        NSArray *move = eventPlan(t,MD_MOVE,nil,399,199,0,0);
        assert(CGEventGetType(event(move,0)) == kCGEventMouseMoved);
        assert(CGPointEqualToPoint(CGEventGetLocation(event(move,0)), CGPointMake(-200.25,109.75)));
        assert(!eventPlan(t,MD_DRAG,nil,0,0,400,199));
        assert(!eventPlan(t,MD_DRAG,nil,0,0,0,0));
        NSArray *drag = eventPlan(t,MD_DRAG,nil,0,0,399,199);
        assert(drag.count > 3 && drag.count <= 34);
        for (NSUInteger i=1; i+1<drag.count; ++i)
            assert(CGEventGetType(event(drag,i)) == kCGEventLeftMouseDragged);
        assert(CGPointEqualToPoint(CGEventGetLocation(event(drag,drag.count-1)),
                                   CGEventGetLocation(event(move,0))));
        assert(!eventPlan(t,MD_SCROLL,nil,0,0,0,0));
        assert(!eventPlan(t,MD_SCROLL,nil,0,0,INT_MIN,1));
        NSArray *scroll = eventPlan(t,MD_SCROLL,nil,20,20,2,-3);
        assert(CGEventGetIntegerValueField(event(scroll,0),kCGScrollWheelEventDeltaAxis1) == 3);
        assert(CGEventGetIntegerValueField(event(scroll,0),kCGScrollWheelEventDeltaAxis2) == -2);
        for (NSString *bad in @[@"", @"Meta+", @"Meta+Meta+A", @"Foo+Z", @"Meta+abc", @"ß"])
            assert(!eventPlan(t,MD_KEY,bad,0,0,0,0));
        NSArray *key = eventPlan(t,MD_KEY,@"Control+Shift+A",0,0,0,0);
        assert(key.count == 2 && CGEventGetType(event(key,0)) == kCGEventKeyDown);
        assert(CGEventGetType(event(key,1)) == kCGEventKeyUp);
        assert(CGEventGetFlags(event(key,0)) == (kCGEventFlagMaskShift | kCGEventFlagMaskControl));
        assert(CGEventGetIntegerValueField(event(key,0),kCGKeyboardEventKeycode) == 0);
        NSArray *save = eventPlan(t,MD_KEY,@"Meta+S",0,0,0,0);
        assert(CGEventGetIntegerValueField(event(save,0),kCGKeyboardEventKeycode) == 1);
        assert(CGEventGetFlags(event(save,0)) == kCGEventFlagMaskCommand);
        assert(!eventPlan(t,MD_TEXT,@"123456789012345678901",0,0,0,0));
        assert(!eventPlan(t,MD_TEXT,@"\n",0,0,0,0));
        NSString *text = @"🌲你好";
        NSArray *pair = eventPlan(t,MD_TEXT,text,0,0,0,0);
        UniChar units[20];
        UniCharCount n = 0;
        CGEventKeyboardGetUnicodeString(event(pair,0),20,&n,units);
        NSString *decoded = [NSString stringWithCharacters:units length:n];
        assert([decoded isEqual:text]);
        puts("Event planning passed without posting events");
    }
}
