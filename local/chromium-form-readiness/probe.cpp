// In-process guest observer. The original process poll and xprop reads decide readiness.
#include <algorithm>
#include <filesystem>
#include <map>
#include <cctype>
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <string>
#include <sys/statvfs.h>

namespace {
using namespace std;
using namespace chrono;
string field(const string& path, const string& key = "") {
    ifstream in(path);
    for (string line; getline(in,line); )
        if (line.starts_with(key)) return line.substr(key.size());
    return "?";
}
long long available(const char* path) {
    struct statvfs fs{};
    return statvfs(path,&fs) ? -1 : static_cast<long long>(fs.f_bavail * fs.f_frsize / 1024);
}
}

extern "C" void sample(const char* phase, int pid, const char* detail) noexcept {
    try {
        static ofstream log(string(getenv("HOME")) + "/probe");
        static string last;
        static steady_clock::time_point prior;
        const auto now = steady_clock::now();
        string value(detail);
        replace(value.begin(),value.end(),'\n',' ');
        replace(value.begin(),value.end(),'\r',' ');
        const auto ms = duration_cast<milliseconds>(now.time_since_epoch()).count();
        static long long next = 0;
        static map<string,string> priorRoles;
        if (ms >= next || string(phase) != "window") {
            next = ms + 2000;
            map<string,string> roles;
            for (const auto& entry : filesystem::directory_iterator("/proc")) {
                const auto id = entry.path().filename().string();
                if (!isdigit(static_cast<unsigned char>(id.front()))) continue;
                const auto path = entry.path().string()+"/";
                if (field(path+"comm") != "chromium") continue;
                auto args = field(path+"cmdline");
                auto pos = args.find("--utility-sub-type=");
                if (pos == string::npos) pos = args.find("--type=");
                auto role = pos == string::npos ? "main?" : args.substr(pos,args.find(char(0),pos)-pos);
                roles[id] = role;
                if (!priorRoles.contains(id) || priorRoles.at(id)!=role)
                    log << "ROLE " << ms << " seen " << id << ' ' << role
                        << " parent=" << field(path+"status","PPid:") << endl;
            }
            for (const auto& [id,role] : priorRoles)
                if (!roles.contains(id)) log << "ROLE " << ms << " absent " << id << ' ' << role << endl;
            priorRoles.swap(roles);
        }
        if (string(phase)=="window" && last==value && now-prior<10s) return;
        last=value;
        prior=now;
        const string proc="/proc/"+to_string(pid)+"/";
        log << "PROBE " << duration_cast<milliseconds>(now.time_since_epoch()).count()
            << ' ' << phase << ' ' << pid << ' ' << quoted(value)
            << " epoch_us=" << duration_cast<microseconds>(system_clock::now().time_since_epoch()).count()
            << " display=" << getenv("DISPLAY")
            << " mem=" << field("/proc/meminfo","MemAvailable:")
            << " tmpKiB=" << available("/tmp") << " shmKiB=" << available("/dev/shm")
            << " oom=" << field("/proc/vmstat","oom_kill ")
            << " load=" << quoted(field("/proc/loadavg"))
            << " cpu=" << quoted(field("/proc/pressure/cpu"))
            << " state=" << quoted(field(proc+"status","State:"))
            << " rss=" << quoted(field(proc+"status","VmRSS:"))
            << " sched=" << quoted(field(proc+"schedstat")) << endl;
    } catch (...) {
        // Missing markers invalidate diagnostics offline. Never change the trial outcome.
    }
}
