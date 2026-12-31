using System;
using System.IO;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using System.Linq;
using System.Threading.Tasks;

class DesktopTests
{
    static Desktop studio;
    static string root;
    static T UI<T>(string name) where T : FrameworkElement {
        return (T)studio.Window.FindName(name);
    }
    static void Check(bool ok, string message) {
        if (!ok) throw new Exception("FAIL " + message);
        Console.WriteLine("PASS " + message);
    }
    static void Snap(string name) {
        FrameworkElement area = (FrameworkElement)studio.Window.Content;
        area.UpdateLayout();
        var bmp=new RenderTargetBitmap((int)area.ActualWidth,(int)area.ActualHeight,96,96,PixelFormats.Pbgra32);
        bmp.Render(area);
        var encoder=new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bmp));
        using(var file=File.Create(Path.Combine(root,name+".png"))) encoder.Save(file);
    }
    static void Click(string name) {
        var button=UI<Button>(name);
        Check(button.IsEnabled && button.IsVisible, name + " available");
        button.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
    }
    static void ChooseLimit(int percent) {
        var button=UI<Button>("CpuLimit");
        var entry=button.ContextMenu.Items.Cast<MenuItem>().Single(x=>(int)x.Tag==percent);
        entry.RaiseEvent(new RoutedEventArgs(MenuItem.ClickEvent));
        Check(entry.IsChecked && UI<TextBlock>("CpuValue").Text==(percent==0?"不限制":percent+"%"),
            "limit selection "+percent);
    }
    static Button FindButton(DependencyObject parent,string tag){
        var btn=parent as Button;
        if(btn!=null && (string)btn.Tag==tag)return btn;
        for (int i=0;i<VisualTreeHelper.GetChildrenCount(parent);i++){
            var found=FindButton(VisualTreeHelper.GetChild(parent,i),tag);
            if(found!=null)return found;
        }
        return null;
    }
    static void RowClick(int index,string tag) {
        var list=UI<ListBox>("Files");list.ScrollIntoView(list.Items[index]);list.UpdateLayout();
        var row=list.ItemContainerGenerator.ContainerFromIndex(index);
        var button=FindButton(row,tag);
        Check(button!=null && button.IsVisible && button.IsEnabled,tag+" button available");
        button.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
    }
    static void Drop(string[] files) {
        var packet = new DataObject(DataFormats.FileDrop,files);
        var ev=(DragEventArgs)Activator.CreateInstance(typeof(DragEventArgs),
            System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic,null,
            new object[]{packet, DragDropKeyStates.None, DragDropEffects.Copy, studio.Window, new Point(250,200)}, null);
        ev.RoutedEvent=DragDrop.DropEvent;
        studio.Window.RaiseEvent(ev);
    }
    [STAThread]
    static int Main(string[] args) {
        root = Path.GetFullPath(args[0]);
        var app=new Application();
        var result=1;
        try {
            string settings=Path.Combine(root,Guid.NewGuid().ToString("N"),"cpu-limit.txt");
            studio = new Desktop(settings,TimeSpan.FromSeconds(2));
            var w=studio.Window;
            w.WindowStartupLocation=WindowStartupLocation.Manual;
            w.Left=-12000;w.Top=-12000; w.ShowInTaskbar=false;w.ShowActivated=false;
            w.ContentRendered += async delegate {
                try {
                    await Task.Delay(200);
                    Check(UI<FrameworkElement>("Empty").IsVisible && !UI<Button>("Run").IsEnabled, "starts in drop mode");
                    Check(UI<Button>("CpuLimit")!=null && UI<TextBlock>("CpuValue").Text=="20%",
                        "default CPU ceiling is 20 percent");
                    Snap("empty");
                    ChooseLimit(10);
                    var reopened=new Desktop(settings,TimeSpan.FromSeconds(2));
                    Check(((TextBlock)reopened.Window.FindName("CpuValue")).Text=="10%","limit persists across windows");
                    reopened.Window.Close();
                    ChooseLimit(30);
                    ChooseLimit(50);
                    ChooseLimit(0);
                    ChooseLimit(20);
                    string samples=Path.Combine(root,"测试文档");
                    var filter=Job.FileFilter.Split('|')[1].Split(';');
                    var required="doc dot wps wpt et ett dps dpt xls ppt pps docm xlsb xlsm pptm ppsx potx rtf odt ods odp".Split(' ');
                    Check(required.All(x=>filter.Contains("*."+x) && Job.Accept("测试."+x.ToUpperInvariant())),
                        "picker and uppercase file drop accept Office and WPS documents");
                    Drop(new[]{Path.Combine(samples,"旧版.doc")});
                    Check(UI<ListBox>("Files").Items.Count==1 && UI<Button>("Run").IsEnabled &&
                        !UI<TextBlock>("Status").Text.Contains("跳过"),"dropping a .doc alone queues it without a skip");
                    Drop(new[]{"会议纪要.docx","调研报告.pdf","季度总结.pptx","项目进度.xlsx","调研报告.pdf","不支持.bin"}.Select(n=>Path.Combine(samples,n)).ToArray());
                    await Task.Delay(100);
                    Check(UI<ListBox>("Files").Items.Count==5 && UI<TextBlock>("Status").Text.Contains("1 个重复文件") &&
                        UI<TextBlock>("Status").Text.Contains("1 个不支持的文件（.bin）"), "drop reports duplicates and skipped extensions");
                    Snap("queue");
                    string target=Path.Combine(root,"结果 - "+Guid.NewGuid().ToString("N").Substring(0,5));
                    Directory.CreateDirectory(target);
                    studio.SetFolder(target);
                    Check((string)UI<TextBlock>("Folder").ToolTip==target && UI<TextBlock>("Folder").Text.Contains(Path.GetFileName(target)), "custom output chosen");
                    Click("Run");
                    Check(!UI<Button>("Clear").IsEnabled,"batch controls locked");
                    Check(!UI<Button>("CpuLimit").IsEnabled, "limits cannot change midway through a batch");
                    for(int i=0;i<600 && !UI<Button>("Clear").IsEnabled;i++) await Task.Delay(100);
                    await Task.Delay(180);
                    Snap("done");
                    Check(Directory.GetFiles(target,"*.md").Length==5 && UI<TextBlock>("RunText").Text=="打开文件夹","real GUI batch to selected folder");
                    Check(File.ReadAllText(Path.Combine(target,"旧版.md")).Contains("旧版中文会议记录"),"binary Word text preserved");
                    Check(File.ReadAllText(Path.Combine(target,"调研报告.md")).Contains("调研报告"),"PDF Chinese text preserved");
                    Check(File.ReadAllText(Path.Combine(target,"项目进度.md")).Contains("| 设计 | 78 |"),"Excel table preserved");
                    Check(File.ReadAllText(Path.Combine(target,"季度总结.md")).Contains("第一季度的项目进度"),"PowerPoint Chinese text preserved");
                    Check(File.ReadAllText(Path.Combine(target,"会议纪要.md")).Contains("# 会议纪要"),"Word heading preserved");
                    RowClick(0,"inspect");
                    await Task.Delay(120);
                    Check(UI<Grid>("Modal").IsVisible && UI<TextBox>("Body").Text.Contains("旧版中文会议记录"),"preview .doc markdown");
                    Snap("preview");
                    Check(UI<TextBlock>("EngineStatus").Text=="引擎待机","engine available immediately after a batch");
                    for(int i=0;i<60 && UI<TextBlock>("EngineStatus").Text!="内存已释放";i++)await Task.Delay(100);
                    Check(UI<TextBlock>("EngineStatus").Text=="内存已释放","idle engine released during preview");
                    Check(UI<TextBox>("Body").Text.Contains("旧版中文会议记录") && UI<ListBox>("Files").Items.Count==5,
                        "preview and queue survive engine release");
                    Click("Dismiss");
                    Click("Help");
                    await Task.Delay(100);
                    string help=UI<TextBox>("Body").Text;
                    Check(UI<Grid>("Modal").IsVisible && help.Contains("OCR") && help.Contains("DOC、") &&
                        help.Contains("WPS、") && help.Contains("DPS、"), "help lists legacy and WPS formats and explains OCR");
                    Snap("help");
                    Click("Copy");
                    Check(!UI<Grid>("Modal").IsVisible,"dismiss help");
                    RowClick(0,"remove");
                    Check(UI<ListBox>("Files").Items.Count==4,"remove one item");
                    Click("Reset");
                    Check(UI<TextBlock>("Folder").Text=="原文件所在文件夹", "restore default folder");
                    Click("Clear");
                    Check(UI<FrameworkElement>("Empty").IsVisible, "clear returns to drop mode");
                    Check(Directory.GetFiles(target,"*.md").Length==5, "clear preserves results");
                    studio.SetFolder(target);
                    Drop(new[]{"空白页.pdf","网页 & 清单.html"}.Select(n=>Path.Combine(samples,n)).ToArray());
                    Click("Run");
                    for(int i=0;i<180 && !UI<Button>("Clear").IsEnabled;i++) await Task.Delay(100);
                    await Task.Delay(120);
                    Check(UI<TextBlock>("RunText").Text=="重试失败项" && File.Exists(Path.Combine(target,"网页 & 清单.md")) && !File.Exists(Path.Combine(target,"空白页.md")), "failed PDF followed by valid HTML");
                    Check(UI<TextBlock>("EngineStatus").Text=="引擎待机","worker restarts on demand and can idle after errors");
                    Snap("fail");
                    RowClick(0,"inspect");
                    Check(UI<TextBox>("Body").Text.Contains("OCR"),"reason available");
                    Click("Dismiss");
                    string previous=Path.Combine(target,"网页 & 清单.md");
                    var retryFolder=Directory.CreateDirectory(Path.Combine(target,"二次保存")).FullName;
                    studio.SetFolder(retryFolder);
                    Click("Run");
                    for(int i=0;i<180 && !UI<Button>("Clear").IsEnabled;i++) await Task.Delay(100);
                    Check(File.Exists(previous) && Directory.GetFiles(retryFolder).Length==0,"retry skips successful files");
                    studio.SetFolder(target);
                    Click("Clear");
                    Drop(new[]{Path.Combine(samples,"季度总结.pptx")});
                    Click("Run");Click("Run");
                    for(int i=0;i<180 && !UI<Button>("Clear").IsEnabled;i++) await Task.Delay(100);
                    Check(UI<TextBlock>("RunText").Text=="开始转换","stop and allow resume");
                    Click("Run");
                    for(int i=0;i<300 && !UI<Button>("Clear").IsEnabled;i++) await Task.Delay(100);
                    Check(File.Exists(Path.Combine(target,"季度总结 (1).md")), "resume after stop and protect previous file");
                    result=0;
                } catch(Exception e) {Console.Error.WriteLine(e);}
                finally{w.Close();}
            };
            app.Run(w);
        } catch(Exception e){Console.Error.WriteLine(e);}
        return result;
    }
}
