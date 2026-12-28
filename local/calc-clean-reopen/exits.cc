// Offline companion to calc-save-reopen/recheck.py for the two continuous logs.
#include <iostream>
#include <regex>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
using std::string;

int main(int argc,char** argv) try {
    if (argc!=3 || string(argv[1])==argv[2]) throw std::runtime_error("expected distinct hashes");
    const std::regex bound("BOUND pid xid inode uid ([0-9]+) [0-9]+ ([0-9]+) [^ ]+ guard ([0-9]+) [0-9]+ ([0-9]+) [^ ]+");
    const std::regex life(R"re(LIFE \[\{"file": "(order|sibling)\.ods", "launcher": ([0-9]+), "pid": ([0-9]+), "inode": "([0-9]+)", "soleClean": true, "closed": true, "emptyListening": true, "documentUnlocked": true, "accepted": true, "exit": 0, "gone": true, "elapsedMs": ([0-9]+\.[0-9]+)\}\])re");
    std::vector<string> events;
    std::set<string> pids,inodes;
    string target,listener,guard,socket;
    for (string s; std::getline(std::cin,s);) {
        std::smatch m;
        if (s.starts_with("BOUND")) {
            if (!std::regex_match(s,m,bound) || (!guard.empty() && (guard!=m[3] || socket!=m[4])))
                throw std::runtime_error("binding");
            target=m[1]; listener=m[2]; guard=m[3]; socket=m[4];
            events.push_back("bound");
        } else if (s.starts_with("LIFE")) {
            if (!std::regex_match(s,m,life)) throw std::runtime_error("shutdown");
            bool sibling=m[1]=="sibling";
            if (m[3]!=(sibling?guard:target) || m[4]!=(sibling?socket:listener)
                || !pids.insert(m[2]).second || !pids.insert(m[3]).second
                || !inodes.insert(m[4]).second || std::stod(m[5])>=15000)
                throw std::runtime_error("ownership or budget");
            events.push_back(m[1]);
        } else if (s.starts_with("EXIT") || s.starts_with("SIBLING") || s.starts_with("STORE") || s=="PASS") {
            if (s=="EXIT "+target+" "+argv[1]) events.push_back("exit");
            else if (s=="SIBLING "+guard+" "+argv[2]) events.push_back("stable");
            else if (s=="STORE begin "+target) events.push_back("store");
            else events.push_back(s);
        }
    }
    if (events!=std::vector<string>{"bound","store","STORE returned","order","exit","stable",
                                    "bound","order","exit","stable","sibling","PASS"})
        throw std::runtime_error("sequence");
    std::cout<<"checked three owned exits and both file hashes\n";
} catch(const std::exception& e) {
    std::cerr<<e.what()<<"\n";
    return 1;
}
