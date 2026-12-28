// Types, strict READ parser and independent original grids from calc-model-check.
#include "records.hh"

const Cells changed{"7","14=A1*2","Count","198","204=A2+6","Count","N123ab","Keep","Fixed"};

string disk(const Cells& order) {
    string line="XML";
    for (const Cells* grid : {&order,&original,&original,&original})
        for (const auto& value : *grid) line+="\t"+value;
    return line;
}

void verify(const Read& a,const Read& b,const string& doc,const string& phase) {
    const bool dirty=phase=="commit" || phase=="away";
    const bool saved=phase=="stored" || phase=="reopen";
    require(dirty || saved || phase=="idle" || phase=="pending","unknown phase");
    require(a==b && a.doc==doc,"unstable");
    require(a.guard==protectedBook,"sibling");
    const Cells& order=(dirty || saved)?changed:original;
    const string address=phase=="away"?"C1":
        (dirty || saved) && !(phase=="reopen" && a.box=="A1")?"B1":"A1";
    require(a.buffer==(phase=="pending"?"7":"-"),"editor");
    require(a.tab=="Sheet Order" && a.box==address && a.count=="0" && a.focus==address,
            "selection");
    require(a.book==Book{dirty?"1":"0","Order",address,address,order,original},"model");
    require(a.shown==order,"display");
    string xml;
    require(bool(std::getline(std::cin,xml)) && xml==disk(saved?changed:original),"disk");
    require(!std::getline(std::cin,xml),"extra input");
}

int main(int argc,char** argv) try {
    require(argc==3,"arguments");
    auto first=next("sample"), second=next("sample");
    verify(first,second,argv[2],argv[1]);
    std::cout<<"checked "<<argv[1]<<" "<<first.box<<"\n";
} catch(const std::exception& e) {
    std::cerr<<"refused "<<e.what()<<"\n";
    return 1;
}
