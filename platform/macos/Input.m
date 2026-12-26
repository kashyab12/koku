#import "Native.h"
#import <Carbon/Carbon.h>

static CGEventRef keyboard(NSString *value, BOOL text, BOOL down) {
    if (!value.length) return NULL;
    CGKeyCode code = 0;
    CGEventFlags flags = 0;
    if (text) {
        if (value.length > 20 ||
            [value rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location != NSNotFound)
            return NULL;
    } else {
        NSArray *parts = [value componentsSeparatedByString:@"+"];
        NSDictionary *modifiers = @{@"Control":@(kCGEventFlagMaskControl), @"Meta":@(kCGEventFlagMaskCommand),
            @"Shift":@(kCGEventFlagMaskShift), @"Alt":@(kCGEventFlagMaskAlternate)};
        for (NSUInteger i = 0; i+1 < parts.count; ++i) {
            CGEventFlags flag = [modifiers[parts[i]] unsignedLongLongValue];
            if (!flag || flags & flag) return NULL;
            flags |= flag;
        }
        NSString *key = parts.lastObject;
        NSDictionary *special = @{@"Enter":@36, @"Escape":@53, @"Space":@49, @"Tab":@48,
            @"Backspace":@51, @"Delete":@117, @"Left":@123, @"Right":@124, @"Down":@125,
            @"Up":@126, @"Home":@115, @"End":@119, @"PageUp":@116, @"PageDown":@121,
            @"F1":@122, @"F2":@120, @"F3":@99, @"F4":@118, @"F5":@96, @"F6":@97,
            @"F7":@98, @"F8":@100, @"F9":@101, @"F10":@109, @"F11":@103, @"F12":@111};
        if (special[key]) code = [special[key] unsignedShortValue];
        else {
            // Physical ANSI key positions, including the unused ISO slot at 10.
            NSString *ansi = @"ASDFHGZXCV BQWERYT123465=97-80]OU[IP LJ\'K;\\,/N.M  `";
            NSUInteger pos = [ansi rangeOfString:key options:NSLiteralSearch].location;
            if (key.length != 1 || pos == NSNotFound || pos == 10) return NULL;
            code = (CGKeyCode)pos;
        }
    }
    CGEventRef event = CGEventCreateKeyboardEvent(NULL, code, down);
    if (!event) return NULL;
    CGEventSetFlags(event, flags);
    if (text) {
        UniChar units[20];
        [value getCharacters:units range:NSMakeRange(0,value.length)];
        CGEventKeyboardSetUnicodeString(event, value.length, units);
    }
    return event;
}

static CGPoint translate(MDTarget *t, int x, int y) {
    return CGPointMake(t->bounds.origin.x + (x+0.5) * t->bounds.size.width / t->pixelWidth,
                       t->bounds.origin.y + (y+0.5) * t->bounds.size.height / t->pixelHeight);
}

static BOOL inside(MDTarget *t, int x, int y) {
    return x >= 0 && y >= 0 && (uint32_t)x < t->pixelWidth && (uint32_t)y < t->pixelHeight;
}

static CGEventRef mouse(CGEventType type, CGPoint p) {
    CGEventRef event = CGEventCreateMouseEvent(NULL, type, p, kCGMouseButtonLeft);
    if (event) {
        CGEventSetFlags(event, 0);
        if (type != kCGEventMouseMoved)
            CGEventSetIntegerValueField(event, kCGMouseEventClickState, 1);
    }
    return event;
}

NSArray *eventPlan(MDTarget *t, int op, NSString *v, int x, int y, int x2, int y2) {
    NSMutableArray *events = [NSMutableArray array];
    if (op == MD_KEY || op == MD_TEXT) {
        for (int i = 0; i < 2; ++i) {
            id event = CFBridgingRelease(keyboard(v, op == MD_TEXT, i == 0));
            if (!event) return nil;
            [events addObject:event];
        }
        return events;
    }
    if (!t->delivered || !inside(t, x, y) || (op == MD_DRAG && !inside(t, x2, y2))) return nil;
    CGPoint p = translate(t,x,y);
    if (op == MD_SCROLL) {
        if ((!x2 && !y2) || x2 < -100 || x2 > 100 || y2 < -100 || y2 > 100) return nil;
        CGEventRef scroll = CGEventCreateScrollWheelEvent(NULL, kCGScrollEventUnitLine, 2, -y2, -x2);
        if (!scroll) return nil;
        CGEventSetLocation(scroll,p);
        CGEventSetFlags(scroll,0);
        return @[CFBridgingRelease(scroll)];
    }
    if (op == MD_MOVE) {
        id move = CFBridgingRelease(mouse(kCGEventMouseMoved,p));
        return move ? @[move] : nil;
    }
    id down = CFBridgingRelease(mouse(kCGEventLeftMouseDown,p));
    if (!down) return nil;
    [events addObject:down];
    if (op == MD_DRAG) {
        if (x == x2 && y == y2) return nil;
        CGPoint q = translate(t,x2,y2);
        int steps = MIN(32, MAX(2, (int)ceil(hypot(q.x-p.x,q.y-p.y)/12)));
        for (int i = 1; i <= steps; ++i) {
            CGPoint mid = CGPointMake(p.x + (q.x-p.x)*i/steps, p.y + (q.y-p.y)*i/steps);
            id drag = CFBridgingRelease(mouse(kCGEventLeftMouseDragged,mid));
            if (!drag) return nil;
            [events addObject:drag];
        }
        p = q;
    }
    id up = CFBridgingRelease(mouse(kCGEventLeftMouseUp,p));
    if (!up) return nil;
    [events addObject:up];
    return events;
}

static int focus(MDTarget *t, BOOL keys, id *initial) {
    int rc = MD_OK;
    if (![attribute(t->app, @"AXFrontmost", &rc) isEqual:@YES] ||
        ![attribute(t->app, @"AXFocusedWindow", &rc) isEqual:t->window] ||
        NSWorkspace.sharedWorkspace.frontmostApplication.processIdentifier != t->pid ||
        processStart(t->pid) != t->started ||
        IsSecureEventInputEnabled()) return MD_REFUSED;
    if (keys) {
        id focused = attribute(t->app, @"AXFocusedUIElement", &rc);
        if (!focused || (*initial && ![*initial isEqual:focused]) ||
            (![focused isEqual:t->window] && ![attribute(focused, @"AXWindow", &rc) isEqual:t->window]) ||
            [attribute(focused, @"AXSubrole", &rc) isEqual:@"AXSecureTextField"]) return MD_REFUSED;
        *initial = focused;
    }
    return rc;
}

static BOOL hit(MDTarget *t, CGPoint p) {
    // Reject occlusion, even for overlays that might pass clicks through.
    NSArray *list = CFBridgingRelease(CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly,0));
    for (NSDictionary *item in list) {
        CGRect b;
        if (!CGRectMakeWithDictionaryRepresentation((__bridge CFDictionaryRef)item[(id)kCGWindowBounds], &b))
            return NO;
        if (!CGRectContainsPoint(b,p)) continue;
        return [item[(id)kCGWindowNumber] unsignedIntValue] == t->windowID &&
               [item[(id)kCGWindowOwnerPID] intValue] == t->pid && CGRectEqualToRect(t->bounds,b);
    }
    return NO;
}

