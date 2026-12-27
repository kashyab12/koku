// Disposable GTK fixture. Report the native association and click counter
// through a private pipe independently of the worker's accessibility reads.
#include <gtk/gtk.h>
#include <X11/Xatom.h>
#include <gdk/gdkx.h>
#include <glib-unix.h>
#include <stdio.h>
#include <unistd.h>

static GtkWidget *target, *count;
static AtkObject *button;
static const char *(*original_name)(AtkObject *);
static unsigned clicks, reads;
static gboolean armed, deleted, after_click, restore;

static void delete_marker(void) {
    GdkWindow *window = gtk_widget_get_window(target);
    Display *display = GDK_WINDOW_XDISPLAY(window);
    Atom marker = XInternAtom(display, "_MAKO_CU_LIFETIME_V1", False);
    XDeleteProperty(display, GDK_WINDOW_XID(window), marker);
    if (restore) {
        unsigned long words[] = {7, 5};
        XChangeProperty(display, GDK_WINDOW_XID(window), marker, XA_CARDINAL, 32,
                        PropModeReplace, (unsigned char *)words, 2);
    }
    XSync(display, False);
    deleted = TRUE;
}

static const char *read_name(AtkObject *obj) {
    if (armed && obj == button && ++reads == 3)
        delete_marker();
    return original_name(obj);
}

static void clicked(void) {
    clicks++;
    if (after_click)
        delete_marker();
    gtk_label_set_text(GTK_LABEL(count), "1");
}

static gboolean control(int fd, GIOCondition condition, gpointer data) {
    (void)condition;
    (void)data;
    char op;
    if (read(fd, &op, 1) != 1) {
        gtk_main_quit();
        return G_SOURCE_REMOVE;
    }
    if (op == 'a') armed = TRUE;
    if (op == 'p') after_click = TRUE;
    if (op == 'r') {
        gtk_widget_destroy(target);
        target = gtk_window_new(GTK_WINDOW_TOPLEVEL);
        gtk_window_set_title(GTK_WINDOW(target), "Mako fixture");
        gtk_widget_show_all(target);
    }
    printf("%u %u %d %lu\n", clicks, reads, deleted, GDK_WINDOW_XID(gtk_widget_get_window(target)));
    fflush(stdout);
    return G_SOURCE_CONTINUE;
}

int main(int argc, char **argv) {
    gtk_init(&argc, &argv);
    restore = argc == 2 && g_str_has_suffix(argv[1], "-restore");
    gboolean swap = argc == 2 && !strcmp(argv[1], "swap");
    target = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    GtkWidget *other = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(target), "Mako fixture");
    gtk_window_set_title(GTK_WINDOW(other), "Foreground");
    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
    gtk_container_add(GTK_CONTAINER(swap ? other : target), box);
    gtk_container_add(GTK_CONTAINER(swap ? target : other), gtk_label_new("Decoy"));
    GtkWidget *add = gtk_button_new_with_label("Add");
    gtk_container_add(GTK_CONTAINER(box), add);
    count = gtk_label_new("0");
    gtk_container_add(GTK_CONTAINER(box), count);
    atk_object_set_name(gtk_widget_get_accessible(count), "Count");
    button = gtk_widget_get_accessible(add);
    atk_object_set_name(button, "Add");
    g_signal_connect(add, "clicked", G_CALLBACK(clicked), NULL);
    gtk_widget_show_all(target);
    gtk_widget_show_all(other);
    AtkObject *authorized = gtk_widget_get_accessible(target);
    if (swap) {
        atk_object_set_name(authorized, "Foreground");
        atk_object_set_name(gtk_widget_get_accessible(other), "Mako fixture");
    }
    g_autofree char *marker = g_uuid_string_random();
    atk_object_set_description(authorized, marker);
    AtkObjectClass *klass = ATK_OBJECT_GET_CLASS(button);
    original_name = klass->get_name;
    klass->get_name = read_name;
    g_unix_fd_add(STDIN_FILENO, G_IO_IN | G_IO_HUP, control, NULL);
    printf("%lu %s\n", GDK_WINDOW_XID(gtk_widget_get_window(target)), marker);
    fflush(stdout);
    gtk_main();
    return 0;
}
