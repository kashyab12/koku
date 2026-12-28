// Offline checker for a complete generated session. No operation is authorized.
#include <array>
#include <iostream>
#include <stdexcept>
#include <string>
using std::string;

using Cells = std::array<string,9>;
struct Book {
    string dirty, sheet, start, end;
    Cells order, other;
    bool operator==(const Book&) const = default;
};
struct Read {
    Book book;
    string doc, grid, tab, box, count, focus, buffer;
    Cells shown;
    Book guard;
    bool operator==(const Read&) const = default;
};
struct Request {
    string sheet, address, buffer;
    bool committed;
};
void require(bool ok, const string& reason) {
    if (!ok) throw std::runtime_error(reason);
}

Read next(const string& stage) {
    string line;
    require(bool(std::getline(std::cin,line)), "missing "+stage);
    size_t pos=0;
    auto field=[&]() {
        auto end=line.find('\t',pos);
        string value=line.substr(pos,end-pos);
        require(!value.empty() && value.size()<=128,"bad field");
        pos=end==string::npos ? line.size()+1 : end+1;
        return value;
    };
    auto cells=[&] {
        Cells result;
        for(auto& v:result) v=field();
        return result;
    };
    auto book=[&] {return Book{field(),field(),field(),field(),cells(),cells()};};
    require(field()=="READ" && field()==stage,"order "+stage);
    Read r{book(),field(),field(),field(),field(),field(),field(),field(),cells(),book()};
    require(pos==line.size()+1,"trailing fields");
    return r;
}

// Independent of book.py and the observed bytes. The second row uses 10 + 0xbc.
const Cells original{"4","8=A1*2","Count","198","204=A2+6","Count","N123ab","Keep","Fixed"};
const Book protectedBook{"0","Order","A1","A1",original,original};
enum class Result { unsupported, idle, pending, committed };

Result verify(const Read& a,const Read& b,const Request& q,const string& document) {
    if (a!=b || a.doc!=document || a.guard!=protectedBook ||
        (q.sheet!="Order" && q.sheet!="Other") || a.tab!="Sheet "+q.sheet ||
        a.book.sheet!=q.sheet || a.book.start!=q.address || a.book.end!=q.address ||
        a.box!=q.address || a.count!="0" || a.focus!=q.address || a.buffer!=q.buffer)
        return Result::unsupported;
    Cells order=original;
    if (q.committed) {
        order[0]="7";
        order[1]="14=A1*2";
    }
    if (a.book.order!=order || a.book.other!=original ||
        a.book.dirty!=(q.committed?"1":"0") || a.shown!=(q.sheet=="Order"?order:original))
        return Result::unsupported;
    if (a.buffer!="-")
        return !q.committed && q.sheet=="Order" && q.address=="A1" && a.buffer=="7"
            ? Result::pending : Result::unsupported;
    return q.committed ? Result::committed : Result::idle;
}

int main() try {
    string document;
    auto stage=[&](string name, Request q, Result expected) {
        auto a=next(name), b=next(name);
        if(document.empty()) document=a.doc;
        require(verify(a,b,q,document)==expected,name);
        std::cout<<name<<" "<<a.book.sheet<<" "<<a.box<<" buffer="<<a.buffer
                 <<" Order="<<a.book.order[0]<<","<<a.book.order[1]<<" checked\n";
        return a;
    };
    auto reject=[&](const Read& a,const Read& b,Request q,string name) {
        require(verify(a,b,q,document)==Result::unsupported,"accepted "+name);
        std::cout<<"refused "<<name<<"\n";
    };
    Request idle{"Order","A1","-",false}, edit{"Order","A1","7",false};
    Request commit{"Order","B1","-",true}, first{"Order","C1","-",true};
    Request second{"Order","C2","-",true}, home{"Order","A1","-",true};
    stage("idle",idle,Result::idle);
    auto pending=stage("editing",edit,Result::pending);
    reject(pending,pending,home,"pending-as-commit");
    reject(pending,pending,idle,"pending-as-idle");
    auto done=stage("commit",commit,Result::committed);
    auto before=stage("first",first,Result::committed);
    auto x=next("stale"), y=next("stale");
    auto after=stage("second",second,Result::committed);
    require(x==before && y==after,"interleave endpoints");
    reject(x,y,first,"stale");
    reject(after,after,first,"wrong-address");
    auto range=next("range"), again=next("range");
    require(range==again && range.book.start=="B2" && range.book.end=="C2" &&
            range.box=="B2:C2" && range.count=="2" && range.focus=="C2","range setup");
    reject(range,again,second,"range");
    stage("home",home,Result::committed);
    auto other=stage("other",{"Other","A1","-",true},Result::committed);
    reject(other,other,home,"wrong-sheet");
    auto bad=done;
    bad.book.order[1]=bad.shown[1]="8=A1*2";
    reject(bad,bad,commit,"old-cache");
    bad=done;
    bad.book.order[1]=bad.shown[1]="14=A1+7";
    reject(bad,bad,commit,"formula");
    bad=done;
    bad.guard.other[8]="changed";
    reject(bad,bad,commit,"sibling");
    bad=done;
    bad.book.other[0]="7";
    reject(bad,bad,commit,"inactive-sheet");
    bad=done;
    bad.buffer="7";
    reject(bad,bad,commit,"editor-still-open");
    string extra;
    require(!std::getline(std::cin,extra),"extra record");
    std::cout<<"PASS\n";
} catch(const std::exception& e) {
    std::cerr<<"UNSUPPORTED "<<e.what()<<"\n";
    return 1;
}