int postInput(MDTarget *t, uint64_t expected, int op, NSString *value, int x, int y, int x2, int y2) {
    BOOL keys = op == MD_KEY || op == MD_TEXT;
    if (!CGPreflightPostEventAccess()) return MD_REFUSED;
    id initial = nil;
    int rc = focus(t,keys,&initial);
    if (rc != MD_OK) return rc;
    rc = scan(t,nil,nil,NULL,nil);
    if (rc != MD_OK) return rc;
    if (!keys) {
        if (!t->delivered) return MD_REFUSED;
        if (t->frameGeneration != expected) return MD_STALE;
        rc = bindPixels(t);
        if (rc != MD_OK) return rc;
        if (!t->delivered) return MD_STALE;
    }
    NSArray *events = eventPlan(t,op,value,x,y,x2,y2);
    if (!events) return MD_UNSUPPORTED;
    if (!keys) for (id item in events)
        if (!hit(t,CGEventGetLocation((__bridge CGEventRef)item))) return MD_REFUSED;
    BOOL sent = NO;
    for (id item in events) {
        CGEventRef event = (__bridge CGEventRef)item;
        rc = focus(t,keys,&initial);
        if (rc == MD_OK && !keys && !hit(t,CGEventGetLocation(event))) rc = MD_STALE;
        if (rc == MD_OK) rc = [t check:sent ? 0 : expected];
        if (rc != MD_OK) {
            if (sent) [t change];
            return sent ? MD_UNKNOWN : rc;
        }
        CGEventPostToPid(t->pid,event);
        sent = YES;
    }
    [t change];
    return MD_OK;
}
