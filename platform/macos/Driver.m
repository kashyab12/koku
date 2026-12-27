#import "Native.h"
#include <unistd.h>
#include <libproc.h>

// Keep only AX identities, edges and the current plan's selector bindings.
// The observer never touches the owner graph.
@interface MDProbeIndex : NSObject {
@public
    NSString *role;
    NSMutableDictionary<NSString *, id> *targets;
    NSMapTable *edges;
}
@end
@implementation MDProbeIndex
@end

typedef struct {
    MDProbeIndex *next;
    NSMutableSet *seen;
    NSDictionary *wants;
    NSSet *dirty;
    NSMutableIndexSet *invalid;
    uint64_t generation;
    NSUInteger reused, visited;
} MDObservation;

static void changed(AXObserverRef observer, AXUIElementRef item, CFStringRef event, void *context) {
    MDTarget *t = (__bridge MDTarget *)context;
    [t notifyChange:(__bridge id)item];
}

@implementation MDTarget
- (void)listen {
    @autoreleasepool {
        CFRunLoopSourceRef source = AXObserverGetRunLoopSource((__bridge AXObserverRef)observer);
        CFRunLoopAddSource(CFRunLoopGetCurrent(), source, kCFRunLoopDefaultMode);
        [condition lock];
        ready = YES;
        [condition broadcast];
        [condition unlock];
        while (!NSThread.currentThread.cancelled) {
            @autoreleasepool { CFRunLoopRunInMode(kCFRunLoopDefaultMode, 60, true); }
        }
        CFRunLoopRemoveSource(CFRunLoopGetCurrent(), source, kCFRunLoopDefaultMode);
        [condition lock];
        stopped = YES;
        [condition broadcast];
        [condition unlock];
    }
}
- (void)finishListening { [NSThread.currentThread cancel]; }
- (void)change { [self notifyChange:nil]; }
- (void)notifyChange:(id)item {
    [condition lock];
    if (incremental && ![dirty containsObject:window]) {
        if (!item || dirty.count >= 128) {
            [dirty removeAllObjects];
            [dirty addObject:window];
        } else {
            [dirty addObject:item];
        }
    }
    generation++;
    [condition broadcast];
    [condition unlock];
}
- (int)check:(uint64_t)expected {
    [condition lock];
    int rc = cancelled ? MD_CANCELLED : expected && generation != expected ? MD_STALE : MD_OK;
    [condition unlock];
    return rc;
}
@end

static NSString *decode(const char *p) {
    if (!p) return nil;
    size_t n = strnlen(p, 65537);
    if (!n || n > 65536) return nil;
    return [[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding];
}

static int axError(AXError rc) {
    if (rc == kAXErrorSuccess) return MD_OK;
    if (rc == kAXErrorInvalidUIElement) return MD_STALE;
    if (rc == kAXErrorAPIDisabled) return MD_REFUSED;
    return MD_UNKNOWN;
}

id attribute(id node, NSString *key, int *error) {
    if (*error != MD_OK) return nil;
    CFTypeRef raw = NULL;
    AXError rc = AXUIElementCopyAttributeValue(AX(node), (__bridge CFStringRef)key, &raw);
    if (rc != kAXErrorNoValue && rc != kAXErrorAttributeUnsupported) *error = axError(rc);
    return CFBridgingRelease(raw);
}

static BOOL owned(MDTarget *t, id node) {
    pid_t owner;
    return node && CFGetTypeID((__bridge CFTypeRef)node) == AXUIElementGetTypeID() &&
           AXUIElementGetPid(AX(node), &owner) == kAXErrorSuccess && owner == t->pid;
}

// Launch Services may drop a live, prohibited-activation process from its
// application list. Compare the kernel birth timestamp instead.
uint64_t processStart(pid_t pid) {
    struct proc_bsdinfo info;
    if (proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, &info, sizeof(info)) != sizeof(info) ||
        info.pbi_pid != pid) return 0;
    return info.pbi_start_tvsec * 1000000 + info.pbi_start_tvusec;
}

static NSArray *attributes(id node, NSArray *keys, int *rc) {
    CFArrayRef raw = NULL;
    *rc = axError(AXUIElementCopyMultipleAttributeValues(AX(node), (__bridge CFArrayRef)keys, 0, &raw));
    NSArray *batch = CFBridgingRelease(raw);
    if (*rc == MD_OK && batch.count != keys.count) *rc = MD_UNKNOWN;
    return *rc == MD_OK ? batch : nil;
}

