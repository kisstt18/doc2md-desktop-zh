using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;

[assembly:AssemblyTitle("Doc2MD 文档转换")]
[assembly:AssemblyDescription("适用于 Microsoft MarkItDown 的本地中文桌面界面")]
[assembly:AssemblyProduct("Doc2MD 文档转换")]
[assembly:AssemblyVersion("1.1.0.0")]
[assembly:AssemblyFileVersion("1.1.0.0")]

internal partial class Desktop {
    public Window Window {get; private set;}
    T Get<T>(string name) where T : FrameworkElement {
        return (T)Window.FindName(name);
    }
    static object Load(string resource) {
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(resource)) {
            return XamlReader.Load(stream);
        }
    }
    public Desktop() : this(Path.Combine(Environment.GetFolderPath(
        Environment.SpecialFolder.LocalApplicationData),"Doc2MD","cpu-limit.txt"),TimeSpan.FromSeconds(60)) {}
    internal Desktop(string settingsPath,TimeSpan idleDelay) {
        Window=(Window)Load("Main.xaml");
        var area=SystemParameters.WorkArea;
        Window.Height=Math.Max(Window.MinHeight, Math.Min(Window.Height,area.Height-20));
        Window.Width=Math.Max(Window.MinWidth, Math.Min(Window.Width,area.Width-20));
        Get<ContentControl>("Logo").Content=Load("Mark.xaml");
        Get<ContentControl>("Artwork").Content=Load("Artwork.xaml");
        InitializeQueue();
        InitializeResources(settingsPath,idleDelay);
        InitializeActions();
        InitializeViewer();
    }
    [STAThread]
    static void Main(string[] args) {
        var app = new Application();
        var screen = new Desktop();
        if(args.Length>0)screen.AddPaths(args);
        app.Run(screen.Window);
    }
}
