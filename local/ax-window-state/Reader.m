// Fixture-only executable. Exercise the internal planner without adding any
// symbols or commands to the shared driver or engine.
#import "../../platform/macos/Driver.m"

int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc != 4 || setenv("MD_AX_INCREMENTAL", "1", 1)) return 2;
        md_session *session = NULL;
        if (md_open(atoi(argv[1]), argv[2], 0, &session) != MD_OK) return 3;
        NSString *role = @(argv[3]);
        puts("ready");
        fflush(stdout);
        char line[4096];
        while (fgets(line, sizeof(line), stdin)) {
            @autoreleasepool {
                if (!strcmp(line, "close\n")) break;
                NSData *data = [NSData dataWithBytes:line length:strlen(line)];
                NSDictionary *expected = [NSJSONSerialization JSONObjectWithData:data options:0 error:nil];
                if (![expected isKindOfClass:NSDictionary.class]) return 4;
                for (id k in expected) if (![expected[k] isKindOfClass:NSString.class]) return 5;
                MDObservation plan = {};
                int rc = observeValues(targetOf(session), role, expected, &plan);
                printf("%d %lu %lu %lu\n", rc, (unsigned long)plan.visited,
                       (unsigned long)plan.reused, (unsigned long)plan.dirty.count);
                fflush(stdout);
            }
        }
        md_close(session);
    }
    return 0;
}
