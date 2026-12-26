#include <gtk/gtk.h>
#include <glib-unix.h>
#include <gdk/gdkx.h>
#include <signal.h>

static GtkWidget *status, *other;
static unsigned clicks;
static GtkWidget *target, *observed;
static gboolean pulse(gpointer data) {
    (void)data;
    gtk_label_set_text(GTK_LABEL(status), "pulse");
    return G_SOURCE_CONTINUE;
}
static gboolean replace(gpointer data) {
    (void)data;
    gtk_widget_destroy(target);
    target = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(target), "Mako fixture");
    gtk_widget_show_all(target);
    return G_SOURCE_REMOVE;
}
static GdkFilterReturn filter(GdkXEvent *native, GdkEvent *event, gpointer data) {
    (void)event;
    (void)data;
    XEvent *e = native;
    if (e->xany.send_event && e->xany.window == GDK_WINDOW_XID(gtk_widget_get_window(target))) {
        const char *text = NULL;
        switch (e->type) {
        case KeyPress:
            text = (e->xkey.state & ControlMask) ? "control" : "key";
            break;
        case MotionNotify:
            text = e->xmotion.state & Button1Mask ? "drag" : "move";
            break;
        case ButtonPress:
            text = e->xbutton.button == 5 ? "down" : "click";
            break;
        }
        if (text)
            gtk_label_set_text(GTK_LABEL(observed), text);
    }
    return GDK_FILTER_CONTINUE;
}
static void clicked(GtkButton *button, gpointer data) {
    (void)button;
    (void)data;
    char count[32];
    snprintf(count, sizeof count, "%u", ++clicks);
    gtk_label_set_text(GTK_LABEL(status), count);
}
static GtkWidget *add(GtkWidget *box, GtkWidget *w, const char *name) {
    atk_object_set_name(gtk_widget_get_accessible(w), name);
    gtk_container_add(GTK_CONTAINER(box), w);
    return w;
}
static GtkWidget *window(const char *title) {
    GtkWidget *w = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_decorated(GTK_WINDOW(w), FALSE);
    gtk_window_set_title(GTK_WINDOW(w), title);
    return w;
}
static gboolean mutate(gpointer data) {
    const char *mode = data;
    GtkWidget *box = gtk_bin_get_child(GTK_BIN(target));
    if (g_str_has_prefix(mode, "late-")) {
        gtk_widget_show_all(other);
    } else if (!strcmp(mode, "role-twin")) {
        // Keep the same accessible and path. Only its role and name change.
        AtkObject *object = gtk_widget_get_accessible(observed);
        atk_object_set_name(object, "Add");
        atk_object_set_role(object, ATK_ROLE_PUSH_BUTTON);
    } else if (!strcmp(mode, "resize")) {
        gtk_widget_set_size_request(status, 400, 90);
    } else {
        if (!strcmp(mode, "replace-control")) {
            GList *children = gtk_container_get_children(GTK_CONTAINER(box));
            gtk_widget_destroy(children->data);
            g_list_free(children);
        }
        GtkWidget *button = add(box, gtk_button_new_with_label("Add"), "Add");
        g_signal_connect(button, "clicked", G_CALLBACK(clicked), NULL);
        gtk_widget_show_all(box);
    }
    return G_SOURCE_REMOVE;
}
int main(int argc, char **argv) {
    gtk_init(&argc, &argv);
    g_object_set(gtk_settings_get_default(), "gtk-enable-animations", FALSE, "gtk-cursor-blink",
                 FALSE, NULL);
    const char *mode = argv[1];
    GtkWidget *w = target = window("Mako fixture");
    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
    gtk_container_add(GTK_CONTAINER(w), box);
    GtkWidget *button = add(box, gtk_button_new_with_label("Add"), "Add");
    g_signal_connect(button, "clicked", G_CALLBACK(clicked), NULL);
    GtkWidget *entry = add(box, gtk_entry_new(), "Input");
    status = add(box, gtk_label_new("0"), "Count");
    observed = add(box, gtk_label_new("none"), "Observed");
    GtkWidget *password = add(box, gtk_entry_new(), "Private");
    gtk_entry_set_visibility(GTK_ENTRY(password), FALSE);
    gtk_entry_set_text(GTK_ENTRY(password), "omit-this-fixture");
    if (!strcmp(mode, "duplicate")) {
        for (int i = 0; i < 16; i++)
            add(box, gtk_label_new("filler"), "Filler");
        add(box, gtk_button_new_with_label("Add"), "Add");
        add(box, gtk_entry_new(), "Input");
    }
    if (!strcmp(mode, "toggle")) {
        GtkWidget *toggle = add(box, gtk_toggle_button_new_with_label("Switch"), "Switch");
        g_signal_connect(toggle, "clicked", G_CALLBACK(clicked), NULL);
        gtk_widget_set_sensitive(add(box, gtk_toggle_button_new(), "Disabled"), FALSE);
        add(box, gtk_toggle_button_new(), "Duplicate");
        add(box, gtk_toggle_button_new(), "Duplicate");
    }
    if (!strcmp(mode, "disabled"))
        gtk_widget_set_sensitive(button, FALSE);
    if (!strcmp(mode, "readonly"))
        gtk_editable_set_editable(GTK_EDITABLE(entry), FALSE);
    gtk_widget_show_all(w);
    gboolean late = g_str_has_prefix(mode, "late-");
    gboolean twin = !strcmp(mode, "twin") || !strcmp(mode, "late-twin");
    other = window(twin ? "Mako fixture" : "Foreground");
    add(other, gtk_entry_new(), "Decoy");
    gboolean dialog = !strcmp(mode, "explicit-dialog");
    if (dialog)
        atk_object_set_role(gtk_widget_get_accessible(other), ATK_ROLE_DIALOG);
    if (!strcmp(mode, "modal") || !strcmp(mode, "late-modal") || dialog) {
        gtk_window_set_transient_for(GTK_WINDOW(other), GTK_WINDOW(w));
        gtk_window_set_modal(GTK_WINDOW(other), TRUE);
    }
    if (strcmp(mode, "active") && !late) {
        gtk_widget_show_all(other);
        if (gdk_display_get_default_seat(gdk_display_get_default()))
            gtk_window_present(GTK_WINDOW(other));
        if (dialog && GDK_IS_X11_DISPLAY(gdk_display_get_default()))
            gdk_window_focus(gtk_widget_get_window(other), GDK_CURRENT_TIME);
    }
    if (late || !strcmp(mode, "resize") || !strcmp(mode, "replace-control") ||
        !strcmp(mode, "add-twin") || !strcmp(mode, "role-twin"))
        g_unix_signal_add(SIGUSR1, mutate, argv[1]);
    else
        g_unix_signal_add(SIGUSR1, pulse, NULL);
    g_unix_signal_add(SIGUSR2, replace, NULL);
    if (!strcmp(mode, "active")) {
        gtk_window_present(GTK_WINDOW(w));
        gtk_widget_grab_focus(entry);
        if (GDK_IS_X11_DISPLAY(gdk_display_get_default())) {
            gdk_window_focus(gtk_widget_get_window(w), GDK_CURRENT_TIME);
            gdk_window_add_filter(NULL, filter, NULL);
        }
    }
    gtk_main();
    return 0;
}
