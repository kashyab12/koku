#include "background.hpp"
#include "../../../components/calc/uno.hpp"
#include <com/sun/star/util/XCloseable.hpp>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <unistd.h>
#include <sys/resource.h>
using namespace mako::calc;
using namespace mako::calc::background;
using namespace mako::calc::detail;
using namespace std::chrono;
namespace fs=std::filesystem;

string contents(const string& path) {
    std::ifstream f(path);
    return {std::istreambuf_iterator<char>(f),{}};
}
void closeClean(const Instance& i) {
    auto proc="/proc/"+std::to_string(i.pid);
    std::istringstream status(contents(proc+"/status"));
    std::string line;
    while(std::getline(status,line))
        if(line.starts_with("VmHWM:") || line.starts_with("VmRSS:"))
            std::cout<<"office_pid="<<i.pid<<" "<<line<<"\n";
    std::istringstream stat(contents(proc+"/stat"));
    for(int n=1;n<14;++n) stat>>line;
    long user=0,system=0;
    check(bool(stat>>user>>system),"cpu");
    std::cout<<"office_pid="<<i.pid<<" cpu_ms="<<1000*(user+system)/sysconf(_SC_CLK_TCK)<<"\n";
    auto desk=connect(i.pipe);
    auto model=single(desk->getComponents()->createEnumeration());
    check(!query<util::XModifiable>(model)->isModified(),"dirty close");
    query<util::XCloseable>(model)->close(false);
    check(!desk->getComponents()->createEnumeration()->hasMoreElements() &&
          desk->terminate(),"terminate");
}
void rejects(auto fn) {
    try { fn(); } catch(...) { return; }
    throw std::runtime_error("unexpected acceptance");
}
int main(int argc,char** argv) try {
    check(argc==5 && fs::exists("/.dockerenv") && fs::current_path()==getenv("HOME") &&
          !fs::exists("target.fods") && !fs::exists("sibling.fods"),"new guest home");
    auto path=fs::current_path().string()+"/target.fods";
    Instance first{Ownership::exclusiveGenerated,std::stoi(argv[1]),argv[2],path};
    Instance second{Ownership::exclusiveGenerated,std::stoi(argv[3]),argv[4],path};
    std::ofstream(path)<<generated(7);
    std::ofstream("sibling.fods")<<generated(83);
    auto sibling=contents("sibling.fods");
    auto stamp=fs::last_write_time("sibling.fods");
    auto start=steady_clock::now();
    auto elapsed=[&] { return duration_cast<microseconds>(steady_clock::now()-start).count(); };
    bool loseVerification=getenv("DROP_POSTCONDITION")!=nullptr;
    bool dropped=false;
    int stores=0;
    bool permitted=false;
    auto guard=[&](const Instance& i,Stage s) {
        auto& expected=i.pid==first.pid?first:second;
        if(i.pid!=expected.pid || i.pipe!=expected.pipe || i.path!=path || contents("sibling.fods")!=sibling ||
           fs::last_write_time("sibling.fods")!=stamp ||
           fs::exists(".~lock.target.fods#")!=(s!=Stage::emptyDesktop)) return false;
        if(loseVerification && s==Stage::afterStore) {
            dropped=true;
            throw std::runtime_error("injected missing postcondition");
        }
        if(s==Stage::beforeStore) ++stores;
        return s!=Stage::beforeEdit || permitted;
    };
    auto bad=first;
    bad.ownership=Ownership::unsupported;
    rejects([&]{ Job x(bad,7,guard); });
    bad=first;
    bad.pid=second.pid;
    rejects([&]{ Job x(bad,7,[](auto&,auto){return true;}); });
    rejects([&]{ Job x(first,7,{}); });
    rejects([&]{ Job x(first,8,guard); });
    std::ofstream(path,std::ios::app)<<"<!-- shared -->";
    rejects([&]{ Job x(first,7,guard); });
    std::ofstream(path)<<generated(7);
    std::ofstream(".~lock.target.fods#")<<"occupied";
    rejects([&]{ Job x(first,7,[](auto&,auto){return true;}); });
    fs::remove(".~lock.target.fods#");
    auto begin=elapsed();
    Job job(first,7,guard);
    auto loaded=elapsed();
    check(job.read()==Values{7,14,false},"initial");
    auto occupied=first;
    occupied.path=fs::current_path().string()+"/sibling.fods";
    rejects([&]{ Job x(occupied,83,[](auto&,auto){return true;}); });
    check(job.replaceOnce(19)==Receipt::refused && job.read()==Values{7,14,false},"guard");
    permitted=true;
    check(job.replaceOnce(7)==Receipt::refused && job.replaceOnce(0)==Receipt::refused,"invalid");
    auto keys=fs::file_size("foreground");
    auto before=elapsed();
    auto result=job.replaceOnce(19);
    auto saved=elapsed();
    auto typed=fs::file_size("foreground")-keys;
    check(typed>0,"no concurrent typing");
    if(loseVerification) {
        check(dropped && result==Receipt::unknown && job.outcome()==Receipt::unknown &&
              job.replaceOnce(20)==Receipt::refused && job.outcome()==Receipt::unknown &&
              stores==1,"terminal unknown");
        std::cout<<"PASS injected post-store verification failure retained unknown, no redispatch\n";
        return 0;
    }
    check(result==Receipt::stored && job.read()==Values{19,38,false},"store");
    check(job.replaceOnce(20)==Receipt::refused && job.outcome()==Receipt::stored && stores==1,"replay");
    rejects([&]{ job.reopen(first,guard); });
    auto disk=contents(path);
    check(disk.find("office:value=\"38\"")!=string::npos,"cache");
    closeClean(first);
    auto reopen=elapsed();
    check(job.reopen(second,guard)==Values{19,38,false},"reopen");
    auto end=elapsed();
    closeClean(second);
    check(contents(path)==disk && contents("sibling.fods")==sibling &&
          fs::last_write_time("sibling.fods")==stamp,"files");
    Once once;
    int calls=0;
    auto lost=[&]{return once.run([]{return true;},[&]{++calls;throw 1;},[]{return true;});};
    check(lost()==Receipt::unknown && lost()==Receipt::refused && calls==1,"lost reply");
    Once unverified;
    check(unverified.run([]{return true;},[]{},[]{return false;})==Receipt::unknown &&
          unverified.run([]{return true;},[]{},[]{return true;})==Receipt::refused,"lost verification");
    rusage usage{};
    getrusage(RUSAGE_SELF,&usage);
    std::cout<<"PASS 7/14 -> 19/38 clean same-path fresh reopen, sibling stable, stored once, synthetic lost reply terminal\n"
             <<"load_us="<<loaded-begin<<" replace_store_us="<<saved-before<<" reopen_us="<<end-reopen
             <<" typed_during_replace="<<typed<<" client_maxrss_KiB="<<usage.ru_maxrss<<" client_cpu_us="
             <<(usage.ru_utime.tv_sec+usage.ru_stime.tv_sec)*1000000+usage.ru_utime.tv_usec+usage.ru_stime.tv_usec<<"\n";
} catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
catch(const uno::Exception& e) { std::cerr<<rtl::OUStringToOString(e.Message,RTL_TEXTENCODING_UTF8).getStr()<<'\n'; return 1; }
