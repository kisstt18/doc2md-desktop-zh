using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Automation;
using System.Windows.Media;

internal partial class Desktop {
    readonly ObservableCollection<Job> jobs=new ObservableCollection<Job>();
    bool busy, stopping;
    string output="";
    ListBox files;
    Button ButtonFor(string name){return Get<Button>(name);}
    TextBlock Label(string name){return Get<TextBlock>(name);}
    void ShowPart(string name,bool show){
        Get<FrameworkElement>(name).Visibility=show ? Visibility.Visible:Visibility.Collapsed;
    }
    bool ModalOpen{get{return Get<Grid>("Modal").Visibility==Visibility.Visible;}}
    void InitializeQueue(){
        files=Get<ListBox>("Files");
        files.ItemsSource=jobs;
        Window.PreviewDragOver+=delegate(object sender,DragEventArgs e){
            bool accept=!busy && !ModalOpen && e.Data.GetDataPresent(DataFormats.FileDrop);
            e.Effects=accept ? DragDropEffects.Copy : DragDropEffects.None;
            ShowPart("Hover",accept);
            e.Handled=true;
        };
        Window.DragLeave+=delegate{ShowPart("Hover",false);};
        Window.AddHandler(DragDrop.DropEvent,new DragEventHandler(delegate(object sender,DragEventArgs e){
            ShowPart("Hover",false);
            if(!busy && !ModalOpen && e.Data.GetDataPresent(DataFormats.FileDrop)) {
                AddPaths((string[])e.Data.GetData(DataFormats.FileDrop));
                e.Handled=true;
            }
        }),true);
        Get<Grid>("Empty").MouseLeftButtonUp+=delegate(object o,MouseButtonEventArgs e){e.Handled=true;ChooseFiles();};
        ButtonFor("Choose").Click+=delegate{ChooseFiles();};
        ButtonFor("Add").Click+=delegate{ChooseFiles();};
        ButtonFor("Clear").Click+=delegate{if(!busy){jobs.Clear();Refresh();}};
        files.AddHandler(Button.ClickEvent,new RoutedEventHandler(delegate(object sender,RoutedEventArgs e){
            var b=e.OriginalSource as Button;
            if(b==null || !(b.DataContext is Job))return;
            var item=(Job)b.DataContext;
            if((string)b.Tag=="remove" && !busy){jobs.Remove(item);Refresh();}
            if((string)b.Tag=="inspect" && Inspect!=null)Inspect(item);
            e.Handled=true;
        }));
        Window.PreviewKeyDown+=delegate(object sender,KeyEventArgs e){
            if(ModalOpen)return;
            if(e.Key==Key.O && Keyboard.Modifiers==ModifierKeys.Control && !busy){e.Handled=true;ChooseFiles();}
            if(e.Key==Key.Delete && files.IsKeyboardFocusWithin && !busy && files.SelectedItem!=null){
                e.Handled=true;jobs.Remove((Job)files.SelectedItem);Refresh();
            }
        };
        Refresh();
    }
    Action<Job> Inspect;
    void ChooseFiles(){
        if(busy||ModalOpen)return;
        var dialog=new Microsoft.Win32.OpenFileDialog{
            Multiselect=true,CheckFileExists=true,Title="选择要转为 Markdown 的文件",
            Filter=Job.FileFilter
        };
        if(dialog.ShowDialog(Window)==true)AddPaths(dialog.FileNames);
    }
    public void AddPaths(IEnumerable<string> paths){
        if(busy||paths==null)return;
        var set=new HashSet<string>(jobs.Select(x=>x.Source),StringComparer.OrdinalIgnoreCase);
        int unreadable=0,unsupported=0,duplicate=0;
        var extensions=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        Job first=null;
        foreach(var path in paths) {
            try {
                if(!File.Exists(path)){unreadable++;continue;}
                if(!Job.Accept(path)){
                    unsupported++;
                    var extension=Path.GetExtension(path);
                    extensions.Add(String.IsNullOrEmpty(extension)?"无后缀":extension);
                    continue;
                }
                var file=new FileInfo(path);
                if(!set.Add(file.FullName)){duplicate++;continue;}
                var item=new Job(file);
                jobs.Add(item);
                if(first==null)first=item;
            } catch (Exception) {unreadable++;}
        }
        Refresh();
        if(first!=null)files.ScrollIntoView(first);
        if(unsupported>0 || unreadable>0 || duplicate>0){
            var notes=new List<string>();
            if(duplicate>0)notes.Add(duplicate+" 个重复文件");
            if(unsupported>0)notes.Add(unsupported+" 个不支持的文件（"+String.Join("、",extensions)+"）");
            if(unreadable>0)notes.Add(unreadable+" 个不存在或无法读取的项目");
            Note("已跳过 "+String.Join("、",notes),"\uE946");
        }
    }
    void Note(string message,string icon){
        Label("Status").Text=message;
        Label("Status").ToolTip=message;
        Label("StatusIcon").Text=icon;
        Label("StatusIcon").Foreground=new SolidColorBrush((Color)ColorConverter.ConvertFromString(icon=="\uE7BA"?"#AC4A2B":"#367865"));
    }
    void ActionTitle(string title,string glyph,bool enabled){
        Label("RunText").Text=title;
        Label("RunIcon").Text=glyph;
        ButtonFor("Run").IsEnabled=enabled;
        AutomationProperties.SetName(ButtonFor("Run"),title);
    }
    void Refresh(){
        bool any=jobs.Count>0;
        ShowPart("Empty",!any); ShowPart("Queue",any);
        Label("Count").Text=jobs.Count.ToString();
        Label("Folder").Text=String.IsNullOrEmpty(output) ? "原文件所在文件夹" : Job.ShortPath(output);
        Label("Folder").ToolTip=String.IsNullOrEmpty(output)?Label("Folder").Text:output;
        ShowPart("Reset",!String.IsNullOrEmpty(output));
        foreach(var key in new[]{"Add","Clear","Choose","Browse","Reset","CpuLimit"})ButtonFor(key).IsEnabled=!busy;
        ShowPart("Progress",busy);
        if(busy){
            ActionTitle(stopping ? "正在停止" : "停止转换","\uE71A",!stopping);
            return;
        }
        int ready=jobs.Count(j=>j.State==Stage.Ready);
        int errors=jobs.Count(j=>j.State==Stage.Failed);
        if(!any||ready>0) {
            ActionTitle("开始转换","\uE72A",any);
            Note(!any?"保留原文件，重名时自动添加序号":ready+" 个文件待转换，重名时自动添加序号","\uE946");
        } else if(errors>0) {
            ActionTitle("重试失败项","\uE72C",true);
            Note("已完成 "+(jobs.Count-errors)+" 个，"+errors+" 个失败。点击“原因”查看详情。","\uE7BA");
        } else {
            bool many=jobs.Select(j=>Path.GetDirectoryName(j.Result)).Distinct(StringComparer.OrdinalIgnoreCase).Count()>1;
            ActionTitle(many?"查看结果":"打开文件夹",many?"\uE8A5":"\uE8B7",true);
            Note(jobs.Count+" 个文件已转换，可点击“预览”查看内容","\uE73E");
        }
    }
}
