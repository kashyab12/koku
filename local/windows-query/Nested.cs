using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Interop;


using System.Collections.Generic;
using System.Windows.Automation.Peers;
using System.Windows.Automation.Provider;

class ContainerButton : Button {
    protected override AutomationPeer OnCreateAutomationPeer() {
        return new ContainerPeer(this);
    }
}

class ContainerPeer : ButtonAutomationPeer {
    public ContainerPeer(Button owner) : base(owner) {}
    protected override List<AutomationPeer> GetChildrenCore() {
        var child = (Button)((Button)Owner).Content;
        return new List<AutomationPeer> { CreatePeerForElement(child) };
    }
}

class ModalButton : Button {
    protected override AutomationPeer OnCreateAutomationPeer() {
        return new ModalPeer(this);
    }
}

class ModalPeer : ButtonAutomationPeer, IWindowProvider {
    public ModalPeer(Button owner) : base(owner) {}
    public override object GetPattern(PatternInterface pattern) {
        return pattern == PatternInterface.Window ? this : base.GetPattern(pattern);
    }
    public bool IsModal { get { return true; } }
    public bool IsTopmost { get { return false; } }
    public bool Maximizable { get { return false; } }
    public bool Minimizable { get { return false; } }
    public WindowInteractionState InteractionState { get { return WindowInteractionState.Running; } }
    public WindowVisualState VisualState { get { return WindowVisualState.Normal; } }
    public void Close() { throw new InvalidOperationException(); }
    public bool WaitForInputIdle(int timeout) { return true; }
    public void SetVisualState(WindowVisualState state) { throw new InvalidOperationException(); }
}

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
        string mode = Environment.GetEnvironmentVariable("NESTED");
        Button inner = mode == "modal" ? (Button)new ModalButton() : new Button();
        inner.Content = mode == "duplicate" ? "Add" : "Other";
        Button button = mode == "self" ? (Button)new ModalButton() : new ContainerButton();
        button.Content = inner;
        AutomationProperties.SetName(button, "Add");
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
