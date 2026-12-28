#pragma once
#include "background.hpp"
#include <filesystem>
#include <fstream>
#include <sstream>
#include <unistd.h>

namespace mako::calc::background::detail_linux {
// Linux OSL exposes the UID and pipe name in the listening socket path.
inline std::string listener(const Instance& i) {
    namespace fs=std::filesystem;
    const auto proc="/proc/"+std::to_string(i.pid);
    if(fs::read_symlink(proc+"/exe").filename()!="soffice.bin") return {};
    std::ifstream env(proc+"/environ");
    if(!env) return {};
    for(std::string item;std::getline(env,item,'\0');)
        if(item.starts_with("DISPLAY=") || item.starts_with("WAYLAND_DISPLAY=") ||
           item.starts_with("DBUS_SESSION_BUS_ADDRESS=")) return {};
    if(!env.eof()) return {};
    std::ifstream args(proc+"/cmdline");
    bool headless=false,accept=false;
    for(std::string arg;std::getline(args,arg,'\0');) {
        if(arg=="--headless") headless=true;
        if(arg=="--accept=pipe,name="+i.pipe+";urp;StarOffice.ComponentContext") accept=true;
    }
    if(!headless || !accept) return {};
    const auto path="/tmp/OSL_PIPE_"+std::to_string(geteuid())+"_"+i.pipe;
    std::ifstream sockets("/proc/net/unix");
    std::string inode;
    for(std::string line;std::getline(sockets,line);) {
        std::istringstream row(line);
        std::string n,ref,protocol,flags,type,state,id,name;
        if(row>>n>>ref>>protocol>>flags>>type>>state>>id>>name &&
           flags=="00010000" && name==path) {
            if(!inode.empty()) return {};
            inode=id;
        }
    }
    if(inode.empty()) return {};
    for(auto& fd:fs::directory_iterator(proc+"/fd")) {
        std::error_code ec;
        if(fs::read_symlink(fd,ec)=="socket:["+inode+"]") return inode;
    }
    return {};
}
}
