using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Interop;

class Fixture {
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] static extern IntPtr GetThreadDesktop(uint thread);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern bool GetUserObjectInformation(IntPtr obj, int index, StringBuilder name,
                                                int bytes, out int needed);

    [STAThread]
    static int Main() {
        var name = new StringBuilder(128);
        int needed;
        if (!GetUserObjectInformation(GetThreadDesktop(GetCurrentThreadId()), 2,
                                      name, 256, out needed) ||
            !name.ToString().StartsWith("PrivateBench", StringComparison.Ordinal) ||
            name.ToString() != Environment.GetEnvironmentVariable("BENCH_DESKTOP"))
            return 10;

        var box = new TextBox { Text = "seed" };
        AutomationProperties.SetName(box, "Entry");
        var button = new Button { Content = "Add" };
        int clicks = 0;
        button.Click += delegate { ++clicks; box.Text = "clicked"; };
        var window = new Window {
            Title = "UIA sample", Width = 360, Height = 200, ShowActivated = false,
            Content = new StackPanel { Children = { box, button } }
        };
        window.ContentRendered += delegate {
            Console.WriteLine(new WindowInteropHelper(window).Handle.ToInt64());
            new Thread(() => {
                while (Console.ReadLine() == "audit")
                    window.Dispatcher.Invoke(new Action(() =>
                        Console.WriteLine("[\"" + box.Text + "\"," + clicks + "]")));
            }) { IsBackground = true }.Start();
        };
        return new Application().Run(window);
    }
}
