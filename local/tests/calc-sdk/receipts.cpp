#include "once.hpp"
#include <iostream>

using namespace mako::calc;
int main() {
    int calls=0;
    auto yes=[] { return true; };
    auto no=[] { return false; };
    auto lost=[]() -> bool { throw 1; };
    auto send=[&]{ ++calls; };
    for(int mode=0;mode<4;++mode) {
        detail::Once once;
        if (once.run(no,send,yes)!=Receipt::refused ||
            once.run(lost,send,yes)!=Receipt::refused) return 1;
        auto result=once.run(yes,[&]{ send(); if(mode==0) throw 1; },
                             [&]{ return mode==1?lost():mode==3; });
        if (result!=(mode==3?Receipt::stored:Receipt::unknown) ||
            once.run(yes,send,yes)!=Receipt::refused || calls!=mode+1) return 1;
    }
    std::cout<<"PASS dispatch exception, verify exception, mismatch, success, no replay\n";
}
