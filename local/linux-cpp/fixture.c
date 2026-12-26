// Based on experiments/linux-latest-benchmark/fixture.c.
#include <gtk/gtk.h>

static GtkWidget *entry, *label, *button;
static unsigned clicks;

static void clicked(GtkButton *button, gpointer data) {
    char n[32];
    snprintf(n, sizeof n, "%u", ++clicks);
    gtk_label_set_text(GTK_LABEL(label), n);
}

static void reply(void) {
    printf("%s\t%s\n", gtk_entry_get_text(GTK_ENTRY(entry)), gtk_label_get_text(GTK_LABEL(label)));
    fflush(stdout);
}

// Let GTK commit the disabled state and layout before acknowledging the
// negative case. No timing or mutation path uses this frame barrier.
static void disabled(GdkFrameClock *clock, gpointer data) {
    g_signal_handlers_disconnect_by_func(clock, disabled, data);
    reply();
}

// Only the benchmark parent can ask the GTK main loop for ground truth.
static gboolean audit(GIOChannel *channel, GIOCondition condition, gpointer data) {
    char ch;
    if (read(0, &ch, 1) != 1) {
        gtk_main_quit();
        return FALSE;
    }
    if (ch == 'p') {
        GdkWindow *window = gtk_widget_get_window(GTK_WIDGET(data));
        GdkPixbuf *pixels = gdk_pixbuf_get_from_window(window, 0, 0, 640, 360);
        if (!pixels || !gdk_pixbuf_save(pixels, "reference.png", "png", NULL, NULL))
            g_error("GDK capture failed");
        g_object_unref(pixels);
    }
    if (ch == 'd') {
        GdkFrameClock *clock = gtk_widget_get_frame_clock(button);
        gtk_widget_set_sensitive(button, FALSE);
        g_signal_connect(clock, "after-paint", G_CALLBACK(disabled), NULL);
        gtk_widget_queue_draw(button);
        return TRUE;
    }
    if (ch == 'r') {
        static unsigned serial;
        char value[32];
        snprintf(value, sizeof value, "read-%03u", ++serial);
        gtk_entry_set_text(GTK_ENTRY(entry), value);
    }
    reply();
    return TRUE;
}

static void add(GtkWidget *box, GtkWidget *widget, const char *name) {
    atk_object_set_name(gtk_widget_get_accessible(widget), name);
    gtk_container_add(GTK_CONTAINER(box), widget);
}

int main(int argc, char **argv) {
    gtk_init(&argc, &argv);
    g_object_set(gtk_settings_get_default(), "gtk-enable-animations", FALSE,
                 "gtk-cursor-blink", FALSE, NULL);
    GtkWidget *w = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(w), "Matched GTK");
    gtk_window_set_decorated(GTK_WINDOW(w), FALSE);
    gtk_window_set_default_size(GTK_WINDOW(w), 640, 360);
    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
    gtk_container_add(GTK_CONTAINER(w), box);
    button = gtk_button_new_with_label("Add");
    add(box, button, "Add");
    g_signal_connect(button, "clicked", G_CALLBACK(clicked), NULL);
    add(box, entry = gtk_entry_new(), "Input");
    gtk_entry_set_text(GTK_ENTRY(entry), "start");
    add(box, label = gtk_label_new("0"), "Count");
    gtk_widget_show_all(w);
    gtk_window_present(GTK_WINDOW(w));
    g_io_add_watch(g_io_channel_unix_new(0), G_IO_IN | G_IO_HUP, audit, w);
    gtk_main();
}
