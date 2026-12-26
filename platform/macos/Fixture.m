#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>

@interface LabWindow : NSWindow
@property BOOL simulatedModal;
@property (strong) NSAccessibilityElement *simulatedSheet;
@end
@implementation LabWindow
- (NSArray *)accessibilityChildren {
    NSArray *children = [super accessibilityChildren];
    if (!self.simulatedSheet) return children;
    return [children arrayByAddingObject:self.simulatedSheet];
}
- (BOOL)isAccessibilityModal { return self.simulatedModal || [super isAccessibilityModal]; }
- (BOOL)canBecomeKeyWindow { return NO; }
- (BOOL)canBecomeMainWindow { return NO; }
- (NSRect)constrainFrameRect:(NSRect)frame toScreen:(NSScreen *)screen { return frame; }
@end

static LabWindow *makeWindow(void) {
    LabWindow *w = [[LabWindow alloc] initWithContentRect:NSMakeRect(-32000,-32000,360,240)
        styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    w.title = @"Driver fixture";
    w.animationBehavior = NSWindowAnimationBehaviorNone;
    w.ignoresMouseEvents = YES;
    w.restorable = NO;
    [w setFrameOrigin:NSMakePoint(-32000,-32000)];
    w.releasedWhenClosed = NO;
    w.backgroundColor = NSColor.redColor;
    for (NSScreen *s in NSScreen.screens) if (NSIntersectsRect(w.frame,s.frame)) exit(6);
    [w orderBack:nil];
    return w;
}

@interface Lab : NSObject {
    LabWindow *window, *other;
    NSButton *button, *duplicate;
    NSTextField *field, *result;
    int count;
}
@end
@implementation Lab
- (NSButton *)makeButton:(int)x {
    NSButton *b = [NSButton buttonWithTitle:@"Advance" target:self action:@selector(press:)];
    b.frame = NSMakeRect(x,20,130,32);
    [window.contentView addSubview:b];
    return b;
}
- (void)press:(id)sender {
    ++count;
    result.stringValue = [NSString stringWithFormat:@"%d",count];
}
- (void)command:(NSString *)cmd {
    if ([cmd isEqual:@"start"]) {
        window = makeWindow();
        button = [self makeButton:20];
        field = [[NSTextField alloc] initWithFrame:NSMakeRect(20,70,250,30)];
        field.stringValue = @"Empty";
        field.accessibilityLabel = @"Entry";
        result = [NSTextField labelWithString:@"0"];
        result.frame = NSMakeRect(20,110,120,30);
        result.accessibilityLabel = @"Result";
        NSSecureTextField *secure = [[NSSecureTextField alloc] initWithFrame:NSMakeRect(20,150,200,30)];
        secure.accessibilityLabel = @"Protected";
        secure.stringValue = @"omit-this-marker";
        [window.contentView addSubview:secure];
        [window.contentView addSubview:field];
        [window.contentView addSubview:result];
    }
    if ([cmd isEqual:@"blue"]) {
        window.backgroundColor = NSColor.blueColor;
        [window display];
    }
    if ([cmd isEqual:@"notify"]) {
        result.stringValue = @"Changed";
        NSAccessibilityPostNotification(result, NSAccessibilityValueChangedNotification);
    }
    if ([cmd isEqual:@"duplicate"]) duplicate = [self makeButton:170];
    if ([cmd isEqual:@"reset"]) [duplicate removeFromSuperview];
    if ([cmd isEqual:@"disable"]) button.enabled = NO;
    if ([cmd isEqual:@"enable"]) button.enabled = YES;
    if ([cmd isEqual:@"modal"]) window.simulatedModal = YES;
    if ([cmd isEqual:@"dismiss"]) window.simulatedModal = NO;
    if ([cmd isEqual:@"other"]) other = makeWindow();
    if ([cmd isEqual:@"close"]) { [other close]; other = nil; }
    if ([cmd isEqual:@"replace"]) {
        [window close];
        window = makeWindow();
    }
    if ([cmd isEqual:@"sheet"]) window.simulatedSheet =
        [NSAccessibilityElement accessibilityElementWithRole:NSAccessibilitySheetRole
            frame:window.frame label:@"Fixture sheet" parent:window];
    for (NSWindow *w in NSApp.windows) {
        if (w.isMainWindow || w.isKeyWindow || NSApp.active) exit(3);
        for (NSScreen *s in NSScreen.screens)
            if (w.visible && NSIntersectsRect(w.frame,s.frame)) exit(4);
    }
    NSData *data = [NSJSONSerialization dataWithJSONObject:@{@"count":@(count),@"value":field.stringValue,
        @"sheet":@(window.simulatedSheet != nil),@"active":@(NSApp.active)} options:0 error:nil];
    fwrite(data.bytes,1,data.length,stdout);
    puts("");
    fflush(stdout);
}
@end

int main(void) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        if (NSApp.activationPolicy != NSApplicationActivationPolicyProhibited) return 2;
        for (NSString *name in @[NSApplicationDidBecomeActiveNotification,NSWindowDidBecomeKeyNotification,
                                 NSWindowDidBecomeMainNotification])
            [NSNotificationCenter.defaultCenter addObserverForName:name object:nil queue:nil
                                                       usingBlock:^(NSNotification *note) { exit(5); }];
        Lab *lab = [Lab new];
        dispatch_async(dispatch_get_main_queue(), ^{ [lab command:@"start"]; });
        dispatch_async(dispatch_get_global_queue(0,0), ^{
            char buf[64];
            while (fgets(buf,sizeof buf,stdin)) {
                @autoreleasepool {
                    buf[strcspn(buf,"\n")] = 0;
                    NSString *cmd = @(buf);
                    dispatch_async(dispatch_get_main_queue(), ^{ [lab command:cmd]; });
                }
            }
            exit(0);
        });
        [NSApp run];
    }
}
