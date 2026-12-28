// Unit checks on the staged bridge only. No worker, adapter or input.
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include "engine/bridge.c"

static int pinned;
int fixture_pinned(md_session *s) {
    assert(s == session);
    return pinned;
}

int main(void) {
    int fd[2];
    assert(pipe(fd)==0 && fcntl(fd[0],F_SETFL,O_NONBLOCK)==0);
    char buf[16];
    snprintf(buf,sizeof buf,"%d",fd[1]);
    assert(!setenv("PROOF_FD",buf,1));
    for (int i=0;i<=16;++i) {
        uint8_t data[]="tree";
        output=data;
        used=4;
        active=8;
        renewal_id=0;
        entered=cancelled=revoked=0;
        fixture_tree(2,3,3);
        active=9;
        fixture_discard(2,3);
        fixture_commit(MD_STALE,0,0,4);
        uint64_t record[6];
        assert(read(fd[0],record,sizeof record)==32);
        assert(!memcmp(record,(uint64_t[]){9,2,3,4},32));
        active=i==1 ? 11 : 10;
        if (i==2) data[0]='T';
        if (i==3) used--;
        pinned=i!=4;
        fixture_tree(i==5 ? 3 : 2, i==6 ? 3 : 4, i==7 ? 4 : 5);
        entered=i==8;
        cancelled=i==9;
        revoked=i==10;
        if (i==11) active++;
        fixture_commit(i==12 ? MD_UNKNOWN : i==13 ? MD_TIMEOUT : MD_STALE,
                       i==14,i==15,i==16 ? 4 : 5);
        if (!i) {
            assert(read(fd[0],record,sizeof record)==40);
            assert(!memcmp(record,(uint64_t[]){10,2,4,4,5},40));
            active=11;
            fixture_tree(2,5,6);
            fixture_commit(MD_STALE,0,0,6);
        }
        assert(read(fd[0],record,sizeof record)==-1 && errno==EAGAIN);
    }
    puts("PASS staged certificate and 17 denials");
}
