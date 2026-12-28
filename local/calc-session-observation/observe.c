// Disposable, one pinned binding per process. Reuse the pinned driver's private
// binding, deadline, event and wire checks without adding an exported method.
#include "platform/linux/driver.c"
#include <stdio.h>
#include <stdlib.h>

_Noreturn void refused(void);
int attempt(char **);
static const char *bound_uri, *document, *dependency, *candidate;
static md_session *session;
static const char *fault;
static const char *addr[] = {"A1","B1","C1","A2","B2","C2","A3","B3","C3"};
static void check(int ok, const char *reason) {
    if (!ok) {
        printf("BLOCK %s", reason);
        refused();
    }
}
static void status(int result, const char *where) {
    if (result != MD_OK) {
        printf("BLOCK %s status=%d", where, result);
        refused();
    }
}
static GVariant *get(const char *path, const char *iface, const char *key, const GVariantType *type) {
    GVariant *v = property(session, path, iface, key, type);
    check(v != NULL, key);
    return v;
}
static int number(const char *path, const char *iface, const char *key) {
    g_autoptr(GVariant) v = get(path, iface, key, G_VARIANT_TYPE_INT32);
    int n = g_variant_get_int32(v);
    check(n >= 0, key);
    return n;
}
static GVariant *ask(const char *p, const char *iface, const char *method, GVariant *args, const char *type) {
    GVariant *v = call(session, session->owner, p, iface, method, args, type);
    check(v != NULL, method);
    return v;
}
static guint64 live(const char *, guint, const char *, gboolean);
static const char *reference(GVariant *v, const char *parent, guint bridge) {
    const char *owner, *path;
    g_variant_get(v, "((&s&o))", &owner, &path);
    check(!strcmp(owner, session->owner) && strcmp(path,"/org/a11y/atspi/null"), "foreign/null");
    g_autoptr(GVariant) back = get(path, ACC, "Parent", G_VARIANT_TYPE("(so)"));
    const char *app, *up;
    g_variant_get(back,"(&s&o)",&app,&up);
    check(!strcmp(app,owner),"parent owner");
    if (!bridge) {
        check(!strcmp(up,parent),"parent");
    } else {
        // GTK exposes a second parent for these two VCL crossings.
        guint64 flags=live(up,bridge,bridge==ATSPI_ROLE_FRAME?session->title:NULL,TRUE);
        check(bridge!=ATSPI_ROLE_FRAME || HAS(flags,ACTIVE),"bridge inactive");
        check(number(up,ACC,"ChildCount")==1,"ambiguous bridge");
        g_autoptr(GVariant) edge=ask(up,ACC,"GetChildAtIndex",g_variant_new("(i)",0),"((so))");
        const char *bus, *down;
        g_variant_get(edge,"((&s&o))",&bus,&down);
        check(!strcmp(bus,owner) && !strcmp(path,down),"bridge mismatch");
    }
    return g_intern_string(path);
}
static const char *label(const char *p) {
    g_autoptr(GVariant) v = get(p,ACC,"Name",G_VARIANT_TYPE_STRING);
    return g_intern_string(g_variant_get_string(v,NULL));
}
static guint64 live(const char *p, guint role, const char *name, gboolean visible) {
    g_autoptr(GVariant) r = ask(p,ACC,"GetRole",NULL,"(u)");
    guint actual;
    g_variant_get(r,"(u)",&actual);
    check(actual == role && (!name || !strcmp(name,label(p))),"role/name");
    g_autoptr(GVariant) state = ask(p,ACC,"GetState",NULL,"(au)");
    g_autoptr(GVariant) bits = g_variant_get_child_value(state,0);
    guint64 b;
    status(decode_state(bits,&b),"state");
    if (role == ATSPI_ROLE_TABLE_CELL && !strcmp(fault,"defunct")) {
        guint32 bad[] = {1u << ATSPI_STATE_DEFUNCT,0};
        g_autoptr(GVariant) injected = g_variant_ref_sink(g_variant_new_fixed_array(G_VARIANT_TYPE_UINT32,bad,2,4));
        status(decode_state(injected,&b),"injected defunct");
    }
    if (visible)
        check(HAS(b,ENABLED) && HAS(b,VISIBLE) && HAS(b,SHOWING),"not live");
    return b;
}
static const char *edge_at(const char *p, int i, guint bridge) {
    g_autoptr(GVariant) v = ask(p,ACC,"GetChildAtIndex",g_variant_new("(i)",i),"((so))");
    return reference(v,p,bridge);
}
static const char *at(const char *p, int i) {
    return edge_at(p,i,0);
}
static const char *via(const char *p, int i, guint role) {
    const char *child = at(p,i);
    live(child,role,NULL,TRUE);
    return child;
}
// Check the immediate owning container, never a global descendant search.
static const char *unique_role(const char *parent, guint role) {
    int count=number(parent,ACC,"ChildCount");
    check(count>0 && count<32,"container size");
    const char *hit=NULL;
    for (int i=0;i<count;i++) {
        const char *child=at(parent,i);
        g_autoptr(GVariant) reply=ask(child,ACC,"GetRole",NULL,"(u)");
        guint actual;
        g_variant_get(reply,"(u)",&actual);
        live(child,actual,NULL,FALSE);
        if (actual==role) {
            check(!hit,"ambiguous branch");
            hit=child;
        }
    }
    check(hit!=NULL,"missing branch");
    live(hit,role,NULL,TRUE);
    return hit;
}
static char *content(const char *p) {
    char *v = NULL;
    int len=number(p,SPI "Text","CharacterCount");
    check(len<64,"text bound");
    g_autoptr(GVariant) reply=ask(p,SPI "Text","GetText",g_variant_new("(ii)",0,len),"(s)");
    g_variant_get(reply,"(s)",&v);
    check(g_utf8_strlen(v,-1)==len,"short text");
    check(v && strlen(v)<64 && !strpbrk(v,"\r\n|"),"unexpected text");
    return v;
}
static void button(const char *bar, int i, const char *name, gboolean on) {
    guint64 b = live(at(bar,i),ATSPI_ROLE_PUSH_BUTTON,name,FALSE);
    check(!!HAS(b,SHOWING)==on && !!HAS(b,VISIBLE)==on &&
          !!HAS(b,SENSITIVE)==on && !!HAS(b,ENABLED)==on,"toolbar transition");
}
static char *observe(const char *uri, const char *sheet, int target) {
    const char *win=session->window;
    check(HAS(live(win,ATSPI_ROLE_FRAME,session->title,TRUE),ACTIVE)!=0,"inactive");
    const char *outer=via(win,0,ATSPI_ROLE_PANEL);
    const char *root=edge_at(via(outer,1,ATSPI_ROLE_PANEL),0,ATSPI_ROLE_FRAME);
    live(root,ATSPI_ROLE_ROOT_PANE,session->title,TRUE);
    const char *panel=via(root,1,ATSPI_ROLE_PANEL);
    const char *scroll=unique_role(panel,ATSPI_ROLE_SCROLL_PANE);
    const char *doc=unique_role(scroll,ATSPI_ROLE_DOCUMENT_SPREADSHEET);
    g_autofree char *expected=g_strconcat(uri," - LibreOffice Spreadsheets",NULL);
    check(!strcmp(label(doc),expected),"document");
    if (!document) {
        document=doc;
        bound_uri=g_intern_string(uri);
    }
    const char *identity=!strcmp(fault,"replacement") ? "/different" : doc;
    check(!strcmp(bound_uri,uri) && !strcmp(document,identity),"document identity");
    int count=number(doc,ACC,!strcmp(fault,"missing")?"MissingProperty":"ChildCount");
    check(count==1 || count==2,"document children");
    gboolean edit=count==2;
    const char *grid=at(doc,0);
    guint64 gs=live(grid,ATSPI_ROLE_TABLE,NULL,TRUE);
    check(!strcmp(label(grid),sheet),"sheet");
    check(HAS(gs,FOCUSED) && HAS(gs,EDITABLE) && HAS(gs,MANAGES_DESCENDANTS),"grid focus");
    check(number(grid,SPI "Table","NRows")==1048576 && number(grid,SPI "Table","NColumns")==16384,"dimensions");
    int sel=number(grid,SPI "Selection","NSelectedChildren");
    const char *bar=unique_role(panel,ATSPI_ROLE_TOOL_BAR);
    check(!strcmp(label(bar),"Formula Tool Bar"),"toolbar");
    if (candidate) check(candidate==grid,"grid changed");
    candidate=grid;
    if (dependency) check(dependency==grid,"silent grid change");
    button(bar,4,"Formula",!edit);
    button(bar,5,"Cancel",edit);
    button(bar,6,"Accept",edit);
    const char *box=bar;
    const guint roles[]={ATSPI_ROLE_PANEL,ATSPI_ROLE_PANEL,ATSPI_ROLE_FILLER,ATSPI_ROLE_PANEL,
                         ATSPI_ROLE_PANEL,ATSPI_ROLE_FILLER,ATSPI_ROLE_FILLER,ATSPI_ROLE_TEXT};
    for (guint i=0;i<G_N_ELEMENTS(roles);i++) {
        box=edge_at(box,0,i==4?ATSPI_ROLE_VIEWPORT:0);
        live(box,roles[i],NULL,TRUE);
    }
    g_autofree char *selection=content(box);
    if (sel || strcmp(selection,addr[target])) {
        printf("selection=%s explicit=%d ",selection,sel);
        check(FALSE,"selection");
    }
    g_autoptr(GString) out=g_string_new(NULL);
    g_string_append_printf(out,"%s %s %s %s %s selection=%s explicit=%d",session->owner,win,doc,grid,sheet,selection,sel);
    int hits=0, focus=-1;
    for (int i=0;i<9;i++) {
        g_autoptr(GVariant) cell=ask(grid,SPI "Table","GetAccessibleAt",g_variant_new("(ii)",i/3,i%3),"((so))");
        const char *p=reference(cell,grid,0);
        guint64 b=live(p,ATSPI_ROLE_TABLE_CELL,addr[i],TRUE);
        check(HAS(b,EDITABLE) && !HAS(b,SELECTED),"cell state");
        if (HAS(b,FOCUSED) || (i==2 && !strcmp(fault,"duplicate"))) { hits++; focus=i; }
        g_autoptr(GVariant) selected=ask(grid,SPI "Table","IsSelected",g_variant_new("(ii)",i/3,i%3),"(b)");
        gboolean marked;
        g_variant_get(selected,"(b)",&marked);
        check(!marked,"marked");
        g_autofree char *value=content(p);
        g_autoptr(GVariant) attrs=ask(p,ACC,"GetAttributes",NULL,"(a{ss})");
        g_autoptr(GVariant) map=g_variant_get_child_value(attrs,0);
        const char *formula=NULL;
        check(g_variant_lookup(map,"Formula","&s",&formula),"missing formula metadata");
        g_string_append_printf(out," |%s=%s(%s)",addr[i],value,formula);
    }
    check(hits==1 && focus==target,"ambiguous focus");
    g_string_append_printf(out," focus=%s mode=%s",addr[focus],edit?"editing":"idle");
    if (edit) {
        const char *editor=at(doc,1);
        g_autofree char *name=g_strconcat("Cell ",addr[target],NULL);
        check(HAS(live(editor,ATSPI_ROLE_PANEL,name,TRUE),EDITABLE)!=0,"editor");
        check(number(editor,ACC,"ChildCount")==1,"editor children");
        const char *para=at(editor,0);
        guint64 b=live(para,ATSPI_ROLE_PARAGRAPH,NULL,TRUE);
        check(HAS(b,ACTIVE) && HAS(b,FOCUSED) && HAS(b,EDITABLE),"editor focus");
        g_autofree char *buffer=content(para);
        g_string_append_printf(out," buffer=%s",buffer);
    }
    return g_string_free(g_steal_pointer(&out),FALSE);
}
static guint64 start;
static gint64 limit;
static const char *phase;
void probe_request(char **args) {
    const char *sheet=args[0];
    int i=0;
    while(i<9 && strcmp(args[1],addr[i])) i++;
    check(i<9,"invalid or unsupported address");
    check(!strcmp(sheet,"Order") || !strcmp(sheet,"Other"),"explicit sheet");
    fault=args[2];
    g_autofree char *name=g_strconcat("Sheet ",sheet,NULL);
    phase="foreground";
    status(begin_read(session,start,TRUE),"foreground");
    limit=session->deadline;
    status(x_validate(session,TRUE),"X focus");
    phase="first";
    g_autofree char *a=observe(args[3],name,i);
    if (!strcmp(fault,"change")) {
        puts("READY");
        fflush(stdout);
        char ack[4];
        check(fgets(ack,sizeof ack,stdin) && !strcmp(ack,"!\n"),"sync");
        status(guard(session,start),"interleaved generation");
    }
    phase="second";
    g_autofree char *b=observe(args[3],name,i);
    if (!strcmp(fault,"mismatch")) b[0]='?';
    check(!strcmp(a,b),"changed snapshot");
    phase="final";
    status(guard(session,start+(!strcmp(fault,"stale"))),"generation");
    status(top(session,CURRENT,TRUE,NULL),"final foreground");
    status(x_validate(session,TRUE),"final X focus");
    status(guard(session,start),"final guard");
    check(g_get_monotonic_time()<limit,"deadline");
    printf("OK %s",a);
}
int main(int argc,char **argv) {
    if (argc!=2) return 1;
    int r=md_open(atoi(argv[1]),"order.ods - LibreOffice Calc",MD_ALLOW_FOREGROUND,&session);
    if (r!=MD_OK || !session->x) {
        printf("BLOCK bind status=%d\n",r);
        if (session) md_close(session);
        return 2;
    }
    guint64 last=session->generation;
    char line[512];
    while (fgets(line,sizeof line,stdin)) {
        char *end=strchr(line,'\n');
        if (!end) return 1;
        *end=0;
        g_auto(GStrv) args=g_strsplit(line,"\t",-1);
        if (g_strv_length(args)!=4) return 1;
        gint64 now=g_get_monotonic_time();
        int before=guard(session,0);
        start=session->generation;
        if (before!=MD_OK || start!=last) dependency=NULL;
        candidate=NULL;
        phase="target";
        int had=dependency!=NULL;
        if (before==MD_OK) r=attempt(args);
        else {printf("BLOCK drain status=%d",before); r=2;}
        if (r) guard(session,0);
        guint64 finish=session->generation;
        dependency=r || finish!=start ? NULL : candidate;
        printf(" ; rc=%d phase=%s gen=%lu,%lu,%lu cached=%d us=%ld\n",
               r,phase,last,start,finish,had,g_get_monotonic_time()-now);
        last=finish;
        fflush(stdout);
    }
    md_close(session);
    return r;
}