static id field(NSArray *batch, NSUInteger index, int *rc) {
    if (*rc != MD_OK) return nil;
    id v = batch[index];
    if (v == NSNull.null) return nil;
    if (CFGetTypeID((__bridge CFTypeRef)v) == AXValueGetTypeID() &&
        AXValueGetType((__bridge AXValueRef)v) == kAXValueAXErrorType) {
        AXError e;
        if (!AXValueGetValue((__bridge AXValueRef)v, kAXValueAXErrorType, &e)) *rc = MD_UNKNOWN;
        else if (e != kAXErrorNoValue && e != kAXErrorAttributeUnsupported) *rc = axError(e);
        return nil;
    }
    return v;
}

// During a scan, fetch the bound root with its validation data. Never
// inspect children of a competing window or reuse any data across scans.
static int validateWindow(MDTarget *t, NSArray *scanKeys, NSArray **root) {
    int rc = [t check:0];
    if (rc != MD_OK) return rc;
    if (processStart(t->pid) != t->started) return MD_STALE;
    NSArray *windows = attribute(t->app, @"AXWindows", &rc);
    if (rc != MD_OK) return rc;
    if (![windows isKindOfClass:NSArray.class] || windows.count > 128) return MD_REFUSED;
    id found = nil;
    NSArray *keys = @[@"AXModal", @"AXSubrole", @"AXTitle", @"AXMinimized"];
    NSArray *boundKeys = [scanKeys arrayByAddingObjectsFromArray:@[@"AXModal", @"AXMinimized"]];
    for (id w in windows) {
        if (!owned(t, w)) return MD_REFUSED;
        BOOL bound = root && [w isEqual:t->window];
        NSArray *batch = attributes(w, bound ? boundKeys : keys, &rc);
        if (rc != MD_OK) return rc;
        id modal = field(batch, bound ? scanKeys.count : 0, &rc);
        id subrole = field(batch, 1, &rc);
        id name = field(batch, bound ? 4 : 2, &rc);
        if (rc != MD_OK) return rc;
        if (![modal isEqual:@NO] || ([subrole isEqual:@"AXDialog"] && ![t->title isEqual:name]) ||
            [subrole isEqual:@"AXSystemDialog"] || [subrole isEqual:@"AXSheet"]) return MD_REFUSED;
        if ([t->title isEqual:name]) {
            if (found) return MD_REFUSED;
            id minimized = field(batch, bound ? scanKeys.count + 1 : 3, &rc);
            if (rc != MD_OK) return rc;
            if (minimized && ![minimized isEqual:@NO]) return MD_REFUSED;
            found = w;
            if (bound) *root = batch;
        }
    }
    if (!found || (t->window && ![found isEqual:t->window])) return MD_STALE;
    if (!t->window) t->window = found;
    return MD_OK;
}

int validate(MDTarget *t) {
    return validateWindow(t, nil, NULL);
}

static NSString *canonical(NSString *role) {
    static NSDictionary *map;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        map = @{@"AXButton":@"button", @"AXTextField":@"textbox", @"AXTextArea":@"textbox",
                @"AXStaticText":@"label", @"AXCheckBox":@"checkbox", @"AXRadioButton":@"radio",
                @"AXLink":@"link", @"AXWindow":@"window", @"AXGroup":@"group"};
    });
    return map[role] ?: role;
}

static NSString *readValue(id node, int *rc) {
    id value = attribute(node, @"AXValue", rc);
    if ([value isKindOfClass:NSNumber.class]) return [value stringValue];
    return [value isKindOfClass:NSString.class] ? value : nil;
}

static int capability(id node, int op) {
    if (op == MD_SET) {
        Boolean writable = false;
        AXError status = AXUIElementIsAttributeSettable(AX(node), CFSTR("AXValue"), &writable);
        if (status == kAXErrorAttributeUnsupported) return MD_UNSUPPORTED;
        if (status != kAXErrorSuccess) return axError(status);
        return writable ? MD_OK : MD_UNSUPPORTED;
    }
    CFArrayRef raw = NULL;
    int rc = axError(AXUIElementCopyActionNames(AX(node), &raw));
    NSArray *actions = CFBridgingRelease(raw);
    if (rc != MD_OK) return rc;
    return [actions containsObject:@"AXPress"] ? MD_OK : MD_UNSUPPORTED;
}

