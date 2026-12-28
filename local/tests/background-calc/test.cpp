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
#include "generated.hpp"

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
    check(argc==6 && fs::exists("/.dockerenv") && fs::current_path()==getenv("HOME") &&
          !fs::exists("target.fods") && !fs::exists("sibling.fods"),"new guest home");
    auto path=fs::current_path().string()+"/target.fods";
    Instance first{Ownership::exclusiveGenerated,std::stoi(argv[1]),argv[2],path};
    Instance second{Ownership::exclusiveGenerated,std::stoi(argv[3]),argv[4],path};
    auto plan=generated(std::stoi(argv[5]));
    auto other=generated((std::stoi(argv[5])+1)%3);
    const auto edit=plan.edit;
    Values initial{},final{};
    int cached=0;
    for(const auto& c:plan.cells) {
        initial.numbers.push_back(c.before);
        final.numbers.push_back(c.after);
        if(!c.formula.empty()) cached=c.after;
    }
    std::ofstream(path)<<plan.original;
    std::ofstream("sibling.fods")<<other.original;
    auto sibling=contents("sibling.fods");
    auto stamp=fs::last_write_time("sibling.fods");
    auto start=steady_clock::now();
    auto elapsed=[&] { return duration_cast<microseconds>(steady_clock::now()-start).count(); };
    bool loseVerification=getenv("DROP_POSTCONDITION")!=nullptr;
    bool dropped=false;
    int storeChecks=0;
    bool revoked=false;
    int denials=0;
    bool permitted=false;
    auto guard=[&](const Instance& i,Stage s) {
        if(revoked) { ++denials; return false; }
        auto& expected=i.pid==first.pid?first:second;
        if(i.pid!=expected.pid || i.pipe!=expected.pipe || i.path!=path || contents("sibling.fods")!=sibling ||
           fs::last_write_time("sibling.fods")!=stamp ||
           fs::exists(".~lock.target.fods#")!=(s!=Stage::emptyDesktop)) return false;
        if(loseVerification && s==Stage::afterStore) {
            dropped=true;
            throw std::runtime_error("injected missing postcondition");
        }
        if(s==Stage::beforeStore) ++storeChecks;
        return s!=Stage::beforeEdit || permitted;
    };
    auto bad=first;
    bad.ownership=Ownership::unsupported;
    rejects([&]{ Job x(bad,plan,guard); });
    bad=first;
    bad.pid=second.pid;
    rejects([&]{ Job x(bad,plan,[](auto&,auto){return true;}); });
    rejects([&]{ Job x(first,plan,{}); });
    rejects([&]{ Job x(first,other,guard); });
    std::ofstream(path,std::ios::app)<<"<!-- shared -->";
    rejects([&]{ Job x(first,plan,guard); });
    std::ofstream(path)<<plan.original;
    std::ofstream(".~lock.target.fods#")<<"occupied";
    rejects([&]{ Job x(first,plan,[](auto&,auto){return true;}); });
    fs::remove(".~lock.target.fods#");
    auto wrong=plan;
    wrong.edit.column=plan.region.columns;
    rejects([&]{ Job x(first,wrong,guard); });
    wrong=plan;
    wrong.region={17,1};
    rejects([&]{ Job x(first,wrong,guard); });
    wrong=plan;
    wrong.cells.front().after=1000000;
    rejects([&]{ Job x(first,wrong,guard); });
    if(getenv("BAD_MODEL")) {
        auto mismatch=[&](const Instance& i,const char* reason) {
            bool rejected=false;
            try { Job x(i,wrong,guard); }
            catch(const std::runtime_error& error) { rejected=string(error.what())==reason; }
            check(rejected && contents(path)==plan.original,"unexpected model");
            closeClean(i);
        };
        wrong=plan;
        wrong.edit.sheet="Absent";
        mismatch(first,"sheet");
        wrong=plan;
        for(auto& c:wrong.cells) if(!c.formula.empty()) c.formula+="+0";
        mismatch(second,"formula");
        std::cout<<"PASS incorrect sheet and equivalent but different formula refused before editing\n";
        return 0;
    }
    auto begin=elapsed();
    Job job(first,plan,guard);
    auto loaded=elapsed();
    check(job.read()==initial,"initial");
    auto occupied=first;
    occupied.path=fs::current_path().string()+"/sibling.fods";
    rejects([&]{ Job x(occupied,other,[](auto&,auto){return true;}); });
    check(job.replaceOnce(edit)==Receipt::refused && job.read()==initial,"guard");
    permitted=true;
    revoked=true;
    rejects([&]{ job.read(); });
    check(job.replaceOnce(edit)==Receipt::refused && denials==2,"revoked");
    revoked=false;
    for(auto invalid:{Edit{"Absent",edit.column,edit.row,edit.before,edit.after},
                      Edit{edit.sheet,edit.column^1,edit.row,edit.before,edit.after},
                      Edit{edit.sheet,edit.column,edit.row^1,edit.before,edit.after},
                      Edit{edit.sheet,edit.column,edit.row,edit.before+1,edit.after},
                      Edit{edit.sheet,edit.column,edit.row,edit.before,edit.before},
                      Edit{edit.sheet,edit.column,edit.row,edit.before,edit.after+1}})
        check(job.replaceOnce(invalid)==Receipt::refused,"wrong target or value");
    check(!job.outcome() && job.read()==initial && contents(path)==plan.original,"preflight");
    auto keys=fs::file_size("foreground");
    auto before=elapsed();
    auto result=job.replaceOnce(edit);
    auto saved=elapsed();
    auto typed=fs::file_size("foreground")-keys;
    check(typed>0,"no concurrent typing");
    if(loseVerification) {
        rejects([&]{ job.read(); });
        rejects([&]{ job.reopen(second,guard); });
        check(contents(path)!=plan.original && contents("sibling.fods")==sibling &&
              fs::last_write_time("sibling.fods")==stamp,"unknown files");
        check(dropped && result==Receipt::unknown && job.outcome()==Receipt::unknown &&
              job.replaceOnce(edit)==Receipt::refused && job.outcome()==Receipt::unknown &&
              storeChecks==2,"terminal unknown");
        std::cout<<"PASS injected post-store verification failure retained unknown, no redispatch\n";
        return 0;
    }
    check(result==Receipt::stored && job.read()==final,"store");
    check(job.replaceOnce(edit)==Receipt::refused && job.outcome()==Receipt::stored && storeChecks==2,"replay");
    revoked=true;
    rejects([&]{ job.read(); });
    check(denials==3,"revoked after store");
    revoked=false;
    rejects([&]{ job.reopen(first,guard); });
    auto different=second;
    different.path=occupied.path;
    rejects([&]{ job.reopen(different,guard); });
    auto disk=contents(path);
    auto formula=disk.find("table:formula=");
    check(formula!=string::npos &&
          disk.substr(formula,disk.find('>',formula)-formula).find(
              "office:value=\""+std::to_string(cached)+"\"")!=string::npos,"cache");
    closeClean(first);
    auto reopen=elapsed();
    check(job.reopen(second,guard)==final,"reopen");
    auto end=elapsed();
    rejects([&]{ job.reopen(second,guard); });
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
    std::cout<<"PASS "<<edit.sheet<<" "<<char(65+edit.column)<<edit.row+1<<" "<<edit.before<<" -> "<<edit.after<<" cells="<<plan.cells.size()<<" dependent="<<cached<<" clean same-path fresh reopen, sibling stable, stored once, synthetic lost reply terminal\n"
             <<"load_us="<<loaded-begin<<" replace_store_us="<<saved-before<<" reopen_us="<<end-reopen
             <<" typed_during_replace="<<typed<<" client_maxrss_KiB="<<usage.ru_maxrss<<" client_cpu_us="
             <<(usage.ru_utime.tv_sec+usage.ru_stime.tv_sec)*1000000+usage.ru_utime.tv_usec+usage.ru_stime.tv_usec<<"\n";
} catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
catch(const uno::Exception& e) { std::cerr<<rtl::OUStringToOString(e.Message,RTL_TEXTENCODING_UTF8).getStr()<<'\n'; return 1; }
