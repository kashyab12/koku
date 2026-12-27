// Compile with the staged worker, replacing only its bridge and main.
#include <cassert>
static int words, sends, probes, waits, elapsed, authority=MD_OK;
static bool standalone=true, revoked;
static int result;
static uint64_t observed;
uint32_t mw_word(){
    ++words;
    if (standalone) return words==1 ? 5 : words==2 ? 5000 : 1;
    return words==1 ? 1 : words==2 ? MD_KEY : 0;
}
uint64_t mw_long(){return 115;}
int32_t mw_string(uint32_t slot){return !standalone && slot<2 ? -1 : 1;}
int32_t mw_complete(){return 1;}
int32_t mw_elapsed(){return elapsed;}
int32_t mw_wait(uint64_t,uint32_t){++waits;return MD_OK;}
uint64_t mw_generation(){return observed;}
int32_t mw_probe(uint32_t slot){
    ++probes;
    if(standalone){observed=118;return result;}
    return slot==3 ? result : MD_UNMET;
}
int32_t mw_validate(){return authority;}
int32_t mw_revoked(){return revoked;}
int32_t mw_open(uint32_t,uint32_t,uint64_t,uint64_t,uint64_t){std::abort();}
void mw_close(){std::abort();}
int32_t mw_read(uint32_t,uint32_t){std::abort();}
int32_t mw_send(uint64_t,uint32_t,uint32_t,uint32_t,uint32_t,uint32_t,uint32_t){
    ++sends;
    return MD_UNKNOWN;
}
int main(){
    Receipt r;
    auto probe=[](int raw,int start,int status,int latest,int reads){
        Binding b{1,115};
        Receipt receipt;
        result=raw;observed=start;words=waits=probes=0;
        assert(execute(b,receipt,2)==status && waits==reads && b.latest==(unsigned)latest && !sends);
        std::printf("PROBE raw=%d start=%d status=%d latest=%d waits=%d probes=%d sends=0\n",raw,start,status,latest,reads,probes);
    };
    probe(MD_STALE,118,MD_STALE,118,1);
    probe(MD_OK,115,MD_STALE,118,2);
    probe(MD_STALE,115,MD_STALE,115,1);
    revoked=true;probe(MD_OK,115,MD_CANCELLED,115,0);revoked=false;
    elapsed=-1;probe(MD_OK,115,MD_CANCELLED,115,0);elapsed=0;
    standalone=false;
    Binding b{1,115};
    auto run=[&](){words=0;observed=115;return run_steps(b,r,{100});};
    result=MD_STALE;
    assert(run()==MD_STALE && !sends);
    result=MD_OK;authority=MD_REFUSED;
    assert(run()==MD_REFUSED && !sends);
    authority=MD_OK;
    assert(run()==MD_UNKNOWN && b.blocked && r.cause==MD_UNKNOWN && !r.verified && sends==1);
    std::puts("RUN pre stale and authority revoked sent zero. Unknown sent once and blocked.");
}