// Report only operations supported by this ABI. Never forward application-defined names.
static int describeControl(NSMutableDictionary *row, id node, id enabled, BOOL discover) {
    if (!enabled || CFGetTypeID((__bridge CFTypeRef)enabled) != CFBooleanGetTypeID()) return MD_OK;
    row[@"enabled"] = enabled;
    // Missing actions means unqueried. An empty list means no operation.
    if (![row[@"name"] length] || (!discover && [enabled boolValue])) return MD_OK;
    NSMutableArray *actions = [NSMutableArray arrayWithCapacity:2];
    if ([enabled boolValue]) {
        int press = capability(node, MD_PRESS);
        if (press == MD_OK) [actions addObject:@"press"];
        else if (press != MD_UNSUPPORTED) return press;
        if ([row[@"role"] isEqual:@"textbox"]) {
            int set = capability(node, MD_SET);
            if (set == MD_OK) [actions addObject:@"set"];
            else if (set != MD_UNSUPPORTED) return set;
        }
    }
    row[@"actions"] = actions;
    return MD_OK;
}

static int walk(MDTarget *t, NSString *role, NSString *name, id *match, NSMutableArray *rows,
                MDObservation *plan) {
    // Keep AXValue out of the batch until the protection check below.
    NSArray *keys = @[@"AXRole",@"AXSubrole",@"AXChildren",@"AXDescription",@"AXTitle"];
    if (rows) keys = [keys arrayByAddingObject:@"AXEnabled"];
    NSArray *root = nil;
    int rc = validateWindow(t, keys, &root);
    if (rc != MD_OK) return rc;
    NSMutableArray *queue = [NSMutableArray arrayWithObject:t->window];
    const char *mode = rows ? getenv("MD_AX_TREE_ACTIONS") : NULL;
    BOOL discover = !mode || strcmp(mode, "0") != 0;
    NSUInteger budget = 1024 * 1024;
    for (NSUInteger i = 0; i < queue.count; ++i) {
        if ([t check:0] != MD_OK) return MD_CANCELLED;
        id node = queue[i];
        if (!owned(t,node)) return MD_REFUSED;
        NSArray *batch = i ? attributes(node, keys, &rc) : root;
        if (rc != MD_OK) return rc;
        NSString *kind = field(batch, 0, &rc);
        NSString *sub = field(batch, 1, &rc);
        NSArray *children = field(batch, 2, &rc);
        if (rc != MD_OK) return rc;
        if (![kind isKindOfClass:NSString.class] || [kind isEqual:@"AXSheet"] ||
            [kind isEqual:@"AXDialog"] || (i && [kind isEqual:@"AXWindow"])) return MD_REFUSED;
        if (sub && ![sub isKindOfClass:NSString.class]) return MD_REFUSED;
        BOOL secure = [sub isEqual:@"AXSecureTextField"] || [kind isEqual:@"AXSecureTextField"];
        if (secure) children = nil;
        if (children && (![children isKindOfClass:NSArray.class] || children.count > 4096 - queue.count))
            return MD_REFUSED;
        if (plan) {
            // Only reuse an edge vector after confirming its complete ordered
            // membership. Even leaves must answer AXChildren on every read.
            if ([plan->seen containsObject:node]) return MD_REFUSED;
            [plan->seen addObject:node];
            children = children ?: @[];
            NSMapTable *edges = plan->next->edges;
            NSArray *previous = [edges objectForKey:node];
            if ([plan->invalid containsIndex:i] || [plan->dirty containsObject:node]) {
                [edges setObject:children forKey:node];
                [plan->invalid addIndexesInRange:NSMakeRange(queue.count, children.count)];
            } else if ([previous isEqual:children]) {
                children = previous;
                plan->reused++;
            } else {
                [edges setObject:children forKey:node];
            }
            plan->visited++;
        }
        if (children) [queue addObjectsFromArray:children];
        NSString *actual = canonical(kind);
        if (!rows && ![actual isEqual:role]) continue;
        NSString *label = secure ? @"" : field(batch, 3, &rc);
        if (label && ![label isKindOfClass:NSString.class]) return MD_REFUSED;
        if (!secure && !label.length) label = field(batch, 4, &rc);
        if (label && ![label isKindOfClass:NSString.class]) return MD_REFUSED;
        NSString *value = nil;
        if (!secure && (rows || (!label.length && [actual isEqual:@"label"])))
            value = readValue(node, &rc);
        if (rc != MD_OK) return rc;
        if (!label.length && [actual isEqual:@"label"]) label = value;
        label = label ?: @"";
        if (rows) {
            NSUInteger size = actual.length + label.length + value.length;
            if (size > budget) return MD_REFUSED;
            budget -= size;
            NSMutableDictionary *row = [NSMutableDictionary dictionaryWithCapacity:5];
            row[@"role"] = actual;
            row[@"name"] = label;
            if (value) row[@"value"] = value;
            if (!secure) {
                id enabled = field(batch, 5, &rc);
                if (rc != MD_OK) return rc;
                rc = describeControl(row, node, enabled, discover);
                if (rc != MD_OK) return rc;
            }
            [rows addObject:row];
        } else if (plan && plan->wants[label]) {
            if (secure || plan->next->targets[label]) return MD_REFUSED;
            plan->next->targets[label] = node;
        } else if (match && [name isEqual:label]) {
            if (*match || secure) return MD_REFUSED;
            *match = node;
        }
    }
    return match && !*match ? MD_UNMET : MD_OK;
}

