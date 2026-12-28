// Unwind the C probe's GLib cleanup attributes even on a refused request.
extern "C" void probe_request(char **);
extern "C" [[noreturn]] void refused() { throw 2; }
extern "C" int attempt(char **args) {
    try { probe_request(args); return 0; }
    catch (int result) { return result; }
}
