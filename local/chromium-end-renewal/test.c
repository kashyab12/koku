#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include "internal.h"
#define HAS(bits, state) ((bits) & (UINT64_C(1) << ATSPI_STATE_##state))
#include <atspi/atspi-constants.h>
#include "pin.c"
static int cancelled, revoked;
static uint32_t active = 9;
static const char *strings[3] = {NULL,NULL,"End"};
#include "proof.c"

int main(void) {
    md_session s = {.x=(XTarget *)&s,.owner="app",.window="desk"};
    uint64_t editable = HAS(UINT64_MAX,EDITABLE) | HAS(UINT64_MAX,ENABLED) |
        HAS(UINT64_MAX,SENSITIVE);
    uint64_t focus = editable | HAS(UINT64_MAX,FOCUSED);
    for (int i=0;i<7;++i) {
        sample=(Sample){0};
        collect("textbox","Reference",i==1 ? "/replacement" : "/field",TRUE,i==2 ? editable : focus);
        collect("list","Orders",i==3 ? "/other" : "/list",TRUE,0);
        if (i==4) collect("textbox","Reference","/duplicate",TRUE,editable);
        s.window = i==5 ? "new" : "desk";
        s.owner = i==6 ? "other" : "app";
        assert(check_pin(&s,TRUE)==(i ? MD_REFUSED : MD_OK));
        g_free(sample.field);
        g_free(sample.list);
    }
    assert(!finished_end && fixture_end());
    int fd[2];
    assert(!pipe(fd));
    char buf[16];
    snprintf(buf,sizeof buf,"%d",fd[1]);
    g_setenv("PROOF_FD",buf,TRUE);
    assert(fcntl(fd[0],F_SETFL,O_NONBLOCK)==0);
    for (int i=0;i<9;++i) {
        if (i!=1) fixture_discard(2,3);
        cancelled = i==2;
        revoked = i==3;
        entered = i==4;
        fixture_commit(i==5 ? MD_UNKNOWN : i==6 ? MD_TIMEOUT : MD_STALE,0,i==7,i==8 ? 3 : 4);
        uint64_t proof[4];
        ssize_t n=read(fd[0],proof,sizeof proof);
        if (!i) {
            assert(n==sizeof proof && proof[0]==9 && proof[1]==2 && proof[2]==3 && proof[3]==4);
        } else assert(n==-1 && errno==EAGAIN);
    }
    puts("PASS pin and proof");
}