int scan(MDTarget *t, NSString *role, NSString *name, id *match, NSMutableArray *rows) {
    return walk(t, role, name, match, rows, NULL);
}

static BOOL replaced(MDProbeIndex *index, NSString *role, NSString *name, id node) {
    id pinned = index && [index->role isEqual:role] ? index->targets[name] : nil;
    return pinned && ![pinned isEqual:node];
}

static int checkValue(MDTarget *t, id node, NSString *role, NSString *name, NSString *want) {
    if (!owned(t, node)) return MD_REFUSED;
    int rc = MD_OK;
    NSArray *batch = attributes(node, @[@"AXRole",@"AXSubrole",@"AXWindow",
                                        @"AXDescription",@"AXTitle"], &rc);
    id kind = field(batch, 0, &rc);
    id sub = field(batch, 1, &rc);
    id window = field(batch, 2, &rc);
    id label = field(batch, 3, &rc);
    if (!label || [label isEqual:@""]) label = field(batch, 4, &rc);
    if (rc != MD_OK) return rc;
    if (![kind isKindOfClass:NSString.class] || (sub && ![sub isKindOfClass:NSString.class]) ||
        [sub isEqual:@"AXSecureTextField"] || [kind isEqual:@"AXSecureTextField"]) return MD_REFUSED;
    BOOL unnamed = (!label || [label isEqual:@""]) && [role isEqual:@"label"];
    if (![window isEqual:t->window] || ![canonical(kind) isEqual:role] ||
        (!unnamed && ![name isEqual:label]))
        return MD_STALE;
    if ([t check:0] != MD_OK) return MD_CANCELLED;
    NSString *value = readValue(node, &rc);
    if (rc != MD_OK) return rc;
    if ([t check:0] != MD_OK) return MD_CANCELLED;
    if (unnamed && ![name isEqual:value]) return MD_STALE;
    return [want isEqual:value] ? MD_OK : MD_UNMET;
}

// One bounded plan per observation. No value or uniqueness decision survives
// it. An invalidated subtree is rebuilt, even if the provider reused its IDs.
static int observeValues(MDTarget *t, NSString *role, NSDictionary<NSString *, NSString *> *wants,
                         MDObservation *plan) {
    if (!t->incremental || !wants.count || wants.count > 64 ||
        (![role isEqual:@"textbox"] && ![role isEqual:@"label"])) return MD_REFUSED;
    for (NSString *key in wants)
        if (!key.length || key.length > 65536 || wants[key].length > 65536) return MD_REFUSED;
    MDProbeIndex *next = [MDProbeIndex new];
    next->role = role;
    next->targets = [NSMutableDictionary dictionary];
    if (t->probe) next->edges = t->probe->edges;
    if (!next->edges) next->edges = [NSMapTable strongToStrongObjectsMapTable];
    plan->next = next;
    plan->seen = [NSMutableSet set];
    plan->wants = wants;
    plan->invalid = [NSMutableIndexSet indexSet];
    [t->condition lock];
    plan->generation = t->generation;
    plan->dirty = t->dirty;
    t->dirty = [NSMutableSet set];
    [t->condition unlock];
    for (id item in plan->dirty) {
        if (![next->edges objectForKey:item]) {
            [plan->invalid addIndex:0];
            break;
        }
    }
    int rc = walk(t, role, nil, NULL, nil, plan);
    if (rc == MD_OK && next->edges.count != plan->seen.count) {
        for (id node in next->edges.keyEnumerator.allObjects)
            if (![plan->seen containsObject:node]) [next->edges removeObjectForKey:node];
    }
    if (rc == MD_OK && next->targets.count != wants.count) rc = MD_UNMET;
    BOOL mismatch = NO;
    if (rc == MD_OK) {
        for (NSString *key in wants) {
            id node = next->targets[key];
            if (replaced(t->probe, role, key, node)) { rc = MD_STALE; break; }
            rc = [t check:plan->generation];
            if (rc != MD_OK) break;
            rc = checkValue(t, node, role, key, wants[key]);
            if (rc == MD_UNMET) { mismatch = YES; rc = MD_OK; }
            if (rc != MD_OK) break;
        }
    }
    [t->condition lock];
    if (t->cancelled) rc = MD_CANCELLED;
    else if ((rc == MD_OK || rc == MD_UNMET) && t->generation != plan->generation) rc = MD_STALE;
    if (rc == MD_OK) t->probe = next;
    else if (t->probe) t->probe->edges = nil; // Keep pins on failed reads.
    [t->condition unlock];
    return rc == MD_OK && mismatch ? MD_UNMET : rc;
}

int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    @autoreleasepool {
        if (!out) return MD_REFUSED;
        *out = NULL;
        if (pid <= 0 || pid == getpid() || flags & ~MD_ALLOW_FOREGROUND || !decode(title) ||
            !AXIsProcessTrusted()) return MD_REFUSED;
        MDTarget *t = [MDTarget new];
        t->title = decode(title);
        t->pid = pid;
        t->flags = flags;
        const char *mode = getenv("MD_AX_INCREMENTAL");
        t->incremental = mode && strcmp(mode, "1") == 0;
        if (t->incremental) t->dirty = [NSMutableSet set];
        t->generation = 1;
        t->condition = [NSCondition new];
        t->started = processStart(pid);
        if (!t->started) return MD_STALE;
        t->app = CFBridgingRelease(AXUIElementCreateApplication(pid));
        AXUIElementSetMessagingTimeout(AX(t->app), 1.0);
        int rc = validate(t);
        if (rc != MD_OK) return rc;
        AXObserverRef observer = NULL;
        rc = axError(AXObserverCreate(pid, changed, &observer));
        if (rc != MD_OK) return rc;
        t->observer = CFBridgingRelease(observer);
        int registered = 0;
        for (NSString *event in @[@"AXWindowCreated",@"AXFocusedWindowChanged",@"AXFocusedUIElementChanged",
                @"AXUIElementDestroyed",@"AXMoved",@"AXResized",@"AXTitleChanged",@"AXValueChanged",
                @"AXLayoutChanged",@"AXSelectedChildrenChanged",@"AXSelectedTextChanged",@"AXSheetCreated",
                @"AXApplicationActivated",@"AXApplicationDeactivated",@"AXWindowMiniaturized",
                @"AXWindowDeminiaturized",@"AXCreated"]) {
            if (AXObserverAddNotification(observer, AX(t->app), (__bridge CFStringRef)event,
                                          (__bridge void *)t) == kAXErrorSuccess) registered++;
        }
        if (!registered) return MD_UNSUPPORTED;
        rc = validate(t);
        if (rc != MD_OK) return rc;
        t->exitSource = dispatch_source_create(DISPATCH_SOURCE_TYPE_PROC, pid, DISPATCH_PROC_EXIT,
                                               dispatch_get_global_queue(QOS_CLASS_DEFAULT,0));
        if (!t->exitSource) return MD_UNSUPPORTED;
        __weak MDTarget *weak = t;
        dispatch_source_set_event_handler(t->exitSource, ^{ [weak change]; });
        dispatch_activate(t->exitSource);
        t->thread = [[NSThread alloc] initWithTarget:t selector:@selector(listen) object:nil];
        [t->condition lock];
        [t->thread start];
        while (!t->ready) [t->condition wait];
        [t->condition unlock];
        *out = (__bridge_retained md_session *)t;
        return MD_OK;
    }
}

void md_cancel(md_session *s) {
    if (!s) return;
    MDTarget *t = targetOf(s);
    [t->condition lock];
    t->cancelled = YES;
    [t->condition broadcast];
    [t->condition unlock];
}

void md_close(md_session *s) {
    if (!s) return;
    @autoreleasepool {
        MDTarget *t = (__bridge_transfer MDTarget *)s;
        md_cancel(s);
        dispatch_source_cancel(t->exitSource);
        stopPixels(t);
        [t performSelector:@selector(finishListening) onThread:t->thread withObject:nil waitUntilDone:NO];
        [t->condition lock];
        while (!t->stopped) [t->condition wait];
        [t->condition unlock];
        t->thread = nil;
    }
}

int32_t md_wait(md_session *s, uint64_t after, uint32_t ms, uint64_t *generation) {
    @autoreleasepool {
        if (!s || !generation) return MD_REFUSED;
        MDTarget *t = targetOf(s);
        NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:ms / 1000.0];
        [t->condition lock];
        while (!t->cancelled && t->generation <= after && ms)
            if (![t->condition waitUntilDate:deadline]) break;
        *generation = t->generation;
        int rc = t->cancelled ? MD_CANCELLED : t->generation > after ? MD_OK : MD_TIMEOUT;
        [t->condition unlock];
        return rc;
    }
}

int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    @autoreleasepool {
        NSString *r = decode(role), *n = decode(name);
        if (!s || !r || !n) return MD_REFUSED;
        MDTarget *t = targetOf(s);
        if (t->incremental && expected && ([r isEqual:@"textbox"] || [r isEqual:@"label"])) {
            NSString *want = *expected ? decode(expected) : @"";
            MDObservation plan = {};
            return want ? observeValues(t, r, @{n:want}, &plan) : MD_REFUSED;
        }
        id match = nil;
        int rc = scan(t, r, n, &match, nil);
        if (rc != MD_OK) return rc;
        if (replaced(t->probe, r, n, match)) return MD_STALE;
        if (!expected) return MD_OK;
        NSString *want = *expected ? decode(expected) : @"";
        if (!want) return MD_REFUSED;
        NSString *v = readValue(match, &rc);
        return rc != MD_OK ? rc : [want isEqual:v] ? MD_OK : MD_UNMET;
    }
}

int32_t md_tree(md_session *s, char *out, uint32_t capacity, uint32_t *used) {
    @autoreleasepool {
        if (!s || !used) return MD_REFUSED;
        *used = 0;
        NSMutableArray *rows = [NSMutableArray array];
        int rc = scan(targetOf(s), nil, nil, NULL, rows);
        if (rc != MD_OK) return rc;
        NSData *data = [NSJSONSerialization dataWithJSONObject:rows options:0 error:nil];
        if (!data || data.length > UINT32_MAX) return MD_UNKNOWN;
        *used = (uint32_t)data.length;
        if (!out || capacity < *used) return MD_UNMET;
        memcpy(out, data.bytes, *used);
        return MD_OK;
    }
}

int32_t md_send(md_session *s, uint64_t generation, int32_t op, const char *role,
                const char *name, const char *value, int32_t x, int32_t y, int32_t x2, int32_t y2) {
    @autoreleasepool {
        if (!s || !generation) return MD_REFUSED;
        MDTarget *t = targetOf(s);
        int rc = [t check:generation];
        if (rc != MD_OK) return rc;
        NSString *v = value && !*value ? @"" : decode(value);
        if (op < MD_PRESS || op > MD_MOVE) return MD_UNSUPPORTED;
        if (op >= MD_CLICK) {
            if (!(t->flags & MD_ALLOW_FOREGROUND)) return MD_REFUSED;
            return postInput(t, generation, op, v, x, y, x2, y2);
        }
        NSString *r = decode(role), *n = decode(name);
        if (!r || !n || (op == MD_SET && !v)) return MD_REFUSED;
        if (op == MD_SET && ![r isEqual:@"textbox"]) return MD_UNSUPPORTED;
        id match = nil;
        rc = scan(t, r, n, &match, nil);
        if (rc != MD_OK) return rc == MD_UNMET ? MD_STALE : rc;
        if (replaced(t->probe, r, n, match))
            return MD_STALE;
        if (![attribute(match, @"AXEnabled", &rc) isEqual:@YES] ||
            ![attribute(match, @"AXWindow", &rc) isEqual:t->window]) return MD_REFUSED;
        rc = capability(match, op);
        if (rc != MD_OK) return rc;
        rc = validate(t);
        if (rc != MD_OK) return rc;
        id sub = attribute(match, @"AXSubrole", &rc);
        if (rc != MD_OK) return rc;
        if ([sub isEqual:@"AXSecureTextField"]) return MD_REFUSED;
        rc = [t check:generation];
        if (rc != MD_OK) return rc;
        AXError result = op == MD_PRESS ? AXUIElementPerformAction(AX(match), CFSTR("AXPress"))
            : AXUIElementSetAttributeValue(AX(match), CFSTR("AXValue"), (__bridge CFStringRef)v);
        [t change];
        return result == kAXErrorSuccess ? MD_OK : MD_UNKNOWN;
    }
}
